# RetChat packs – themes and special looks as files

A **pack** adds a chat **theme** and/or **special looks for chosen chat names** to RetChat without an app update.
RetChat downloads new packs from this folder on GitHub ("Get new themes"), or you install one with
*Appearance ▸ Style ▸ Install from file…*.

This page is written so that **a person or an AI model can make a complete pack from it alone**.
Packs are **data only**: one `pack.json` plus pictures. No code of any kind is ever run.

---

## 1. Folder

```
my_pack/                ← folder name = the pack id
  pack.json             ← everything about the pack (below)
  hero1.svg  hero2.svg  ← pictures used by pack.json (SVG, PNG, GIF or WEBP)
```

Limits (a pack that breaks one is refused, never half-loaded):

| Rule | Limit |
|---|---|
| Pictures | `.svg` `.png` `.gif` `.webp` only, plain names (`cat.svg`, no folders, no `..`) |
| One picture | at most 2 MB |
| Whole pack | at most 5 MB |
| `pack.json` | at most 256 KB, valid JSON |
| SVG | plain drawings: **no** `<script>`, no `on…=` attributes, no `<foreignObject>`, no links to the internet |

**SVG is the easiest format for AI models**: write the drawing as text. Every SVG needs
`xmlns="http://www.w3.org/2000/svg"` and a `viewBox`; `width`/`height` are not needed. Animations are made by listing
several frames (below), not with SVG/SMIL animation.

| Picture for | Good SVG size | How RetChat uses it |
|---|---|---|
| characters, movers, sprites | `viewBox="0 0 100 130"`, feet on the bottom edge | fitted into a square of `size` px, proportions kept |
| particles, burst pieces, decor, icon | any square-ish viewBox (e.g. `0 0 40 40`) | fitted into `size` px, proportions kept |
| textures (`textures`, `look.texture`) | a small seamless tile, 8–48 units square | repeated at that size |
| background `layers` with `bottom` / `top` | wide, e.g. `0 0 400 120`, with `preserveAspectRatio="none"` | stretched over the strip |


---

## 2. `pack.json` at a glance

```json
{
  "format": 1,
  "id": "my_pack",
  "version": "1.0.0",
  "min_app": "4.5",
  "name": {"en": "My Pack", "fa": "بسته‌ی من"},
  "author": "your name",
  "theme": { … },
  "users": [ … ]
}
```

| Key | Required | Meaning |
|---|---|---|
| `format` | yes | always `1` |
| `id` | yes | 2–40 characters: `a-z 0-9 _ -`, starts with a letter or digit. Must equal the folder name. |
| `version` | yes | e.g. `"1.0.0"`. Raise it to publish an update – RetChat installs higher versions. |
| `min_app` | no | oldest RetChat that can use it (`"4.5"`). |
| `name` | yes | a text (see *Texts*) shown on the theme button and in the pack list |
| `author` | no | who made it |
| `theme` | at least one of the two (both is fine) | a chat theme (section 3) |
| `users` | at least one of the two (both is fine) | special looks for chat names (section 4) |

**Texts** can be one string (`"Party"`) or both languages (`{"en": "Party", "fa": "مهمونی"}`).
**Colours** are `#rgb`, `#rrggbb` or `#rrggbbaa`. **Ranges** are a number (`40`) or `[min, max]` (`[20, 60]`) –
RetChat picks a random value in the range for each object. Numbers outside the allowed range are clamped and wrong
values fall back to a default (`pack_tool.py validate` lists these as warnings).

**Areas and positions** are always **parts of the chat area**: `x` from 0 (left) to 1 (right), `y` from 0 (top)
to 1 (bottom). So `{"x": [0, 1], "y": [0.85, 1]}` is a strip along the bottom 15 %.

---

## 3. `theme`

```json
"theme": {
  "colors":     {"text": "#fff4e8", "name": "#ffd23f", "box": "#150b09", "tab": "#c4161c",
                 "border": "#ff7a1a", "background": "#0a0505", "box_opacity": 0.93},
  "shape":      {"radius": 14, "border_width": 2, "outline": "#000000",
                 "glow": {"color": "#ff6a00", "strength": 0.45, "pulse": 0}},
  "name_font":  {"family": "Arial Black", "weight": 900, "italic": false, "caps": false, "spacing": 0},
  "textures":   {"box": "dots.svg", "tab": "stripes.svg", "opacity": 0.6},
  "decor":      [ … ],
  "icon":       "icon.svg",
  "background": {"gradient": ["#0a0505", "#2a0806"], "layers": [ … ], "particles": [ … ], "movers": [ … ]},
  "big_effects": [ … ],
  "rain":       {"image": "dog.svg", "size": 40}
}
```

### colors
| Key | What | Default |
|---|---|---|
| `text` | message text | `#e6e8ef` |
| `name` | user names | `#7cc4ff` |
| `box` | message box | `#1d2130` |
| `tab` | name tab above the box | `#2a3046` |
| `border` | box border + accent | `#3a4158` |
| `background` | colour behind the chat (when *Background opacity* > 0) | `#12131a` |
| `box_opacity` | 0–1, how solid the boxes are | 0.9 |

### shape
| Key | Range | Meaning |
|---|---|---|
| `radius` | 0–30 | corner roundness (0 = square) |
| `border_width` | 0–6 | border line |
| `outline` | colour | an extra thick outline around box + tab (comic look) – leave out for none |
| `glow.color` / `glow.strength` | colour / 0–1.5 | soft glow around each message |
| `glow.pulse` | 0–10 | 0 = steady, higher = the glow breathes faster |

### name_font
`family` (a font installed on Windows, e.g. `"Arial Black"`, `"Bahnschrift"`, `"Consolas"`; if it is missing the
normal chat font is used), `weight` 100–900, `italic` true/false, `caps` true/false (UPPER CASE), `spacing` −10…40
(extra letter spacing in %).

### textures
Small seamless tile pictures repeated over the message `box` and/or name `tab`; `opacity` 0–1.

### decor – pictures stuck to every message
```json
"decor": [
  {"image": "flames.svg",  "on": "box", "anchor": "top-right",      "size": 42, "opacity": 0.8},
  {"image": "mustard.svg", "on": "tab", "anchor": "stretch-bottom", "size": 6}
]
```
| Key | Values | Meaning |
|---|---|---|
| `image` / `frames` | picture(s) | see *Art* (section 5) |
| `on` | `box` · `tab` | stuck to the message box or the name tab |
| `anchor` | `top-left` `top-right` `bottom-left` `bottom-right` `top` `bottom` `left` `right` `center` `stretch-top` `stretch-bottom` | where; `stretch-…` makes a strip `size` px tall across the whole width |
| `size` | 4–200 | height in px |
| `inside` | true/false | true = cut to the box shape, false = may stick out half its size |
| `mirror_rtl` | true/false | flip for right-to-left (Persian) messages |
| `opacity`, `motion` | | see *Motion* |

### icon
The picture on the theme button (shown round). Without it RetChat uses the first mover or layer.

### background (drawn when *Background opacity* > 0)
- `gradient`: 1–4 colours from top to bottom.
- `layers` (max 5): big pictures, e.g. a skyline, waves, a pitch.

  | Key | Values | Meaning |
  |---|---|---|
  | `image` | picture | |
  | `anchor` | `bottom` `top` `center` `fill` `tile` | `bottom`/`top`: full width strip; `fill`: covers everything; `tile`: repeated pattern |
  | `height` | 0.05–1 | strip height as part of the chat area |
  | `opacity` | 0–1 | |
  | `motion` | `{"type": "drift", "speed": 12}` | `drift` / `parallax` (half speed) scroll sideways forever, `speed` px/s; other motions move the whole layer |

- `particles` (max 6 groups): many small things floating around (bubbles, embers, stars).

  | Key | Values | Meaning |
  |---|---|---|
  | `image` or `emoji` | picture / up to 8 characters | |
  | `count` | 1–60 | how many |
  | `size` | 4–160 (range) | px |
  | `direction` | `up` `down` `left` `right` `float` | where they travel; they come back from the other side |
  | `speed` | 0–600 (range) | px/s |
  | `spin` | −720…720 | degrees per second |
  | `fade` | true/false | fade in and out along the way |
  | `opacity` | 0–1 | |

- `movers` (max 8 groups): **characters and objects that move along a path inside their own area**.

  ```json
  {"frames": ["walk1.svg", "walk2.svg", "walk3.svg", "walk4.svg"], "fps": 8,
   "count": 1, "size": 56, "path": "walk", "bounds": {"x": [0, 1], "y": [0.86, 1]},
   "speed": 70, "every": 10, "flip": true, "face": "right", "opacity": 0.9,
   "motion": [{"t": 0, "rotate": -5}, {"t": 0.5, "rotate": 5}, {"t": 1, "rotate": -5}]}
  ```
  | Key | Values | Meaning |
  |---|---|---|
  | art | `image` / `frames` / `sheet` | see *Art*; or put them in `"art": {…}` |
  | `count` | 1–12 | how many of them |
  | `size` | 8–300 (range) | px (the picture fits in a size × size square) |
  | `bounds` | `{"x": [a, b], "y": [c, d]}` | **the area it may move in** (parts of the chat area). It never leaves it. |
  | `path` | see below | how it moves |
  | `points` | `[[x, y], …]` | for `path: points` – 2–16 points in the chat area, followed in a loop (points use the whole chat area; `bounds` is not used for this path) |
  | `speed` | 1–800 (range) | px/s along the path |
  | `every` | 0–120 | for `walk`: seconds of pause between crossings (0 = keeps walking) |
  | `flip` | true/false | mirror the picture when it moves left |
  | `face` | `right` · `left` | which way the picture looks as drawn |
  | `front` | true/false | in front of the messages instead of behind |
  | `opacity`, `motion` | | extra wobble on top of the path (*Motion*) |

  **Paths** (all stay inside `bounds`):

  | `path` | Movement |
  |---|---|
  | `walk` | enters at one side, walks along the **bottom** of its area to the other side, waits `every` s, comes back the other way |
  | `bounce` | flies in a straight line and bounces off the edges of its area |
  | `float` | drifts slowly around the middle of its area |
  | `orbit` | circles around the middle of its area |
  | `points` | follows `points` in a loop |
  | `fall` / `rise` | falls down (rises up) through its area and starts again at a new spot |

### big_effects (max 4; one is picked at random each time)
A big effect plays over the whole chat when a message gets one (rare – see *Big effects on messages*).

```json
{"name": {"en": "Hot-dog parade"}, "duration": 2.4, "steps": [
  {"sprite": {"frames": ["run1.svg", "run2.svg"], "fps": 10, "from": "random-side", "to": "right",
              "y": 0.6, "size": 64, "count": 6, "stagger": 0.16, "spread": 30, "route": "hop", "length": 1.5}},
  {"ring":   {"color": "#ffd23f", "max_radius": 200, "length": 0.6}}]}
```
`duration` 0.4–5 s – the effect is cut off after it, so keep every step's `at` + `length` inside it.
`name` is optional (for people reading the pack). Up to 8 `steps`. Each step is an object with ONE key – the step
type – and its settings inside, including `at` (start, seconds after the effect begins, default 0) and `length`
(seconds, default 1): `{"ring": {"color": "#fff", "at": 0.2, "length": 0.8}}`. Step types:

| Step | Keys | What it does |
|---|---|---|
| `flash` | `color`, `strength` 0–1 | the whole chat flashes and fades |
| `burst` | `image` or `emoji`, `count` 1–60, `speed` 0–900 (range, px/s), `size` 6–160 (range, px), `spin` −1440…1440 °/s, `gravity` −1200…1200 px/s² (negative = floats up) | things explode out of the message |
| `sprite` | art, `from`/`to` (`left` `right` `top` `bottom` `message`; `from` may also be `random-side` – then a side `to` becomes the opposite side), `y` 0–1 (height of the run), `size` 16–400 px, `count` 1–12, `stagger` 0–2 s between them, `spread` 0–200 px of random height, `route` (`line` `arc` `hop`), `flip` + `face` (mirrored when it runs left and `face` is `right`), `motion` | characters run across (a parade when `count` > 1) |
| `ring` | `color`, `max_radius` 20–800 px, `width` 1–20 px | a ring grows from the message |
| `text` | `text` (*Texts*), `color`, `outline` colour, `size` 12–120 px, `pop` true/false (pops in with a bounce) | a big word pops up above the message |

### rain
`{"image": "x.svg", "size": 32}` or `{"emoji": "🌭"}` – used when the theme rains now and then.

---

## 4. `users` – special looks for chat names

```json
"users": [{
  "names": ["retchat_demo"],
  "platforms": ["*"],
  "override": false,
  "look": {
    "colors": {"box": "#10142a", "border": "#7dfcff", "name": "#7dfcff"},
    "glow": {"color": "#7dfcff", "strength": 0.7, "pulse": 2},
    "texture": "circuit.svg", "texture_opacity": 0.6,
    "character": {"frames": ["robot1.svg", "robot2.svg"], "fps": 3, "size": 1.0, "side": "end",
                  "path": "walk", "speed": 30, "face": "right", "flip_rtl": true,
                  "motion": [{"t": 0, "y": 0}, {"t": 0.5, "y": -3}, {"t": 1, "y": 0}], "loop": 0.6},
    "say": {"lines": {"en": ["Beep boop!"], "fa": ["بیپ بوپ!"]}, "every": 6},
    "particles": [{"image": "spark.svg", "count": 6, "size": [6, 12], "speed": [10, 30], "spin": 180}]
  }
}]
```
| Key | Meaning |
|---|---|
| `names` | chat names (any case, `@` ignored). Only the exact name counts. |
| `platforms` | `["*"]` or some of `kick` `twitch` `youtube` `aparat` `onefa` |
| `override` | `true` = also replaces a look that is built into RetChat for that name |
| `look.colors` | `box`, `border`, `name` (any can be left out) |
| `look.glow` | `color`, `strength` 0–1.5, `pulse` 0–10 |
| `look.texture` | tile picture over the box, `texture_opacity` 0–1 |
| `look.character` | art + where/how it moves (below) |
| `look.say` | speech bubbles: `lines` (per language), one every `every` s (2–60) |
| `look.particles` | small things running around the edge of the message: `image`/`emoji`, `count` 1–60, `size` 4–160 (range), `speed` 0–600 (range, px/s), `spin` °/s, `opacity` 0–1 |

**Character paths** (its area is a strip at the end side of the message, or the whole message for `orbit`):

| `path` | Movement |
|---|---|
| `stand` | stands in its corner, looking at the text |
| `bounce` | hops in its corner |
| `peek` | hides behind the box and pops up every few seconds |
| `walk` | paces back and forth in a wider corner strip (turns round at each end) |
| `orbit` | a small version flies around the whole message |

`size` 0.3–2 scales it, `speed` 5–400 (walk / bounce / orbit speed), `fps` 1–30 for frames, `face` = which way it
looks as drawn, `flip_rtl` = mirror it in right-to-left messages, `motion` + `loop` (0.3–30 s) = extra wobble
(*Motion*). `side` is always `end` (the end of the message) for now.

---

## 5. Art (pictures that can move)

Anywhere a picture is asked for you can give:

| Form | Example | Meaning |
|---|---|---|
| one picture | `"image": "cat.svg"` | a still picture (an animated **GIF** plays by itself) |
| frames | `"frames": ["a.svg", "b.svg", "c.svg"], "fps": 8` | a flip-book animation (1–24 frames, 1–30 fps) |
| sprite sheet | `"sheet": "run.png", "frames": 8, "columns": 4, "fps": 12` | frames in a grid in one picture |

Repeat a file in `frames` to hold it longer (e.g. a blink: `["eyes.svg", "eyes.svg", "eyes.svg", "blink.svg"]`).

## 6. Motion (extra movement)

`motion` can be a named motion or keyframes:

| Motion | Keys | Movement |
|---|---|---|
| `{"type": "bob", "amount": 6, "speed": 10}` | `amount` px, `speed` | bobs up and down |
| `{"type": "float", "amount": 6, "speed": 10}` | `amount` px, `speed` | drifts in small loops |
| `{"type": "spin", "speed": 10}` | `speed` | turns: `speed` × 6 degrees per second |
| `{"type": "pulse", "amount": 8, "speed": 10}` | `amount` %, `speed` | grows and shrinks |
| `{"type": "drift", "speed": 12}` | px/s | (layers) scroll sideways |
| keyframes | `[{"t": 0, "x": 0, "y": 0, "rotate": 0, "scale": 1, "opacity": 1}, {"t": 1, …}]` | `t` 0–1, values in between are smoothed. They repeat every `loop` seconds for a user-look character and every 2 seconds everywhere else (movers, decor, layers, sprites). Make the last frame equal the first for a smooth loop. |

---

## 7. Test and publish

```
python pack_tool.py new my_pack              # a starting point
python pack_tool.py validate packs/my_pack   # errors must be fixed, warnings are hints
```
In RetChat: *Appearance ▸ Style ▸ Install from file…* → pick the folder (or a .zip) → the theme appears under
**Downloaded themes**; a look shows when that name chats. *Open packs folder* shows installed packs.

To publish for everybody: put the folder in `packs/` of the RetChat repository, run
`python pack_tool.py index packs` (writes `packs/index.json` with sizes and checksums) and push. Users get it with
**Get new themes** (or the bar that appears at start). Raise `version` for an update.

## 8. Examples in this folder
- `sausage_party/` – theme: walking hot dogs (4-frame walk cycle, bounded to the bottom strip), a bouncing hot dog in
  the top area, embers, flames + mustard decor, halftone texture, 3 big effects (parade, ketchup squirt, fire burst).
- `ocean_jelly/` – theme: drifting waves layer, rising bubbles, floating jellyfish, 2 big effects.
- `demo_robot/` – a look for the name `retchat_demo`: a blinking robot pacing in its corner, speech bubbles, sparks.
