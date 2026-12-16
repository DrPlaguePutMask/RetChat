"""RetChat's small, safe calculator for pack / user formulas ("sin(t*2)*6", "back(p)", "w-6" …).

Formulas are NOT Python and NOT JavaScript: they are read by our own grammar into a tree, checked against a fixed
list of variables and maths functions, and only then turned into a Python function or JavaScript source (to_js()
– the OBS page never parses formulas itself; the helpers it calls are obs_motion.MATH_JS).  Nothing outside that list can be named, so a formula can never touch files,
the network or anything else – it can only do maths.  Bad results (NaN, ∞, huge numbers) become 0 / are clamped.

Grammar (lowest to highest priority):
    c ? a : b        or  ||        and  &&        not  !        < > <= >= == !=
    + -              * / %         unary - +      ^ (power, right to left)       numbers, names, f(…), ( … )
"""
from __future__ import annotations

import math
import re
from typing import Callable, Dict, FrozenSet, Iterable, List, Optional, Tuple

MAX_LEN = 300            # characters per formula
MAX_DEPTH = 32           # nesting
LIMIT = 1e6              # results are clamped to ±LIMIT

# ── variables ────────────────────────────────────────────────────────────────
KIND_VARS = ("sub", "mod", "vip", "trigger", "special", "event", "first", "bot", "me")
MOTION_VARS = frozenset(("t", "p", "d", "age", "i", "n", "w", "h", "W", "H", "dir", "seed", "k", "ev") + KIND_VARS)
CHAR_VARS = frozenset(("t", "p", "d", "W", "H", "dir", "seed", "mx", "my", "mw", "mh", "x", "y", "size"))
SHAPE_VARS = frozenset(("w", "h", "t", "dir"))
ALL_VARS = MOTION_VARS | CHAR_VARS | SHAPE_VARS
CONSTS = {"pi": math.pi, "tau": math.tau, "e": math.e}

# ── functions: name -> (min args, max args) ─────────────────────────────────
FUNCS: Dict[str, Tuple[int, int]] = {
    "sin": (1, 1), "cos": (1, 1), "tan": (1, 1), "asin": (1, 1), "acos": (1, 1), "atan": (1, 1), "atan2": (2, 2),
    "abs": (1, 1), "min": (1, 8), "max": (1, 8), "clamp": (1, 3), "floor": (1, 1), "ceil": (1, 1), "round": (1, 1),
    "frac": (1, 1), "sqrt": (1, 1), "pow": (2, 2), "exp": (1, 1), "log": (1, 1), "sign": (1, 1), "step": (2, 2),
    "hypot": (2, 2), "lerp": (3, 3), "mix": (3, 3), "smooth": (1, 3),
    "ease_in": (1, 1), "ease_out": (1, 1), "ease_inout": (1, 1), "back": (1, 1), "elastic": (1, 1), "bounce": (1, 1),
    "tri": (1, 1), "saw": (1, 1), "pulse": (1, 2), "noise": (1, 1), "rand": (1, 1),
}


class FormulaError(ValueError):
    pass


# ── maths shared with the JS side (keep both in step!) ───────────────────────
def _fin(x) -> float:
    try:
        x = float(x)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    if x != x:
        return 0.0
    return LIMIT if x > LIMIT else (-LIMIT if x < -LIMIT else x)


def _safe(fn):
    def f(*a):
        try:
            return fn(*a)
        except (ValueError, ZeroDivisionError):
            return math.nan
        except OverflowError:
            return math.inf
    return f


def _floor(x):
    """floor that, like JavaScript, lets NaN / ∞ pass instead of raising."""
    return float(math.floor(x)) if x == x and x not in (math.inf, -math.inf) else x


def _tr(x) -> bool:
    """JavaScript truthiness for numbers: 0 and NaN are false."""
    return x == x and x != 0


def _nanmin(*a):
    return math.nan if any(v != v for v in a) else min(a)


def _nanmax(*a):
    return math.nan if any(v != v for v in a) else max(a)


def _c01(p):
    return 0.0 if p < 0 else (1.0 if p > 1 else p)


def _hash(i):
    try:
        v = math.sin(i * 127.1 + 311.7) * 43758.5453
    except ValueError:
        return math.nan
    return v - _floor(v)


def _noise(x):
    i = _floor(x)
    f = x - i
    u = f * f * (3 - 2 * f)
    return _hash(i) * (1 - u) + _hash(i + 1) * u


def _clamp(x, a=0.0, b=1.0):
    lo, hi = (a, b) if a <= b else (b, a)
    return lo if x < lo else (hi if x > hi else x)


def _smooth(a, b=None, x=None):
    if b is None:                      # smooth(x): 0→1 smoothstep
        x, a, b = a, 0.0, 1.0
    elif x is None:
        x, a, b = b, 0.0, a
    if b == a:
        return 0.0 if x < a else 1.0
    t = _c01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def _back(p):
    p = _c01(p)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2


def _elastic(p):
    p = _c01(p)
    if p == 0 or p == 1:
        return p
    return 2 ** (-10 * p) * math.sin((p * 10 - 0.75) * (2 * math.pi / 3)) + 1


def _bounce(p):
    p = _c01(p)
    n1, d1 = 7.5625, 2.75
    if p < 1 / d1:
        return n1 * p * p
    if p < 2 / d1:
        p -= 1.5 / d1
        return n1 * p * p + 0.75
    if p < 2.5 / d1:
        p -= 2.25 / d1
        return n1 * p * p + 0.9375
    p -= 2.625 / d1
    return n1 * p * p + 0.984375


def _ease_inout(p):
    p = _c01(p)
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def _pow(a, b):
    if b != b or (abs(a) == 1 and b in (math.inf, -math.inf)):   # JS: 1 ** NaN and 1 ** ∞ are NaN (C says 1)
        return math.nan
    try:
        return math.pow(a, b)
    except ValueError:
        if a == 0 and b < 0:                         # JS: 0 ** -n is Infinity (-0 with an odd n is -Infinity)
            return -math.inf if math.copysign(1, a) < 0 and b == int(b) and int(b) % 2 else math.inf
        return math.nan
    except OverflowError:
        neg = a < 0 and b == int(b) and int(b) % 2 == 1
        return -math.inf if neg else math.inf


def _div(a, b):
    if b == 0:
        return 0.0
    try:
        return a / b
    except OverflowError:
        return math.inf if (a > 0) == (b > 0) else -math.inf


def _mod(a, b):
    return 0.0 if b == 0 else a - b * _floor(_div(a, b))


PY_FUNCS: Dict[str, Callable] = {
    "sin": _safe(math.sin), "cos": _safe(math.cos), "tan": _safe(math.tan),
    "asin": lambda x: math.asin(_clamp(x, -1, 1)), "acos": lambda x: math.acos(_clamp(x, -1, 1)),
    "atan": _safe(math.atan), "atan2": _safe(math.atan2), "abs": abs, "min": _nanmin, "max": _nanmax,
    "clamp": _clamp,
    "floor": _floor, "ceil": lambda x: -_floor(-x) if x == x else x,
    "round": lambda x: _floor(x + 0.5), "frac": lambda x: x - _floor(x),
    "sqrt": lambda x: math.sqrt(x) if x > 0 else 0.0, "pow": _pow, "exp": _safe(math.exp),
    "log": lambda x: math.log(x) if x > 0 else 0.0, "sign": lambda x: (x > 0) - (x < 0) + 0.0,
    "step": lambda e, x: 1.0 if x >= e else 0.0, "hypot": _safe(math.hypot),
    "lerp": lambda a, b, t: a + (b - a) * t, "mix": lambda a, b, t: a + (b - a) * t, "smooth": _smooth,
    "ease_in": lambda p: _c01(p) ** 3, "ease_out": lambda p: 1 - (1 - _c01(p)) ** 3, "ease_inout": _ease_inout,
    "back": _back, "elastic": _elastic, "bounce": _bounce,
    "tri": lambda x: 1 - abs((x - _floor(x)) * 2 - 1), "saw": lambda x: x - _floor(x),
    "pulse": lambda x, duty=0.5: 1.0 if x - _floor(x) < duty else 0.0,
    "noise": _safe(_noise), "rand": _safe(_hash),
}


# ── tokenizer + parser ───────────────────────────────────────────────────────
_TOK = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z_][A-Za-z_0-9]*)|"
                  r"(<=|>=|==|!=|&&|\|\||[-+*/%^()<>?:,!]))")


def _tokens(src: str) -> List[Tuple[str, str]]:
    out, pos = [], 0
    src = src.rstrip()
    while pos < len(src):
        m = _TOK.match(src, pos)
        if not m or m.end() == pos:
            bad = src[pos:].strip()[:1]
            raise FormulaError(f"unexpected '{bad}'")
        num, name, op = m.groups()
        out.append(("n", num) if num else (("v", name) if name else ("o", op)))
        pos = m.end()
    return out


class _P:
    def __init__(self, toks, allowed):
        self.t, self.i, self.allowed, self.used = toks, 0, allowed, set()

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else ("", "")

    def take(self, val=None):
        tok = self.peek()
        if val is not None and tok[1] != val:
            raise FormulaError(f"expected '{val}'" + (f" but found '{tok[1]}'" if tok[1] else " at the end"))
        if not tok[0]:
            raise FormulaError("the formula ends too early")
        self.i += 1
        return tok

    def is_op(self, *vals):
        tok = self.peek()
        return tok[0] in ("o", "v") and tok[1] in vals

    def expr(self, depth=0):
        if depth > MAX_DEPTH:
            raise FormulaError("too deeply nested")
        c = self.orx(depth)
        if self.is_op("?"):
            self.take("?")
            a = self.expr(depth + 1)
            self.take(":")
            b = self.expr(depth + 1)
            return ("t", c, a, b)
        return c

    def orx(self, d):
        a = self.andx(d)
        while self.is_op("or", "||"):
            self.take()
            a = ("b", "or", a, self.andx(d))
        return a

    def andx(self, d):
        a = self.notx(d)
        while self.is_op("and", "&&"):
            self.take()
            a = ("b", "and", a, self.notx(d))
        return a

    def notx(self, d):
        if self.is_op("not", "!"):
            self.take()
            return ("u", "not", self.notx(d + 1))
        return self.cmp(d)

    def cmp(self, d):
        a = self.add(d)
        if self.is_op("<", ">", "<=", ">=", "==", "!="):
            op = self.take()[1]
            a = ("b", op, a, self.add(d))
        return a

    def add(self, d):
        a = self.mul(d)
        while self.is_op("+", "-"):
            op = self.take()[1]
            a = ("b", op, a, self.mul(d))
        return a

    def mul(self, d):
        a = self.unary(d)
        while self.is_op("*", "/", "%"):
            op = self.take()[1]
            a = ("b", op, a, self.unary(d))
        return a

    def unary(self, d):
        if d > MAX_DEPTH:
            raise FormulaError("too deeply nested")
        if self.is_op("-", "+"):
            op = self.take()[1]
            a = self.unary(d + 1)
            return ("u", "-", a) if op == "-" else a
        return self.power(d)

    def power(self, d):
        a = self.atom(d)
        if self.is_op("^"):
            self.take()
            a = ("b", "^", a, self.unary(d + 1))
        return a

    def atom(self, d):
        kind, val = self.peek()
        if kind == "n":
            self.take()
            v = float(val)
            if v > LIMIT * 1000:
                raise FormulaError(f"the number {val} is too big")
            return ("n", v)
        if kind == "v":
            self.take()
            if self.is_op("("):
                if val not in FUNCS:
                    raise FormulaError(f"'{val}' is not a known function" + _suggest(val, FUNCS))
                self.take("(")
                args = []
                if not self.is_op(")"):
                    args.append(self.expr(d + 1))
                    while self.is_op(","):
                        self.take(",")
                        args.append(self.expr(d + 1))
                self.take(")")
                lo, hi = FUNCS[val]
                if not lo <= len(args) <= hi:
                    want = str(lo) if lo == hi else f"{lo}–{hi}"
                    raise FormulaError(f"{val}() needs {want} value(s), got {len(args)}")
                return ("f", val, args)
            if val in CONSTS:
                return ("n", CONSTS[val])
            if val in FUNCS:
                raise FormulaError(f"{val} is a function – write {val}(…)")
            if val not in self.allowed:
                raise FormulaError(f"unknown name '{val}'" + _suggest(val, self.allowed | set(CONSTS)))
            self.used.add(val)
            return ("v", val)
        if kind == "o" and val == "(":
            self.take("(")
            a = self.expr(d + 1)
            self.take(")")
            return a
        raise FormulaError(f"unexpected '{val}'" if val else "the formula ends too early")


def _suggest(name: str, pool: Iterable[str]) -> str:
    import difflib
    m = difflib.get_close_matches(name, sorted(pool), n=1)
    return f" – did you mean '{m[0]}'?" if m else ""


# ── code generation ──────────────────────────────────────────────────────────
_CMP = {"<", ">", "<=", ">=", "==", "!="}


def _py(n) -> str:
    k = n[0]
    if k == "n":
        return repr(float(n[1]))
    if k == "v":
        return f"V[{n[1]!r}]"
    if k == "f":
        return f"F_{n[1]}(" + ", ".join(_py(a) for a in n[2]) + ")"
    if k == "u":
        return f"(-({_py(n[2])}))" if n[1] == "-" else f"(0.0 if _tr({_py(n[2])}) else 1.0)"
    if k == "t":
        return f"(({_py(n[2])}) if _tr({_py(n[1])}) else ({_py(n[3])}))"
    op, a, b = n[1], _py(n[2]), _py(n[3])
    if op in ("+", "-", "*"):
        return f"(({a}) {op} ({b}))"
    if op == "/":
        return f"_div({a}, {b})"
    if op == "%":
        return f"_mod({a}, {b})"
    if op == "^":
        return f"_pow({a}, {b})"
    if op in _CMP:
        return f"(1.0 if ({a}) {op} ({b}) else 0.0)"
    if op == "and":
        return f"(1.0 if (_tr({a}) and _tr({b})) else 0.0)"
    return f"(1.0 if (_tr({a}) or _tr({b})) else 0.0)"


def to_js(tree) -> str:
    """JavaScript source for a checked tree (uses V.<name> and F.<name>, see obs_motion.MATH_JS)."""
    k = tree[0]
    if k == "n":
        v = float(tree[1])
        return repr(v) if v >= 0 else f"({v!r})"
    if k == "v":
        return f"(+V.{tree[1]}||0)"
    if k == "f":
        return f"F.{tree[1]}(" + ",".join(to_js(a) for a in tree[2]) + ")"
    if k == "u":
        return f"(-({to_js(tree[2])}))" if tree[1] == "-" else f"(({to_js(tree[2])})?0:1)"
    if k == "t":
        return f"(({to_js(tree[1])})?({to_js(tree[2])}):({to_js(tree[3])}))"
    op, a, b = tree[1], to_js(tree[2]), to_js(tree[3])
    if op in ("+", "-", "*"):
        return f"(({a}){op}({b}))"
    if op == "/":
        return f"F._div({a},{b})"
    if op == "%":
        return f"F._mod({a},{b})"
    if op == "^":
        return f"F.pow({a},{b})"
    if op in _CMP:
        jop = {"==": "===", "!=": "!=="}.get(op, op)
        return f"((({a}){jop}({b}))?1:0)"
    if op == "and":
        return f"((({a})&&({b}))?1:0)"
    return f"((({a})||({b}))?1:0)"


_GLOBALS = {"__builtins__": {}, "_fin": _fin, "_div": _div, "_mod": _mod, "_pow": _pow, "_tr": _tr}
_GLOBALS.update({f"F_{k}": v for k, v in PY_FUNCS.items()})


class Env(dict):
    """Variables for a formula; anything not set is 0."""

    def __missing__(self, key):
        return 0.0


class Formula:
    __slots__ = ("src", "tree", "used", "fn", "const")

    def __init__(self, src: str, tree, used: FrozenSet[str]):
        self.src, self.tree, self.used = src, tree, used
        code = compile("lambda V: _fin(" + _py(tree) + ")", "<formula>", "eval")
        self.fn = eval(code, dict(_GLOBALS))                 # generated only from the checked tree – see module doc
        self.const = None if used else self.fn(Env())

    def __call__(self, env: Optional[dict] = None) -> float:
        if self.const is not None:
            return self.const
        try:
            return self.fn(env if isinstance(env, Env) else Env(env or {}))
        except Exception:                                    # OverflowError in ** of big ints etc.
            return 0.0

    def js(self) -> str:
        return to_js(self.tree)

    def uses(self, *names) -> bool:
        return any(n in self.used for n in names)

    def __repr__(self):
        return f"Formula({self.src!r})"


_CACHE: Dict[Tuple[str, FrozenSet[str]], Formula] = {}


def compile_formula(src, allowed: FrozenSet[str] = MOTION_VARS) -> Formula:
    """A checked Formula, or FormulaError with a short, human message."""
    if isinstance(src, bool):
        raise FormulaError("a formula must be a number or text like \"sin(t)*5\"")
    if isinstance(src, (int, float)):
        src = repr(float(src))
    if not isinstance(src, str):
        raise FormulaError("a formula must be a number or text like \"sin(t)*5\"")
    src = src.strip()
    if not src:
        raise FormulaError("the formula is empty")
    if len(src) > MAX_LEN:
        raise FormulaError(f"the formula is longer than {MAX_LEN} characters")
    key = (src, allowed)
    f = _CACHE.get(key)
    if f is None:
        p = _P(_tokens(src), allowed)
        tree = p.expr()
        if p.i != len(p.t):
            raise FormulaError(f"unexpected '{p.peek()[1]}'")
        f = Formula(src, tree, frozenset(p.used))
        if len(_CACHE) > 4000:
            _CACHE.clear()
        _CACHE[key] = f
    return f


def check(src, allowed: FrozenSet[str] = MOTION_VARS) -> Optional[str]:
    """None if the formula is fine, else the error message (for the editor)."""
    try:
        compile_formula(src, allowed)
        return None
    except FormulaError as e:
        return str(e)


def evaluate(src, env: Optional[dict] = None, allowed: FrozenSet[str] = ALL_VARS) -> float:
    return compile_formula(src, allowed)(env)
