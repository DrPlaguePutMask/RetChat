# The donor's name inside your donation video

> The easy way: **🎨 Design the words…** in a gift donation makes all of this with the mouse, and **💾 Save as a file…** gives
> you the finished file. This page is for writing one by hand.

A **gift donation** (Donations ▸ 🎁 Gift donations) can write the donor's name, the amount and their text on its video. On a
simple file they stand at the lower edge. To choose the places and moments yourself, put a small text file next to the
video, with the same name:

```
my-video.webm
my-video.names.json
```

**As one file:** zip the two together and rename the zip to `my-donate.retgift`. That is a **special donate**: the streamer
picks it with ✨ *Special donate*, and nothing can get lost on the way. It holds exactly one video, GIF or picture (up to
600 MB) and one `.names.json`. With RetChat's code: `python src/gift_file.py my-video.webm my-donate.retgift`.

The names file is data only (no code) and at most 100 KB. RetChat checks it; if something is wrong, the activity log says what, and
the words go to the lower edge.

```json
{
  "names_version": 1,
  "size": [1920, 1080],
  "beat": {"first": 0.2, "every": 0.4, "decay": 0.1},
  "styles": {
    "name":   {"fill": [[0, "#ffffff"], [1, "#c9bcb8"]], "outline": "#7d0b08", "outline2": "#120203", "glow": "rgba(255,30,10,0.75)"},
    "amount": {"fill": [[0, "#fff6c4"], [1, "#f79a10"]], "outline": "#7a2a00", "outline2": "#120203", "glow": "rgba(255,120,0,0.75)"}
  },
  "lines": [
    {"text": "{name}", "x": 960, "y": 640, "size": 190, "max_width": 1640, "style": "name", "start": 1.8, "end": 4.98,
     "enter": {"type": "slam", "from": 3.2, "secs": 0.13}, "fade_out": 0.08},
    {"text": {"en": "DONATED!", "fa": "حمایت کرد!"}, "x": 960, "y": 775, "size": 78, "start": 2.6, "end": 4.98},
    {"text": "{amount}", "x": 960, "y": 960, "size": 170, "style": "amount", "start": 3.4, "end": 4.98, "pulse": 0.06},
    {"text": "{message}", "x": 960, "y": 150, "size": 75, "max_width": 1200, "start": 5, "end": 11}
  ]
}
```

| Key | Meaning |
|---|---|
| `size` | The canvas the places are written for – use the video's own size. |
| `lines` | Up to 40. A line with `{name}`, `{amount}` or `{message}` is left out when that is switched off in the gift donation or the donor gave none. |
| `text` | `{name}`, `{amount}`, `{message}` (the donor's text), or your own words (up to 80 letters), also per language (`en`, `fa`). |
| `{message}` | Stands on a line of its own: up to 120 letters in up to three rows, around `y`. Without such a line it shows at the top while the name stands at the bottom for 3 seconds or longer. |
| `x`, `y` | Middle of the words, and the line they stand on. |
| `size`, `max_width` | Height of the letters; longer names get smaller until they fit. |
| `start`, `end` | Seconds in the video. |
| `enter` | `slam` (flies in from big), `grow` (from small), `fade` (fades in) or `none`; `from` = size at the start, `secs` = how long. |
| `fade_out` | Seconds it takes to fade before `end`. |
| `pulse`, `beat` | Grows a little on every beat: `first` beat, one `every` … seconds, `decay` = how fast it calms down. |
| `styles` | Colours: `fill` from top (0) to bottom (1), `outline`, `outline2` (outer), `glow`. `#rrggbb` or `rgba(r,g,b,a)`. And the `lettering`, see below. |

## Lettering

The words are written in RetChat's own bold font, which has Persian and Latin letters. A style can ask for another lettering:

```json
"name": {"lettering": "calligraphy", "fill": [[0, "#fffaf0"], [1, "#f3cf95"]], "outline": "rgba(0,0,0,0)", "outline2": "rgba(14,22,54,0.32)", "glow": "rgba(255,214,150,0.7)"}
```

| `lettering` | Looks like |
|---|---|
| (not there) | RetChat's bold letters. |
| `calligraphy` | Persian in calligraphy (Nastaliq), Latin letters and digits in an elegant italic. The edges are half as thick. |
| `sausage` | Every letter laid out of grilled sausages, dots are slices. The edges are less than half as thick. |

- It is a name from this list, never a font name or a font file. Anything else gives the bold letters, and so does a RetChat
  older than this key.
- Calligraphy climbs high, most of all with گ and ک. Words that would reach more than 1.3 × `size` over their line (or
  0.5 × `size` under it) get smaller, so leave about that much room. The rows of a `{message}` stand further apart.
- Sausages bring their own colour: `fill` is not used (but keep it, an older RetChat writes bold letters with it). `outline`,
  `outline2` and `glow` count. A dark `outline` with a light `outline2` reads well on any picture:
  `"name": {"lettering": "sausage", "fill": [[0, "#ffb27a"], [1, "#7d1c08"]], "outline": "#2b0a04", "outline2": "#fff1d6", "glow": "rgba(0,0,0,0.55)"}`.
  They look best from a `size` of about 1/12 of the video's height. Letters RetChat's font doesn't have (Chinese, emojis …)
  keep their own shape, in the colours of a sausage.
- Sausages stand still. With `"move": "jelly"` in the same style they are soft: the words wobble like jelly when they have
  landed (after `enter`) and then dance a little as long as they show. Lines of more than 24 separate letters still stand still.
- Calligraphy and sausages are best for the name and the amount. A long `{message}` is easier to read in the bold letters.
