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
| One picture | at most 6 MB (a bigger sprite sheet than 4096 × 4096 pixels is scaled down when loaded) |
| Whole pack | at most 20 MB |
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
| badges (`badges.images`) | square, e.g. `0 0 32 32` | fitted into the badge size (≈ the name's height) |
| frame pictures (`shape.box.frame`) | any size; corners as big as `slice` | 9-slice stretched over the box |

Inside an SVG, references to its own parts (`fill="url(#grad)"`, `<defs>`, `<use href="#a">`) are fine – only links
to other files or the internet are refused. Every picture is drawn on its own, never pasted into a page, so the same
`id` in different files can't clash.


---

## 2. `pack.json` at a glance

```json
{
  "format": 1,
  "id": "my_pack",
  "version": "1.0.0",
  "min_app": "4.6",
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
| `min_app` | no | oldest RetChat that can use it. Use `"4.6"` when the pack has `motion`, the new `shape` parts, `badges`, `counters`, `states` or a `routine`: without it RetChat 4.5 would load the pack and simply leave those parts out (the validator warns). |
| `name` | yes | a text (see *Texts*) shown on the theme button and in the pack list |
| `author` | no | who made it |
| `category` | no | where the theme button goes: `"downloaded"` (default – the *Downloaded themes* row) , `"game"` (with the built-in *Game themes*) or `"streamer"` (with the *Streamer themes*) |
| `theme` | at least one of the two (both is fine) | a chat theme (section 3) |
| `users` | at least one of the two (both is fine) | special looks for chat names (section 4) |

**Art shorthand:** wherever a picture or an animation (*Art*, section 5) is asked for – `art`, `states.*`,
`badges.images.*`, a mover, a decor – a plain file name is the same as `{"image": "file.svg"}`.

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
                 "glow": {"color": "#ff6a00", "strength": 0.45, "pulse": 0},
                 "box": { … }, "tab": { … }, "avatar": { … }, "gap": 8},
  "motion":     {"enter": { … }, "idle": { … }, "stack": { … }, "exit": { … }, "react": [ … ]},
  "badges":     {"size": 1.2, "style": "pill", "images": { … }},
  "counters":   {"outline": "#ff4655", "fill": "#0f1923", "text": "#ece8e1", "accent": "#ff4655", "accent2": "#7a1d26"},
  "events":     {"box": "#150b09ee", "border": "#ff7a1a", "name": "#ffd23f", "pattern": "dots", "corners": "cut"},
  "bars":       {"track": "#150b09e6", "palette": ["#ff7a1a", "#ffd23f"], "shape": "soft", "glow": 0.8},
  "games":      {"box": "#150b09ee", "poll": "#ff7a1a", "raffle": "#ffd23f", "texture": "grill.svg"},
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
| `box`, `tab`, `avatar`, `gap`, `compact_radius` | | **the message's own shape and sizes** – see *Shape and sizes* below |

#### Shape and sizes (4.6)
Give any of these to change the form of every message, not only its colours (an angled "game" look, a speech
bubble, a ticket …). Leave them out for the usual rounded box.

```json
"shape": {"radius": 4, "border_width": 1.5,
  "box": {"corners": {"top-end": {"cut": 6}, "bottom-end": {"cut": 12}, "bottom-start": "square"},
          "padding": [8, 14], "slant": 0, "accent": {"side": "start", "width": 3, "color": "#ff4655"}},
  "tab": {"corners": {"top-start": "square", "top-end": {"cut": 9}}, "padding": [4, 12], "extra": 8},
  "avatar": {"shape": "hexagon", "size": 1.1, "ring": 2},
  "gap": 10, "compact_radius": 4}
```
| Key | Values | Meaning |
|---|---|---|
| `box.corners` | per corner: `top-start` `top-end` `bottom-end` `bottom-start` (or `all`) | each corner is a kind, a number (round with that radius) or `{"kind": size}`. Kinds: `round`, `cut` (angled), `notch` (a square bite), `square`, `scoop` (curved inwards). A kind without a size uses `radius`. *start* is the left side in left-to-right messages – right-to-left ones are mirrored. In the *Bubbles* layout the box's top-start corner sits under the name tab and is always square. Corners and paths are for *Bubbles*; the one-line *Compact* layout uses `compact_radius`, and event cards keep their own rounded look. |
| `box.padding` | `[vertical, horizontal]` px, 0–40 | space between the box edge and the text (default `[7, 12]`) |
| `box.slant` | −40…40 px | the top of the box leans over by this much (parallelogram); the text stays straight |
| `box.path` | 3–40 points `[x, y]` | **any outline**: each x and y is a formula (*Maths*) with `w` `h` (box size), `t` (seconds – the shape can move!) and `dir`. Replaces `corners`. Example wavy bottom: `[["0","0"],["w","0"],["w","h-8"],["w*0.5","h-8+sin(t*3)*4"],["0","h-8"]]` |
| `box.accent` | `side` (`start` `end` `top` `bottom`), `width` 1–12, `color` | a coloured bar along one edge, inside the box |
| `box.frame` | `image`, `slice` (one number or `[top, right, bottom, left]` px) | a **9-slice frame picture**: its corners stay sharp, its edges stretch to any message size – the way game menus draw panels. Draw the frame at any size with a transparent middle (or a filled one). |
| `tab.corners` | `top-start` `top-end` (or `all`) | like `box.corners` (the tab's bottom joins the box) |
| `tab.padding` | `[vertical, horizontal]` px, 0–30 | default `[4, 10]` – a bigger vertical value makes a taller name tab |
| `tab.extra` | 0–60 px | extra room at the end of the tab (for a cut corner or a stripe) |
| `tab.full` | true/false/`"bar"` | no separate tab: the name is the header of **one smooth card** as wide as the message (give `colors.tab` the same colour as `colors.box`). `"bar"` = the same, but the header keeps its own colour and texture, like the title bar of a window |
| `tab.path` | points like `box.path` | any outline for the name tab (`w` `h` = tab size) |
| `avatar.shape` | `circle` `rounded` `square` `hexagon` `diamond` `octagon` `none` | shape of the profile pictures (`none` hides them) |
| `avatar.size` | 0.5–2 | picture size × |
| `avatar.ring` | 0–6 px | the line around the picture |
| `gap` | 0–40 px | space between messages |
| `compact_radius` | 0–20 px | corner roundness in the *Compact* layout |
| `compact_fill` | 0–1 | **(5.4)** *Compact* layout: how solid the message strips are, × `box_opacity` (without it: 0.55 in the app, only an outline on the OBS page; with it both are filled the same). Use 0.85 or more when the background is bright or busy. |
| `variants` | up to 8 × `{"box": {"corners": …}, "tab": {"corners": …}}` | **(5.2)** each message gets one of these corner sets, so the messages are not all the same shape; only the corners it names change, `{}` = the theme's own. Example: `[{}, {"box": {"corners": {"bottom-end": 26}}}, {"tab": {"corners": {"top-start": 20}}}]` |

The streamer can still override all of this with *Appearance ▸ Messages ▸ Shape ▸ My shape*.

### motion – how messages appear, move, leave and react (4.6)
Message animation written as **maths** – no fixed list of effects: every value is a formula (see *Maths*).

```json
"motion": {
  "enter": {"duration": 0.45, "scale": "back(p)", "x": "(1-ease_out(p))*-60*dir", "opacity": "clamp(p*3)"},
  "idle":  {"y": "sin(age*2+seed*6)*2", "rotate": "sin(age*1.3+i)*0.6"},
  "stack": {"duration": 0.35, "ease": "back(p)"},
  "exit":  {"duration": 0.5, "y": "p*p*140", "rotate": "p*30*dir", "opacity": "1-p"},
  "react": [{"on": ["donate", "sub", "gift"], "target": "all", "duration": 0.7, "x": "sin(p*50)*7*(1-p)"},
            {"on": ["trigger"], "target": "self", "duration": 0.8, "scale": "1+sin(p*pi)*0.15"}],
  "for":   {"event": {"enter": {"duration": 0.6, "scale": "elastic(p)"}}}
}
```
| Part | When | Keys |
|---|---|---|
| `enter` | a new message appears (`p` goes 0 → 1 over `duration` 0–5 s) | movement outputs, `clip`, `slices` |
| `idle` | all the time while it is shown (use `age`, `t` = `age`) | movement outputs |
| `stack` | older messages make room for a new one | only `duration` 0–3 s (default 0.26) and `ease`: a formula of `p` (0 → 1, also `t`, `d`) that says how far the glide is – `ease_out(p)` glides (default), `back(p)` overshoots, `bounce(p)` bounces, `1` jumps. No movement outputs here. |
| `exit` | the message leaves: *Fade out after* time ran out, the chat is over its message limit, or a moderator deleted it (played faster) | movement outputs, `clip`, `slices` |
| `react` | up to 8 reactions: `on` = list of `new_message` `trigger` `event` `donate` `sub` `gift` `redeem` `follow` `raid` `notice` `special` `mod` `vip` `first` `burst` `hit` (5.4: a character stomped on or swiped at the message, see *Characters*); `target` = `self` (the message that set it off), `all` or `others`; `duration` 0.05–10 s | movement outputs |
| `for` | a different motion for some messages: keys `event` `trigger` `special` `sub` `mod` `vip` `first` `bot` (the first that matches, in that order, wins) | any of the parts above. **Each part replaces only that part**: a `for.special` with just `enter` keeps the main `idle`, `stack`, `exit` and `react`. |

**Kinds of messages** (used by `for`, `react.on`, routine `when` / `target` and the 1/0 formula flags):

| Kind | Meaning |
|---|---|
| `new_message` | any new chat message (not the old ones RetChat shows when it starts) |
| `special` | a message from a name that has a special look – built into RetChat or from a pack's `users` |
| `trigger` | a message that counts toward one of the streamer's triggers (it glows in the trigger's colour) |
| `event` | any event card: a redeem, follow, sub, gift, donation, raid or announcement; each also has its own kind `redeem` `follow` `sub` `gift` `donate` `raid` `notice` (`notice` = an announcement) |
| `sub` / `mod` / `vip` | written by a subscriber / moderator (or the streamer) / VIP |
| `first` | the site says it is the person's first message in this channel (not every site tells) |
| `bot` | a bot (only shown when the streamer shows bot messages) |
| `me` | the streamer's own message, when the site marks it |
| `burst` | a big theme effect (*big_effects*) has just started on this message |

**Movement outputs** (each a formula): `x` `y` (px, + = right / down), `scale`, `sx` `sy` (width / height ×),
`rotate` `skew_x` `skew_y` (degrees), `opacity` (0–1). Parts that run at the same time add up (positions) or
multiply (scales, opacity).

**`clip`** cuts part of the message away: `{"start": "…", "end": "…", "top": "…", "bottom": "…"}` (or `left` /
`right`), each 0 = nothing cut … 1 = all of it. `"end": "1-ease_out(p)"` reveals the message from its start side –
a typewriter / cut-in.

**`slices`** cuts the message into strips that move on their own: `{"count": 8, "dir": "h", "x": "…", "y": "…",
"opacity": "…", "scale": "…", "rotate": "…"}` – `count` 2–24 (default 6); the *key* `dir` is `h` = horizontal strips
(default) or `v` = vertical ones – not to be mixed up with the *variable* `dir` (1 / −1) inside formulas. In the
formulas `k` is the strip: strip number ÷ (count − 1), so 0 = the top strip (`h`) or the left one (`v`) … 1 = the
bottom / right one (strips are not mirrored for right-to-left). `k` only exists inside `slices`.
`"x": "(1-ease_out(clamp(p*1.7-k*0.7)))*-140*dir"` lets them fly in one after another. A part may have both `clip`
(cuts the whole message) and `slices`.

The same formulas run in the app, the overlay and the OBS page. The streamer can pick another animation or make
their own (*Appearance ▸ Motion*); “The theme's own” uses this one.

### badges – platform logos and badges (4.6)
```json
"badges": {"size": 1.3, "style": "pill", "bg": "#ffffff22", "ring": "#ff4655", "position": "before",
           "show": true, "platform": true,
           "images": {"moderator": {"sheet": "mod_spin.png", "frames": 48, "columns": 8, "fps": 24},
                      "vip": "crown.svg", "subscriber": {"frames": ["sub1.svg", "sub2.svg"], "fps": 4},
                      "kick": "kick_logo.svg", "*": "star.svg"},
           "motion": {"type": "pulse", "amount": 10, "speed": 12}}
```
| Key | Values | Meaning |
|---|---|---|
| `size` | 0.5–2.5 | badge and logo size × |
| `style` | `plain` `pill` `ring` `glow` | `pill` = on a rounded patch (`bg` colour, default `#000000aa`), `ring` = in a circle (`ring` colour, else the theme's border colour), `glow` = a soft glow (`ring` colour) |
| `position` | `before` · `after` | before or after the name |
| `show` / `platform` | true/false | hide all badges / the site logo |
| `images` | per kind: `broadcaster` `moderator` `vip` `subscriber` `founder` `og` `staff` `verified` `partner` `friend` `sub_gifter`, a site (`kick` `twitch` `youtube` `aparat` `onefa` = its logo), or `*` = every other badge | the theme's own picture – any *Art*, so it can be **animated** (frames, a sprite sheet or a GIF) |
| `motion` | a **named** motion: `pulse` `bob` `spin` `float` with `amount` / `speed` (*Motion*) – no keyframes | extra movement for the theme's own badge pictures |

(In the example, `"frames": 48` is a number because it goes with `sheet`; with separate files `frames` is a list –
see *Art*.)

### counters – viewer counter colours (4.6)
`{"outline": "#…", "fill": "#…", "text": "#…", "accent": "#…", "accent2": "#…", "accent_text": "#…",
"total_outline": "#…", "radius": 6, "glow": true}` – site chips use `outline` / `fill` / `text`; the total chip is a
gradient `accent` → `accent2` with `accent_text`; `total_outline` draws a line around it. `radius` 0–30 px (leave
out for round pills). `glow` true/false: a soft halo in the `accent` colour around the total chip (default: on for
effect and pack themes). Any colour left out is worked out from the theme's own colours. Used while the streamer
keeps *Viewers ▸ Follow the chat theme* on.

### events – how donation / sub / gift cards look (4.6)
Event cards (a donation, sub, gift, redeem, follow, raid or announcement) are drawn in the theme's own style. Without
`events` a pack's cards use its `colors` (box, tab, border, name, text); give `events` to design them:

```json
"events": {"box": "#150b09ee", "box2": "#3a0d08ee", "border": "#ff7a1a", "border_width": 2, "text": "#fff4e8",
           "name": "#ffd23f", "accent": "kind", "corners": "cut", "radius": 12, "pattern": "dots",
           "pattern_color": "#ffd23f18", "glow": 0.8, "glow_color": "#ff6a00", "bar": "start", "bar_width": 4,
           "font": "Arial Black", "caps": false, "texture": "halftone.svg", "texture_opacity": 0.4,
           "kinds": {"donate": "#ffd23f", "raid": "#ff2a2a"}}
```
| Key | Values | Meaning |
|---|---|---|
| `box`, `box2` | colours | the card – `box2` makes it a top → bottom gradient |
| `border`, `border_width` | colour, 0–6 px | the outline |
| `text` | colour | the sentence (“… donated $5”) and the viewer's note |
| `name` | colour or `"kind"` | the viewer's name; `"kind"` = the colour of the event kind (default: the theme's name colour) |
| `accent` | colour or `"kind"` | the accent bar and tint; `"kind"` (default) keeps a colour per kind – green donation, purple sub … – so people still see what happened |
| `kinds` | `donate` `sub` `gift` `redeem` `follow` `raid` `notice` → colour | your own colour for some kinds (accent, and `name` when it is `"kind"`) |
| `corners`, `radius` | `round` `cut` `square` `ticket`, 0–30 px | the card's shape (`ticket` = round notches in both sides) |
| `pattern`, `pattern_color` | `none` `stripes` `grid` `scan` `dots` `hatch` `checks` `pixel` `wave`, colour (use a see-through one, e.g. `#ffffff18`) | a drawn texture over the card |
| `texture`, `texture_opacity` | picture, 0–1 | a tile picture of the pack over the card |
| `glow`, `glow_color` | 0–1.5, colour or `"kind"` | the soft glow around it (it flares up when the card arrives) |
| `bar`, `bar_width` | `start` `top` `bottom` `none`, 0–12 px | where the accent bar sits |
| `font`, `caps` | a Windows font, true/false | the card's font, upper-case names |

### bars – how trigger progress bars look (4.6)
With **Bars follow the chat theme** on (Appearance ▸ Triggers, the default), the trigger bars over the
chat take the theme's look. The on-screen countdown of blocking triggers always does. Without `bars` a pack's bars use its `events` / `colors` and its box `texture`; give
`bars` to design them:

```json
"bars": {"track": "#150b09e6", "palette": ["#ff7a1a", "#ffd23f", "#c4161c"], "fill2": "#ffd23f",
         "border": "#ff7a1a", "border_width": 1.6, "shape": "soft", "segments": 0, "glow": 0.8, "glow_color": "#ff6a00",
         "texture": "grill.svg", "texture_opacity": 0.35, "label": "#fff4e8", "font": "Arial Black", "caps": false,
         "gloss": true}
```
| Key | Values | Meaning |
|---|---|---|
| `track` | colour | the empty part of the bar |
| `palette` | up to 6 colours | the fill of bar 1, 2, 3 … (it repeats), so several bars stay easy to tell apart; `fill` alone sets the first |
| `fill2` | colour | the first bar's fill fades to this colour (the others fade to a lighter shade of their own) |
| `border`, `border_width` | colour, 0–6 px | the outline |
| `shape` | `round` `soft` `square` `cut` `slant` `pixel` | pill, small corners, square, angled corners, a parallelogram, stepped pixel corners |
| `segments` | 0–40 | 0 = one smooth fill; more = the fill is drawn as that many blocks (an XP / health bar) |
| `texture`, `texture_opacity` | picture, 0–1 | a tile picture of the pack over the fill (fainter on the track) |
| `glow`, `glow_color` | 0–1.5, colour | the soft glow around the bars (it pulses when a trigger fires) |
| `label`, `font`, `caps` | colour, a Windows font, true/false | the text on the bar |
| `gloss` | true/false | a shiny top half on the fill |
| `complete` | an animation name (below) | what plays when a bar fills up – and its small version each time the bar moves forward |
| `complete_image` | picture | your own particle picture for that animation (used by `ink`, `slash`, `jelly`, `squirt`; the others draw their own shapes) |

Animations: `decode` (the label decodes, code falls), `zap` (lightning), `ignite` (flames), `melt` (dripping),
`shimmer` (rainbow light), `glitch`, `retro` (neon scan lines), `bubble`, `flicker` (neon flicker), `goal` (a ball rolls
in), `spike` (shards burst), `plant` (a blinking beacon), `shield` (shield cells), `airdrop` (a crate drops in),
`levelup` (golden rays, +1), `wanted` (stars pop), `xp` (orbs fly in, LEVEL UP), `sizzle` (steam), `venom` (drips),
`liquid` (a glass sheen and drops), `shine`, `sparkle`, `confetti`, `petals`, `splash`, `ink` (ink splats), `drizzle` (rain), `slash` (a blade cut),
`jelly` (your picture floats up), `loaded` (pixels, your picture and LOADED!), `gleam` (a fine golden light), `squirt` (sauce bursts).

### games – how the poll / raffle box looks (4.7)
With **Follow the chat theme** on (Games tab, the default), the chat games' box takes the theme's look in the app,
the overlay and on OBS. Without `games` it is built from your `events` card (box, border, corners, font, pattern), your
box `texture` and your `bars` palette; give `games` to design it:

```json
"games": {"box": "#150b09ee", "box2": "#2a120c", "border": "#ff7a1a", "border_width": 1.6,
          "text": "#fff4e8", "muted": "#c9a58f", "poll": "#ff7a1a", "raffle": "#ffd23f", "win": "#ffe27a",
          "options": ["#ff7a1a", "#ffd23f", "#c4161c", "#7ac943", "#3fa9f5", "#b36bff"],
          "texture": "grill.svg", "texture_opacity": 0.35, "tint": true}
```
| Key | Values | Meaning |
|---|---|---|
| `box`, `box2` | colours | the card's background (top → bottom); its shape and corners come from `events` |
| `border`, `border_width` | colour, 0–6 px | the outline |
| `text`, `muted` | colours | the question / names, and the small lines (votes, "Type 1, 2 …") |
| `poll`, `raffle`, `win` | colours | the poll's and raffle's accent (title, top strip, "Type !join"), and the winner's colour – RetChat makes them darker or lighter if they wouldn't read on the card |
| `options` | up to 6 colours | the bars of poll options 1–6 |
| `texture`, `texture_opacity` | picture, 0–1 | a tile picture over the card (default 0.35) |
| `tint` | true/false | true (default): the texture is drawn in one colour that reads on the card; false: in its own colours |
| `pattern`, `pattern_color` | a pattern name, colour | a drawn pattern instead of a texture (`stripes` `grid` `scan` `dots` `hatch` `checks` `pixel` `wave`) |

With the switch off, bars use each trigger's own colour as before.

### name_font
`family` (a font installed on Windows, e.g. `"Arial Black"`, `"Bahnschrift"`, `"Consolas"`; if it is missing the
normal chat font is used), `weight` 100–900, `italic` true/false, `caps` true/false (UPPER CASE), `spacing` −10…40
(extra letter spacing in %).

### textures
Small seamless tile pictures repeated over the message `box` and/or name `tab`; `opacity` 0–1.
`drift` (5.2): `[x, y]` px per second (−40…40) – the box texture slowly moves (e.g. `[2.5, -4]`: dots float up and a
little sideways); each message is a little out of step.
`scatter` (5.2): `true` – every message starts at its own random spot of the box tile, so no two messages look alike.
Draw a big tile (e.g. 160 × 160) with the dots / marks placed at random and it never looks like a pattern.

### decor – pictures stuck to every message
Up to 14 (only the first 6 before 5.4) – with `group` they take turns, so one message still shows only a few.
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
| `group` | a name | **variety (5.2)**: of all decors with the same group, each message shows only one (picked at random) – ears on one message, a flower on the next |
| `chance` | 0–1 | the share of messages that show it (default 1 = all) |
| `fill` | true/false | **(5.4)** with `stretch-…`: the whole picture is stretched over the width on the OBS page too, like in the app (without it OBS may show only a part of a wide picture) |
| `slide` | 0–1 | it sits at a random spot along its edge, up to this part of the free room (from its corner toward the other side) |
| `phase` | `same` · `random` | `random`: each message starts its animation and motion at another moment, so they don't all move together |
| `special` | true/false | **(5.4)** `false`: not on messages whose writer has a special look – so it never covers their character |

```json
{"sheet": "ears.webp", "frames": 24, "columns": 6, "fps": 12, "on": "tab", "anchor": "top-left", "size": 30,
 "inside": false, "group": "tab", "chance": 0.75, "slide": 0.8, "phase": "random"}
```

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
  | `repeat` | true/false | **(5.4)** `bottom` / `top` / `center` strips: the picture keeps its own proportions and repeats sideways instead of being stretched to the chat's width – draw it seamless (its right edge continues at its left edge). Older versions stretch it. |
  | `opacity` | 0–1 | |
  | `motion` | `{"type": "drift", "speed": 12}` | `drift` / `parallax` (half speed) scroll sideways forever, `speed` px/s; other motions move the whole layer |

- `particles` (max 6 groups): many small things floating around (bubbles, embers, stars).

  | Key | Values | Meaning |
  |---|---|---|
  | `image` or `emoji` | picture / up to 8 characters | |
  | `count` | 1–60 | how many |
  | `size` | 4–160 (range) | px |
  | `direction` | `up` `down` `left` `right` `float` | where they travel (anywhere in the chat area); they come back from the other side |
  | `speed` | 0–600 (range) | px/s (for `float`: how fast they drift around) |
  | `spin` | −720…720 | degrees per second (spinning ones start at a random angle; with 0 they stay upright – good for drips, rain and snow) |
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
  | `states` | `{"walk": art, "run": art, "jump": art, "fall": art, "sit": art, "idle": art, …}` | **different animations for what it is doing** (4.6). Missing ones fall back: `run`→`walk`, `fall`→`jump`, `sit`/`land`/`react`→`idle`, then the mover's own art. Give `"loop": false` in an art to stop on its last frame (a landing, a wave). |
  | `routine` | see *Characters that act on messages* | with `"path": "routine"` |

  **Paths** (all stay inside `bounds`):

  | `path` | Movement |
  |---|---|
  | `walk` | enters at one side, walks along the **bottom** of its area to the other side, waits `every` s, comes back the other way |
  | `bounce` | flies in a straight line and bounces off the edges of its area |
  | `float` | drifts slowly around the middle of its area |
  | `orbit` | circles around the middle of its area |
  | `points` | follows `points` in a loop |
  | `fall` / `rise` | falls down (rises up) through its area and starts again at a new spot |
  | `routine` | **acts on messages** – runs to a message, jumps on it, sits there … (below) |

  #### Characters that act on messages (`"path": "routine"`, 4.6)
  When something happens in chat the character plays its **routine**: a list of steps. It is drawn in front of the
  messages, stands on the top edge of a message box and **rides along when the chat scrolls**.

  ```json
  {"art": "walk1.svg", "size": 60, "path": "routine", "face": "right",
   "states": {"walk": {"frames": ["walk1.svg", "walk2.svg", "walk3.svg", "walk4.svg"], "fps": 10},
              "run": {"frames": ["run1.svg", "run2.svg"], "fps": 14}, "jump": "jump.svg", "sit": "sit.svg"},
   "routine": {"when": ["special", "donate"], "target": "self", "cooldown": 8, "chance": 1,
     "steps": [{"go": "target", "speed": 320}, {"jump": "target", "height": 70},
               {"stay": 4}, {"hop_messages": 2}, {"walk_top": 2, "speed": 80},
               {"jump": "floor"}, {"go": "offscreen"}]}}
  ```
  | Key | Values | Meaning |
  |---|---|---|
  | `when` | `always` `new_message` `trigger` `event` `donate` `sub` `gift` `redeem` `follow` `raid` `notice` `special` `mod` `vip` `first` `burst` | what starts it (`always` = again and again with the newest message) |
  | `target` | `self` (the message that started it) `newest` `newest_special` `trigger` `event` `random` | which message it goes to |
  | `cooldown` | 0–600 s | rest after a routine |
  | `chance` | 0–1 | how often it reacts (0.3 = about every third time) |
| `reach` | 1–30 | (5.2) the highest message, counted from the newest, that `up` / `down` / `random` jumps may go to – never more than the messages on screen (default 30). With a reach below 30 the character also only jumps up from the floor onto the **bottom** message, so it climbs one message at a time |
| `leave` | `floor` `last` | (5.4) how it goes when its message scrolls away or is deleted: `floor` (default) = down to the floor and off, over the newest message; `last` = straight to the last of its `steps`, so give it a `free` path off the screen there that uses only `x` `y` `size` `W` `H` `p` |
  | `steps` | up to 16 | each step is an object with ONE of the keys below, plus optional `state` (which animation), `speed`, `height`, `duration`, `at` (where on the message, 0 = start … 1 = end, default 0.7) |

  For a routine mover `bounds`, `count` (always 1), `speed`, `every` and `points` are not used – it moves over the
  whole chat. `size`, `face`, `flip` (mirrors it when it moves left; default true), `opacity`, `motion` and
  `states` are used. It is always in front of the messages.

  | Step | Value | What it does | Shows (unless `state` says otherwise) | Defaults |
  |---|---|---|---|---|
  | `go` | `target` · `offscreen` · `floor` | walks along the floor (bottom of the chat) to below the message / off the nearest side / straight down to the floor | `walk`, or `run` when `speed` > 200 | `speed` 140 |
  | `jump` | `target` · `floor` · `next` · `up` · `down` · `random` | jumps in an arc onto the message, down to the floor, up to the next older message; (5.2) `up` / `down` = onto the message just above / below, `random` = one of the two, at a random spot (that message becomes the target). It never skips a message, and `floor` from a higher message first hops down one message at a time | `jump` while rising, `fall` while coming down | `height` 50 (a down hop uses less), `duration` 0.6 |
  | `stay` | seconds | sits on the message, following it as chat scrolls | `sit` | |
  | `walk_top` | seconds | walks back and forth on top of the message | `walk` | `speed` 60 |
  | `hop_messages` | 1–10 | jumps up from message to message; each jump makes that message the target, so later steps (`stay`, `walk_top` …) use the last one. `{"hop_messages": 1}` is the same as `{"jump": "next"}` | `jump` / `fall` | `height` 40, `duration` 0.55 per jump |
  | `peek` | seconds | pops up from behind the message's top edge and sinks again | `idle` | |
  | `free` | seconds | any path: `x` and `y` formulas (*Maths*) with `t` `p` `d`, the message `mx` `my` `mw` `mh`, start `x` `y`, `size`, `W` `H`, `seed`, `dir` | `walk` | |
  | `wait` | seconds | stands still (rides along if it stands on a message) | `idle` | |

  Any step may also give `"chance"` (0–1, 5.2): it is left out the other times, so the routine is not the same every
  time. With `"when": ["always"]`, `"target": "newest"`, a `reach` and a few `{"jump": "random"}` steps the character
  wanders up and down the chat in a random order, one message at a time.

  **Shaking the message (5.4):** a step may give `"hit"`: seconds after its start, or up to 8 of them. At those moments
  the message the character is on (or going to) gets the reaction `hit` – say what it does in `motion.react`. Match the
  times to the frames where the foot or paw lands: `{"stay": 1.25, "state": "stomp", "hit": [0.38, 0.88]}` with
  `{"on": ["hit"], "target": "self", "duration": 0.35, "y": "sin(p*pi*3)*4*(1-p)"}`.

  `land` and `react` (and your own names) only play when a step asks for them with `"state"`. A `"loop": false`
  animation starts when its state starts: for a jump, make it last about the jump's `duration`
  (frames ≈ duration × fps, e.g. 0.6 s × 20 fps = 12 frames).

  If its message scrolls away or is deleted it drops to the floor and walks off. A character still on screen at the
  end of the routine walks off by itself.

### big_effects (max 4; one is picked at random each time)
A big effect plays over the whole chat when a message gets one. Which messages get one is the streamer's choice
(*Appearance ▸ Style ▸ Big effects on messages*: special people – VIPs, mods, subs –, now and then at random, or both), so
it stays rare; RetChat picks one of the theme's big effects at random each time.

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
| `sprite` | art, `from`/`to` (`left` `right` `top` `bottom` `message` `center` = the middle of the chat at height `y`; the same for both = it stays there; `from` may also be `random-side` – then a side `to` becomes the opposite side), `y` 0–1 (height of the run), `size` 16–400 px, `count` 1–12, `stagger` 0–2 s between them, `spread` 0–200 px of random height, `route` (`line` `arc` `hop`), `flip` + `face` (mirrored when it runs left and `face` is `right`), `motion`, `loop` (false = a one-time animation that starts at its first frame) | characters run across (a parade when `count` > 1), or one big animation plays in place |
| `ring` | `color`, `max_radius` 20–800 px, `width` 1–20 px | a ring grows from the message |
| `text` | `text` (*Texts*), `color`, `outline` colour, `size` 12–120 px, `pop` true/false (pops in with a bounce), `font` (a Windows font), `y` 0–1 (in the middle of the chat at that height instead of above the message) | a big word pops up |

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
| frames | `"frames": ["a.svg", "b.svg", "c.svg"], "fps": 8` | a flip-book animation (up to 240 files, 1–60 fps) |
| sprite sheet | `"sheet": "run.png", "frames": 120, "columns": 12, "fps": 24` | frames in a grid in one picture (up to 512 frames) – **best for long animations** |

Any art can add `"loop": false` (stop on the last frame instead of starting again).
Repeat a file in `frames` to hold it longer (e.g. a blink: `["eyes.svg", "eyes.svg", "eyes.svg", "blink.svg"]`).

**How many frames?** frames = fps × how long the action lasts. Smooth movement needs 12–24 fps; 8 frames is fine for
a short loop but not for a long animation.

| Action | fps | Frames | Tip |
|---|---|---|---|
| walk cycle (one step left + right, ~1 s) | 24 | 24 | loop; first and last frame should join smoothly |
| run cycle (~0.5 s) | 24 | 12 | loop |
| idle / breathing (~3 s) | 12 | 36 | loop; small changes only |
| jump (take-off → air → land) | 24 | 12–18 | `"loop": false` |
| sit down + sit | 24 | 12 + a 2–4 frame loop | two states: `sit` can be the loop |
| long dance / entrance (~5 s) | 24 | 120 | sprite sheet |
| spinning badge (~2 s) | 24 | 48 | sprite sheet |

For **100+ frames** use one sprite sheet (PNG or WEBP, transparent background) instead of many files: 256–384 px per
frame is plenty (RetChat draws characters at 40–120 px). 120 frames of 256 px in 12 columns = a 3072 × 2560 sheet –
as WEBP usually 1–4 MB, well inside the 20 MB pack limit. All frames of one animation must be the same size, with the
character standing on the same spot (feet on the bottom edge) so it doesn't jump around.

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

## 6b. Maths (formulas)
Anything marked *formula* takes a small maths expression as text – `"sin(t*2)*6"`, `"back(p)"`, `"w-6"` – or a plain
number. It is **only maths**: RetChat reads it with its own calculator; nothing else can be named, so a formula can
never run code. Up to 300 characters. Wrong formulas are listed by `pack_tool.py validate` (and shown in red in the
app's Motion editor); impossible results (dividing by 0, `sqrt` of a negative …) become 0.

| Write | Means |
|---|---|
| `+ - * /` `%` `^` | add, subtract, multiply, divide, remainder, power (`p^2`) |
| `( )` | grouping |
| `a < b` `<=` `>` `>=` `==` `!=` | 1 when true, 0 when false |
| `and` `or` `not` (or `&&` `\|\|` `!`) | logic (0 = false, anything else = true) |
| `c ? a : b` | `a` when `c` is true, else `b` – e.g. `sub ? 6 : 0` |
| `pi` `tau` `e` | 3.14159…, 6.28318…, 2.71828… |

| Functions | |
|---|---|
| `sin cos tan asin acos atan atan2(y,x)` | angles in radians (`sin(t*2*pi)` = once per second) |
| `abs min max floor ceil round frac sqrt pow(a,b) exp log sign hypot(a,b)` | the usual |
| `clamp(x)` · `clamp(x, a, b)` | keep between 0 and 1 / between a and b |
| `lerp(a, b, t)` · `mix(a, b, t)` | from a to b as t goes 0 → 1 |
| `step(edge, x)` · `smooth(x)` · `smooth(a, b, x)` | 0/1 switch · soft 0→1 |
| `ease_in(p) ease_out(p) ease_inout(p)` | smooth starts / ends (p is kept between 0 and 1) |
| `back(p)` · `elastic(p)` · `bounce(p)` | overshoot · wobble · bounce at the end |
| `tri(x)` · `saw(x)` · `pulse(x)` · `pulse(x, duty)` | waves that repeat every 1: 0→1→0 · 0→1 · on/off |
| `noise(x)` · `rand(x)` | smooth random 0–1 · random 0–1 that stays the same for the same x |

**Variables** depend on where the formula is:

| Where | Variables |
|---|---|
| `motion` (message motion) | `p` progress 0→1 of the part, `t` seconds in it, `d` its length, `age` seconds since the message came, `i` place from the bottom (0 = newest), `n` number of messages, `w` `h` message size, `W` `H` chat size, `dir` 1 (or −1 right-to-left), `seed` random 0–1 per message, `k` strip 0–1 (slices), `ev` seconds since its last reaction, and 1/0 flags `sub` `mod` `vip` `trigger` `special` `event` `first` `bot` `me` |
| `shape` `path` points | `w` `h` (box or tab size), `t` seconds, `dir` |
| routine `free` steps | `t` `p` `d`, `mx` `my` `mw` `mh` (the message box), `x` `y` (where the step started), `size`, `W` `H`, `seed`, `dir` |

**Recipes**

| Effect | Formula(s) |
|---|---|
| pop in | enter `scale`: `back(p)`, `opacity`: `clamp(p*3)` |
| slide in from its side | enter `x`: `(1-ease_out(p))*-80*dir` |
| drop and bounce | enter `y`: `(1-bounce(p))*-60` |
| jelly | enter `sy`: `elastic(p)`, `sx`: `1+(1-elastic(p))*0.3` |
| cut in / typewriter | enter `clip`: `{"end": "1-ease_out(p)"}` |
| glitch | enter `x`: `(1-p)*(rand(floor(t*30)+seed*50)-0.5)*40`, `opacity`: `pulse(t*20, 0.3+p*0.7)` |
| strips fly in | enter `slices`: `{"count": 8, "x": "(1-ease_out(clamp(p*1.7-k*0.7)))*-140*dir"}` |
| float while shown | idle `y`: `sin(age*1.6+seed*6.3)*2.2` |
| wave down the chat | idle `y`: `sin(age*3-i*0.8)*3` |
| only subs wobble | idle `rotate`: `sub ? sin(age*4)*2 : 0` |
| fall away | exit `y`: `p*p*140`, `rotate`: `p*30*dir`, `opacity`: `1-p` |
| shrink away | exit `scale`: `1-ease_in(p)` |
| shake on a donation | react `on` `["donate"]`, `target` `all`: `x`: `sin(p*50)*7*(1-p)` |
| springy glide | stack `ease`: `back(p)` |

## 7. Test and publish

```
python src/pack_tool.py new my_pack              # a starting point
python src/pack_tool.py validate packs/my_pack   # errors must be fixed, warnings are hints
```
In RetChat: *Appearance ▸ Style ▸ Install from file…* → pick the folder (or a .zip) → the theme appears under
**Downloaded themes**; a look shows when that name chats. *Open packs folder* shows installed packs.

To publish for everybody: put the folder in `packs/` of the RetChat repository, run
`python src/pack_tool.py index packs` (writes `packs/index.json` with sizes and checksums) and push. Users get it with
**Get new themes** (or the bar that appears at start). Raise `version` for an update.

## 8. Examples in this folder
- `sausage_party/` – theme: walking hot dogs (4-frame walk cycle, bounded to the bottom strip), a bouncing hot dog in
  the top area, embers, flames + mustard decor, halftone texture, 3 big effects (parade, ketchup squirt, fire burst);
  since 1.1 also a cut-corner shape with a mustard accent bar, a pop-in motion that shakes on donations, mustard-bottle
  badges, counter colours, and **a hot dog that runs to special messages, jumps on top and sits there**.
- `ocean_jelly/` – theme: drifting waves layer, rising bubbles, floating jellyfish, 2 big effects; since 1.1 messages
  arrive as strips like a wave, float while shown, sink away, and have a scooped name tab with round pictures.
- `lolitadiary/` – a streamer theme (5.2): a fawn that jumps from message to message in a random order and lies down on
  them, messages that differ from each other (`group` / `chance` / `slide` / `phase` decor and shape `variants`),
  falling strawberries.
- `otokex/` – a streamer theme (5.4): a grumpy kitty that marches in, jumps from message to message, stomps and swipes at
  them so they shake (`hit`), sulks and puffs up her cheeks; a black cat peeks out behind donations.
- `demo_robot/` – a look for the name `retchat_demo`: a blinking robot pacing in its corner, speech bubbles, sparks.
