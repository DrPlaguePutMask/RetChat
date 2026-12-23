<div align="center">

<a href="https://github.com/DrPlaguePutMask/RetChat/releases/latest/download/RetChat_5.12.exe"><img src="docs/download.png" alt="Download RetChat for Windows" width="560"></a>

**Version 5.12** · Windows 10 / 11 · one file, nothing to install · [all versions](../../releases)

<sub>If Windows says <i>"Windows protected your PC"</i>, click <b>More info → Run anyway</b>.</sub>

**English** · [فارسی](README.fa.md)

# RetChat

**Read live chat from Twitch, Kick, YouTube, Aparat (kos madarashun) and OneFa in one window, show it as an overlay on your game or stream, and let your chat press keys in your game.**

Made by **DrPlague** and **R3sTivE** · Watch R3sTivE on Kick: **[kick.com/r3stive](https://kick.com/r3stive)**

<br>

![Some of RetChat's chat themes: the R3sTivE and hamid_scorpion streamer themes, Matrix, Valorant, Thunder, Minecraft, Fire, Football and Cyberpunk](docs/themes.png)

<sub>9 of RetChat's 40 themes – streamer themes (★), effect themes with live backgrounds, game themes and colour themes. Every one works in the app, the overlay and OBS.</sub>

</div>

---

<a id="triggers"></a>
## 🎯 Let your chat play the game with you

![Chat types a word, the bar fills up, RetChat does the action](docs/triggers.png)

**Triggers are what make RetChat different.** Pick a word; when your chat types it enough times, RetChat does something **in your game or on your stream**:

| | Action | Example |
|---|---|---|
| ⌨️ | **Press a key or mouse button** | chat types `jump` → you jump, `shot` → you shoot |
| ⛔ | **Block keys** | `stop` → W A S D stop working for 5 seconds |
| 🖱️ | **Block the whole keyboard or the mouse** | `freeze` → no mouse for 3 seconds |
| 🖼️ | **Show a picture, GIF or video** | `clown` → a funny GIF with sound on your screen and on stream |
| ⏻ | **Shut down the PC** | `bye` at 500 points → Windows shuts down (with a cancel window) |

- Every trigger has its own **progress bar** above the chat, on the overlay and on OBS, so viewers see it filling up – and it glows when it fires.
- **Mods, VIPs and subs can count more** than regular viewers, each viewer can count once per round, and cooldowns stop spam.
- Keep **groups of triggers per game** (CS GO, Valorant…) and switch with one click. **▶ Test** tries an action before you go live.
- Safe: blocks end by themselves, and **Esc ×5** unblocks everything at once.

Set them up in the **Triggers** tab – see the [Triggers tutorial](#triggers-tab).

---

## Contents

- [🎯 Let your chat play the game with you](#triggers)
- [Features](#features)
- [🎮 Use it as an overlay](#overlay)
- [Privacy: RetChat does not send your data anywhere](#privacy)
- [Supported platforms](#supported-platforms)
- [Download and run](#download-and-run)
- [Tutorial](#tutorial)
  - [Top of the window](#top-of-the-window)
  - [Channels tab](#channels-tab)
  - [Triggers tab](#triggers-tab)
  - [Trigger editor](#trigger-editor)
  - [Alerts tab](#alerts-tab)
  - [Appearance tab](#appearance-tab)
  - [Games tab](#games-tab)
  - [Chat panel and overlay](#chat-panel-and-overlay)
  - [OBS tab](#obs)
- [Troubleshooting](#troubleshooting)
- [Run from source / build](#run-from-source--build)
- [License](#license)

---

## Features

- **Five platforms at once**: Twitch, Kick, YouTube, Aparat and OneFa in one chat, no browser needed.
- **Welcome tutorial**: on the first start a short guide walks you through language, look (with a live preview), your first trigger, how donations can start triggers (and the key they need) and your channels, then shows where everything is.
- **Badges, emotes and profile pictures** from every platform, including animated GIF emotes.
- **Triggers**: when chat types a word enough times (e.g. `shot`), RetChat presses a key or mouse button in your game. Points per role, thresholds, cooldowns and groups (e.g. *CS GO*, *Valorant*).
- **Donations start triggers too**: from **Donofa**, **Reymit** and **Sibmo** (with your own key), Aparat rubies, Kicks, bits and Super Chats – any donation, or only from an amount you choose. Donations from these sites also show as cards in the chat, the overlay and OBS.
- **Alerts – your own videos for donations**: give one special amount its own video (or GIF, or picture) with the donor's name, the amount and their text written on it. The **donate maker** lets you set where, when, how and in which colours, and with the mouse you put the video anywhere on your stream, in any size. Groups switch the donation videos of one platform or event on and off together.
- **Videos for followers, subs, gifted subs and raids**: when somebody follows, subscribes, gifts subs or raids you, your video plays with their name on it. They always wait behind the donations. One OBS link shows all of these videos.
- **No donation gets lost**: every donation is saved in a list with the name, amount and message. If one wasn't shown or nobody noticed it, **Replay** plays its video again.
- **Chat can also block keys, the keyboard or the mouse** for a few seconds, or **shut down the PC** (with a window to cancel it). A **countdown on your screen** shows how long it still lasts and who set it off, in your theme's look, with a little animation: a keyboard in chains, a mouse in a cage.
- **Chat can pop up media**: a trigger can show a picture, GIF or video (with sound) on top of your screen and on your stream.
- **Moderation is respected**: messages deleted by moderators, and messages of banned or timed-out users, disappear from the app, the overlay and OBS. Aparat's moderator-only chat is never shown.
- **Works in games**: keys are sent as hardware scan codes, which games actually read.
- **Good-looking chat**: rounded message bubbles with the name on top, ready-made colour themes **effect themes** (Matrix, Thunder, Fire…) and **game themes** (Football, Valorant, Counter-Strike, Fortnite, PUBG, Dota 2, GTA 6, Minecraft styles), glow on trigger messages, slide-in animations, fade-out, emoji rain (over the chat, over your whole screen, or as its own OBS source).
- **Overlay and OBS**: a transparent always-on-top chat window, and a web page you add to OBS as a Browser source (even from another PC).
- **Live viewer count**: viewers of every connected channel, in total and per site: above the chat, in **floating viewer counters** you can place anywhere on your screen, and as their own OBS source.
- **Reply cards**: when someone replies, the message they answer shows in a neat card above the reply (name and one line of text), in the app, the overlay and OBS.
- **Streamer themes**: **R3sTivE** (a sausage world – red, black and fire over a hot grill, and a hot dog that runs, jumps onto messages, laughs and dances), **hamid_scorpion** (green energy on black with a magic circle and a scorpion on patrol), **HysNixi** (soft little pink windows, pineapple skin and a dancing pineapple with cat-ear headphones), **Miss Dawn** (smooth violet and pink cards with twinkling stars and a butterfly), **LolitaDiary** (strawberry-pink messages, a fawn that hops from message to message and falling strawberries) and **otokex** (raspberry gingham and a cute, grumpy kitty that stomps on the messages).
- **Liquid Glass themes**: iOS-style glass messages that bend the game picture behind the chat – clear or frosted, in the overlay and on OBS.
- **New themes without updating**: themes and special looks for streamers come as small **packs** that RetChat downloads from GitHub (**Get new themes**). Anyone – or an AI model – can make one: a `pack.json` and some pictures, with moving characters, backgrounds and big effects. See [packs/README.md](packs/README.md).
- **Animations you design**: choose how messages appear, behave, make room, disappear and react (to donations, triggers …) – ready-made ones like Pop, Cut in, Strips, Glitch or Jelly, or your own written as simple maths in the **🎬 Motion** section, with a live preview. The same animation plays in the app, the overlay and OBS.
- **Chat games**: eight games viewers play by typing in chat – **poll**, **raffle**, **punishment wheel** (donations or chat spin it and what it lands on really happens), **boss fight**, **site against site**, **viewer race**, **guess the word** and **predictions** with points. Fair even with stream delay, one vote per person across all sites, and moderators can run them from chat (`!poll`, `!boss`, `!end` …), with a guide in the app that explains every command and can be copied for them. The game box takes your chat theme's look (or the classic one).
- **Trigger bars your way**: show each bar in the app, the overlay and/or OBS separately; set a whole group's bars at once (pencil on the group); use the theme's colour or your own; and make the stack as compact as you like with **Bar spacing**.
- **Themes that go all the way**: every theme now has its own message texture, animations, event cards (donations, subs, gifts …), trigger bar look and icon – plus new game themes **Disco Elysium style** and **Harbor of Inner Weather**, and the **Ninja Dojo** pack. The simple colour themes are still there too.
- **Special animated messages** for DrPlague, ttvgirl, R3sTivE, mamad1139, hamid_scorpion and, on Kick, lolitadiary, otokex and Miss_Dawn – look out for the crows, the TV girl, the cowboy sausage who tips his hat, the detective, hamid_scorpion's own character, LolitaDiary with fawn ears eating a strawberry, otokex who is *not* angry, and Miss Dawn with a butterfly on her finger.
- **Events in the chat**: channel point redeems, follows, subs, gifted subs, donations and tips, raids and announcements show as coloured cards – from Kick, Twitch, YouTube, Aparat (including **rubies**) and OneFa. Kick follows come from KickBot / BotRix's "Thanks for the follow" messages.
- **Pin a message**: right-click a message to keep it above the chat for a while – in the app, the overlay and OBS. Moderators can do it from the chat: they answer a message with `!pin 5m`. Three looks: in the theme's own box, a banner or a paper note.
- **Bots stay out of the way**: bot messages are hidden by default. Right-click any message ▸ **Mark as a bot** (or **… is not a bot**) – the exact name is saved with its site (e.g. `kick:@Restream`), so it is a bot only there – and manage the list in *Appearance ▸ Bots*.
- **Settings backup**: RetChat keeps a copy of your settings every day, offers to restore it if the settings are ever lost, and can export / import **every** setting as one file – with your videos, pictures and themes, if you want.
- **Proxy per channel** for networks where some sites are blocked.
- **English and Persian** interface, with right-to-left support everywhere.

<a id="overlay"></a>
## 🎮 Use it as an overlay

**RetChat is made to be used as a chat overlay**, both on your own screen while you play and on your stream.

![RetChat as an overlay on top of a game](docs/overlay.png)

<sub>Example: RetChat's overlay on top of a game (the game scene is made up for this picture).</sub>

**1. On your screen, on top of your game**
- Click **⧉ Overlay** (top right of the chat). A transparent chat window opens that always stays on top of other windows, including your game.
- Drag it where you want it and resize it from the bottom-right corner.
- Click **🔓** to **lock** it: the overlay becomes **click-through**, so your mouse clicks go to the game underneath. Click **🔒** in the main window to unlock it again.
- Run the game in **windowed** or **borderless (fullscreen windowed)** mode. Exclusive fullscreen hides every window on top of the game.

**2. On your stream (OBS)**
- In the **OBS** tab, tick **Serve chat as a web page** and copy a link.
- In OBS: **Sources → + → Browser**, paste the link. The background is transparent, so only the messages and bars appear on top of your stream. See [OBS](#obs) for details, including OBS on another PC.

**Tips for a good-looking overlay**
- **Theme → Glass** (see-through messages) and **Background opacity 0%**, so only the messages are visible.
- **Messages shown: 5** and/or **Fade out after: 10 s**, so the chat doesn't cover your game.
- **New message: Slide in from its side**, **Glow on trigger messages** and **Emoji rain** make chat reactions visible to viewers.
- Trigger **progress bars** appear at the top of the overlay and glow when a trigger fires.
- **Viewer counters**: *Appearance → Viewers → + New viewer counter* puts a floating viewer count on your screen; open as many as you like. **🔒** locks them together with the chat overlay (click-through, always on top).
- **Emoji rain over the whole screen**: tick **Appearance → Rain → Also rain over the whole screen**, so emoji fall over your game, not only over the chat.
- **Emoji rain and media on stream**: add the OBS **Rain + media** link as its own Browser source at full canvas size, so the rain and trigger pictures / videos cover the whole stream (see [OBS](#obs)).

<a id="privacy"></a>
## Privacy: RetChat does not send your data anywhere

- RetChat has **no account, no login, no analytics and no telemetry**. It never sends anything to the developers or to any third party.
- **Update check:** at start RetChat asks GitHub (api.github.com) whether a newer version of RetChat is out – it only reads the public release info and sends no personal data. Turn it off in *Appearance ▸ Backup ▸ Updates*.
- **New themes check:** at start RetChat also reads the public list of theme packs from GitHub (raw.githubusercontent.com) – no personal data is sent. Turn it off in *Appearance ▸ Backup ▸ Updates*.
- It only connects to **the chat servers of the channels you add** (and their picture servers for badges, emotes and profile pictures), to **read public chat**, the same way a browser does when you watch a stream. It does not post in chat.
- **Donation sites** (off until you switch one on): RetChat sends your key only to that site, to read your donations. Keys are encrypted for your Windows user in `%USERPROFILE%\.retchat2_donations.json`; they are never in the settings, an export or a backup. A donor's phone number, e-mail and IP address, which Donofa also sends, are thrown away. The list of all donations (names, amounts and messages) stays on your PC in `%USERPROFILE%\.retchat2_donation_list.db`; it is never in the daily backup, only in an export if you tick it there, and **🗑 Clear** empties it.
- Those connections go through the route you choose for each channel (direct, your proxy, or the Windows proxy).
- Your settings are saved only on your own PC, in `%USERPROFILE%\.retchat2_settings.json`, with a daily backup copy in `%LOCALAPPDATA%\RetChat\Backups` (the last 7 days; *Appearance ▸ Backup ▸ Change folder…* picks another place). Downloaded pictures are cached in `%USERPROFILE%\.ret_chat_cache`.
- Key presses, input blocking and shut down stay on your PC. The OBS page is only served on your own PC, or on your local network if you turn that on.

## Supported platforms

| Platform | What to paste | Badges | Profile pictures |
|---|---|---|---|
| **Twitch** | `twitch.tv/name` | ✓ official badge images | ✓ |
| **Kick** | `kick.com/name` | ✓ sub badges, mod / VIP / OG… | ✓ |
| **YouTube** | `youtube.com/@name` or a live `watch?v=` link | ✓ member / mod / owner | ✓ |
| **Aparat** | `aparat.com/name` | ✓ sub months, mod / VIP | ✓ |
| **OneFa** | `onefa.ir/name` | ✓ sub / mod / VIP / OG / friend | ✓ |

## Download and run

> Every release since 4.6 is **built by GitHub Actions** straight from this repository's code. Each one comes with a `.sha256` file and a signed build-provenance attestation (`gh attestation verify RetChat_5.12.exe --repo DrPlaguePutMask/RetChat`), and RetChat's own **Update now** checks the file's SHA-256 before starting it.

1. Click the **[Download RetChat](https://github.com/DrPlaguePutMask/RetChat/releases/latest/download/RetChat_5.12.exe)** button at the top of this page (or pick any version on the **[Releases](../../releases)** page).
2. Double-click it. Nothing needs to be installed (Windows 10 / 11).
3. Windows may show *"Windows protected your PC"* because the app isn't signed: click **More info → Run anyway**.

---

## Tutorial

![The RetChat window](docs/screenshot.png)

### Top of the window

| Item | What it does |
|---|---|
| **🌐 English / فارسی** | Two buttons side by side; the highlighted one is the current language. Click the other one and RetChat restarts in that language. |
| **❔** | Opens the welcome tutorial again (language, look, first trigger, donation triggers, channels, and a guide to the overlay and OBS links). |
| **Update bar** | When a newer RetChat is out, a bar at the top says so. **Update now** asks where to save it (it starts next to your RetChat.exe, or in Downloads – just press Save), downloads it and starts the new version. It always fetches the **newest** version at that moment – never one step at a time – and RetChat looks for updates again every 6 hours while it runs. ✕ hides the bar. |
| **🛡 Turn on admin mode** | Restarts RetChat with admin rights. Needed when a game runs as administrator (it ignores keys from normal apps), and to block the mouse inside games. When RetChat has them, the button turns into a green **Admin mode on**. |

### Channels tab

| Item | What it does |
|---|---|
| **Paste a channel link** | Paste a Twitch, Kick, YouTube, Aparat or OneFa link and press **Add** (or Enter). |
| **Route box (next to Add)** | How the new channel connects: **Direct**, **Proxy** or **System proxy**. |
| **Proxy server** | Your proxy for channels set to *Proxy*: type (SOCKS5 / HTTP), host and port. v2ray / xray usually use SOCKS5 `127.0.0.1:10808`. |
| **Test** | Checks that the proxy can reach the internet. |
| **System: …** | Shows the proxy Windows is set to (used by *System proxy*). |
| **Channel row** | Platform logo, name, status (connected / error) and message count. |
| **Route (on each channel)** | Change how this channel connects. It reconnects right away. |
| **Connect / Disconnect** | Start or stop reading this channel's chat. |
| **✕** | Remove the channel. |
| **Connect all / Disconnect all** | Start or stop every channel. |

> If a channel shows an error such as *"DNS lookup failed"* or *"Can't connect"*, set its **Route** to **Proxy** or **System proxy**.

### Triggers tab

A **trigger** does something when chat types a word enough times: press a key, block keys / the keyboard / the mouse for a few seconds, show a picture / GIF / video, or shut down the PC. Every matching message adds points depending on the sender's role (moderator, subscriber, VIP, regular). When the points reach the threshold, the action happens and the counter starts again. A trigger can also start on a **donation** instead of a word.

| Item | What it does |
|---|---|
| **Triggers ON / PAUSED** | Master switch. While paused, no actions happen, no points are counted and no bars are shown. Pausing (or switching off / deleting a trigger or group) also drops actions that were still waiting – queued key presses, media waiting for its turn, a shut down counting down. |
| **Send keys as** | **Scan codes** (recommended for games) or **Virtual keys** (for normal desktop apps). |
| **Bot messages count toward triggers** | Off by default, so a word relayed by a bot (e.g. RestreamBot) isn't counted twice. |
| **Only one group active at a time** | Turning one group on turns the others off (handy for switching games). |
| **Group header** | **☑ Active** turns all of the group's triggers on or off · **▾** fold / unfold · **Add** a trigger to this group · **Edit** (pencil: rename, and set the progress bar for all the group's triggers at once – where it shows, size, key, colour; settings the triggers don't share show as *mixed* and stay as they are unless you change them; new triggers in the group start with these settings) · **Delete**. |
| **Trigger row** | **▲ ▼** move the trigger – and its bar – up or down in its group (with several groups, the group header has them too) · **☑** enable / disable · word **→** action (e.g. `MouseLeft`, `⛔ W 5s`, `⏻ 30s`) · **Test** (runs the action in 3 seconds, so you can switch to your game) · **Edit** (pencil – or double-click the trigger) · **Delete** (trash can) · bar shows the points. |
| **+ Add trigger** | Opens the trigger editor, where you choose with two buttons what starts it: a word in chat or a donation. |
| **+ New group** | Creates a group, e.g. *CS GO* or *Valorant*. |
| **Reset points** | Sets every trigger's points back to 0. |
| **🎨 Bars and countdown: how they look** | Goes to *Appearance ▸ Triggers*, where the size and colours of all bars and the on-screen countdown are set. |
| **Activity** | A log of fired triggers, key presses and errors. |

### Trigger editor

| Field | What it does |
|---|---|
| **Sample** | On top: the trigger's bar and a message that starts it, as they will look in your chat – it changes while you edit. |
| **Group** | Which group the trigger belongs to. Type a new name to create a group. |
| **What starts it** | Two buttons: **💬 A word in chat** or **💰 A donation**. |
| **A word in chat** | The word, plus how it must match: whole message, contains the word, contains the text anywhere, or starts with the word. Persian and Arabic letter variants (ی/ي, ک/ك) are treated as the same. |
| **A donation** | **Which** ones count: donations in Toman (Donofa, Reymit and Sibmo), Aparat rubies, Kicks, Twitch bits, YouTube Super Chats, or any of these – and the **Donation amount**: this amount *or more* starts it – or tick **Exactly this amount** so only that exact amount does (not for Super Chats, which come in many currencies). Tick **Only when the donor's message says** to ask for a word too, e.g. `jump` – so different words in a donation can do different things. When several donation triggers fit, only the best one starts: one whose word is in the message, then the one with the biggest amount (with triggers for 1, 2 and 5, a donation of 3 starts the one for 2). Triggers for the same amount start together; **Also start on bigger donations** is for something like a GIF on every donation. **Title on the bar**: your own title instead of the automatic one. Under it you see whether a donation site is connected; sites that have a key are connected by themselves, and **Go to Donation sites** takes you to the keys and back to your trigger. Each donation counts as 1; **Fire after this many donations** is 1 for a new trigger. A bot's "thanks for the donation" message never counts, so nothing fires twice. |
| **…then** | What happens when the trigger fires (see *Actions* below). |
| **Key** | For *Press a key*: the key, key combination or mouse button. Click **⏺ Record** and press it, or type it (e.g. `Ctrl+F1`, `Space`, `MouseLeft`). Keys that can't be recorded, such as `Esc`, `Alt+F4` or `Win`, are under **Special keys ▾**. For *Block keys*: one or more keys separated by commas (e.g. `W, A, S, D` or `MouseLeft`). |
| **Hold for / Repeat** | For *Press a key*: how long the key is held (games often need 50–150 ms) and how many times it's pressed. |
| **For / Show for / Shut down after** | For blocking: how many seconds the block lasts. For media: how long it shows (**until it ends** = play a GIF / video once; a picture stays 5 s). For *Shut down*: the delay before Windows shuts down (at least 10 s). |
| **Media settings** | For *Show a picture / GIF / video*: the file (**Browse…**), **Size** (% of the screen), **Position** (center, top, bottom, corners or whole screen), **Sound** (video volume), and where it shows: **On my screen** and/or **On stream** (the OBS *Rain + media* page). |
| **▶ Test in 3 s** | Runs the action after 3 seconds so you can test it in your game (not available for *Shut down*). |
| **Who counts, and how much** | *(Words)* Which roles may trigger it, and how many points each role's message gives. |
| **Fire when points reach** | The threshold. |
| **Cooldown after firing** | Seconds during which nothing counts after the key was pressed. |
| **Each viewer counts only once per round** | Stops one person from filling the bar by spamming. |
| **Progress bar ▸ Show** | **Show a progress bar**, and where: **App window**, **Overlay** and/or **OBS** – each on its own. **Bar size** (Small / Normal / Large / Huge) makes this trigger's bar bigger or smaller than the others. **Show the key on the bar** (off by default) shows `shot → MouseLeft` instead of just `shot`. **Show the count on the bar** (on by default) shows `3 / 10`; a trigger that starts at the first time (1) never shows a count. |
| **Progress bar ▸ Colour** | **Use the theme's colour** (on by default): the bar takes its colour from the chat theme and changes with it. Off: the bar uses **Own colour** (also used for the glow) – in the theme's bar look when *Bars follow the chat theme* is on. |

> If you already have a trigger for exactly the same word or donation, a small note above **Save** says so. You can keep both – for example one that presses a key and one that blocks the mouse – and both start.

**Actions (…then)**

| Action | What it does |
|---|---|
| **Press a key** | Presses the key or mouse button in your game. |
| **Block keys** | The listed keys / mouse buttons stop working for the set time, e.g. block `W, A, S, D` so you can't walk for 5 seconds. |
| **Block the whole keyboard** | Every key stops working for the set time. Keys that RetChat itself presses for other triggers still work. |
| **Block the mouse** | Mouse movement, buttons and wheel stop working for the set time. The keyboard keeps working. **In games this needs admin mode**: most games read the mouse directly, past what a normal app can block, so in admin mode RetChat switches the mouse off for that time (like *Device Manager ▸ Disable*) and on again afterwards – also on **Esc 5 times**, when RetChat closes, and at the next start if the PC went down. |
| **Show a picture / GIF / video on screen** | Shows the file on top of everything (clicks go through it) and/or on your stream, with a fade in and out. Pictures: png, jpg, webp, bmp. GIFs. Videos with sound: mp4, webm, mov, mkv, avi. A short video repeats until the time is up. If several fire at once, they play one after another. |
| **Shut down the PC** | Windows shuts the PC down after the delay. RetChat shows a window with **Cancel shut down**. Unsaved work is lost, so use a high threshold. |

While something is blocked, or the PC is about to shut down, a **countdown** on your screen shows the seconds that are left. Change how it looks or switch it off in *Appearance ▸ Triggers*.

> **Blocks always end by themselves** (at most 10 minutes). **Emergency: press Esc 5 times quickly** to unblock everything. Ctrl+Alt+Del always works too. If the game runs as administrator, click **Turn on admin mode** so Windows lets RetChat block its input.

### Alerts tab

An **alert** is a video (or GIF, or picture) of yours that plays when somebody donates, follows you, subscribes, gifts subs or raids you. The **Alerts** tab has four parts: **🔔 My alerts**, **📜 History**, **🔑 Donation sites** and **🧪 Test and order**. (Should a donation press a key or block your mouse? That is a [trigger](#triggers-tab), in the Triggers tab.)

#### 🔔 My alerts

Everything is in one list: the donations, new followers, then subs, gifted subs and raids. **+ Add** asks when your video should play; choose one and its editor opens. The **OBS link** for all of these videos is at the end of the page: copy it once, and everything you add later plays there too.

#### 💰 A video for a donation

One amount gets its own special video. When somebody donates that amount or more, it plays – on your screen, on stream, or both. **+ Add ▸ donates** opens the editor, with a picture of how it will look at the top:

| Setting | What it does |
|---|---|
| **For which donation** | Toman, Aparat rubies, Kicks, Twitch bits, Super Chats or any – and the amount: **this amount or more** (a new one starts with this), or **exactly this amount**. If several videos fit, one plays: an exact amount goes before "or more", then the bigger amount – with videos for 50,000 and 200,000 *or more*, a donation of 120,000 plays the first and 300,000 the second. |
| **What plays** | One of two kinds: **🎬 Simple video** – your own video, GIF or picture; the words stand at its lower edge. **✨ Special donate** – one file (`.retgift`) that was made for this, with its own places, moments and colours for the name, the amount and the text. Then its position, size, time and sound, and where it shows. |
| **What is written on it** | **The donor's name**, **the amount** and **the donor's text**, each on its own. The text is off until you turn it on, because everybody on your stream can read it. |

- **Any place, any size – with the mouse.** In the picture at the top of the editor, **drag the video** to where you want it and **drag a corner** to make it bigger or smaller: whole screen, small in the top left, or anything else. **Double-click** it for the whole screen, and again to go back. The mouse wheel changes the size, the arrow keys move it in small steps, and it sticks to the edges and the middle (hold **Alt** to stop that). Press **Play it now** and move it while it plays: your screen and your stream follow at once. The words on it grow and shrink with it.
- **🎨 Design the words…** opens the **donate maker** for any video, GIF or picture: drag the name, the amount, the donor's text and words of your own to where you want them. For each of them you set the colours (letters, edge, glow), the lettering (**Bold**, **Calligraphy** or **Sausages**: every letter made of grilled sausages), the size, how it comes in (fades in, grows, flies in big), when it starts and ends, and whether it moves with the beat. The bars below the picture show when they are there; drag a bar or its ends. **Ready-made colours** change everything with one click.
- **💾 Save as a file…** in the maker puts the video and your design into one file: a special donate you can use on another PC or give to another streamer. ([How such a file is built](docs/donation-video-names.md), for those who want to write one by hand.)
- A **see-through** video (WebM with transparency) works on stream and on your screen: your stream or your game shows behind it. On your screen it needs the game in **borderless** or **windowed** mode, and a little more of your PC's power than a normal video.
- **Groups** work like the triggers' groups. Every kind of donation has its own: *Toman donations*, *Aparat rubies*, *Kicks on Kick*, *Bits on Twitch* … Untick a group and none of its videos plays; tick it and they are back as they were. **+ New group** makes your own, for example for one stream or event; you choose a video's group when you edit it.
- **☑ Select** changes several at once: tick them, click **Select all**, or **Only…** for the ones of one platform. Then **Turn on**, **Turn off**, **Move…** to a group or **Delete**. A video plays only when it is on *and* its group is active; what doesn't play is grey.
- The list shows a **small picture** of each one with the video's length. With **Order** you choose how it is sorted: newest or oldest first, highest or lowest amount first, or by file name. The order changes only how the list looks, not which video plays.
- **Test** plays it with a made-up donor. You can switch each one on or off, edit it and delete it (the file you chose stays on your PC).
- Your triggers still start as always; nothing is ever written on a trigger's video. If you pause the triggers, the alerts pause too; a note at the top of the page says so.

#### ⭐ A video for new followers

Somebody follows you, and your video plays with their name on it. Click **+ Add ▸ follows you**, choose a file (a `.retgift`, a video, a GIF or a picture) and press **Play it now** to see it with a made-up name.

| Site | Does RetChat hear about new followers? |
|---|---|
| **Aparat** | Yes, by itself. |
| **Kick**, **Twitch** | When a bot in your chat writes *"Thanks for the follow @name"* (KickBot, BotRix, StreamElements …). The bot has to write the follower's name with an @. |
| **YouTube**, **OneFa** | No, they don't tell. |

- **Donations always go first.** A follower's video waits until no donation is waiting. It never cuts one off.
- Everybody gets it **once in 30 days**, also when they unfollow and follow again.
- Many followers at once (or fake ones) can't fill your stream: at most 5 wait, and at most 10 videos play in 5 minutes. The others still show in the chat.

#### 🎉 Videos for subs, gifted subs and raids

They work the same way: **+ Add ▸ subscribes**, **gifts subs** or **raids you**.

| When | What can be written on it | Which sites |
|---|---|---|
| **New sub** | Their name, how many months, their message (off until you turn it on) | Every site that has subs or members |
| **Gifted subs** | Their name, how many subs | Every site that has gifted subs |
| **Raid** | Their name, how many viewers | Twitch and Kick |

- No bot is needed. A site that doesn't tell the number of months, subs or viewers leaves that line empty.
- Somebody who gifts many subs gets **one** video, not one for every sub – and the people who got a sub from them don't start the *New sub* video.
- **The order:** donations first, then subs and gifted subs, then raids, then followers. No video cuts another one off.

#### 📜 History

- A list of every donation: who, how much, their message, when it came and what happened with it. It stays after RetChat closes. If one wasn't shown or nobody noticed it, click **▶ Replay**: its video plays again with that donor's name and amount. A replay waits its turn like every donation; until then you can **Cancel** it.
  - Search a name or message, or choose **Not played** to see only the ones that still need you.
  - **⋯** plays another video for it, shows its card in the chat again, copies the message or removes it from the list. If no video goes with the amount, **Replay** asks which one to play.
  - **🗑 Clear** empties the list: everything, or only the ones that were played.
  - A replay starts only the video, not the donation's triggers (blocked keys and so on).
  - Donations that came while RetChat was closed are added when the site connects again, as long as the site still lists them. They don't start anything by themselves.

#### 🔑 Donation sites

The sites your viewers donate on. Their donations show as event cards, play your videos and can start triggers.

| Site | What you need | How fast |
|---|---|---|
| **Donofa** | Your API key | Checked every 5 seconds, and instant when Donofa's live connection reports it. If one of Donofa's two addresses fails, RetChat uses the other by itself. |
| **Reymit** | Your API Token (Reymit panel ▸ Settings ▸ Miscellaneous). | Checked every 10 seconds |
| **Sibmo** | Your API key (needs an active Sibmo plan) – **or** no key: Sibmo's alert tool open in OBS on the same PC | Checked every 5 seconds, or instant with the alert tool |

- Put your key in and press **Connect**; **Disconnect** switches the site off again (the key stays). The mark next to its name says **Connected** or **Not connected**; the line under it says why.
- Donations in dollars or crypto count with the Toman value the site gives them; the card shows both.
- Donations made before RetChat started never fire, and a donation never counts twice.

#### 🧪 Test and order

- **Several donations at once** run one after another, in the order they came: two donations that block the mouse for 10 seconds block it for 20. Only a donation whose trigger is still in its cooldown waits longer, and none is lost. While some wait, a line above the chat says how many, with **Clear the line**. If you want time to play in between, set **A break after** (e.g. 60 s of blocking in a row) and how long **The break lasts**; the default is *No break*. During a break, a picture or video may come before the blocking donations that wait. Donations that still wait when RetChat closes don't start later, but the History shows them as *Not played*.
- **Send a fake donation** shows a card and runs your triggers 3 seconds later, without contacting the site. It is in the History too, until RetChat closes. To try a donation's video, enter its amount. Its **Message** is for trying a trigger's word, and is the donor's text on a video.

### Appearance tab

The Appearance tab has ten sections – pick one with the buttons at the top:
**🎨 Style** (font, layout, theme, downloaded themes, big effects, colours, opacity) ·
**💬 Messages** (animation, fade, text direction, what to show, shape, events, special effects) ·
**📌 Pin** (the pinned message) · **💰 Donation card** (what a donation shows: name, amount, message) ·
**🎬 Motion** (make your own animation) · **🤖 Bots** · **🌧 Rain** · **👁 Viewers** ·
**⚡ Triggers** (progress bars, on-screen countdown) · **💾 Backup** (backup and updates). Each page is split into framed sections.

| Option | What it does |
|---|---|
| **Font / Size** | Chat font and text size. |
| **Layout** | **Bubbles** (rounded, name on top) or **Compact** (one line per message). |
| **Theme** | One-click presets. **Colour themes**: Midnight, Neon, Ocean, Forest, Sunset, Rose, Gold, Light, Glass (see-through), Pink, Bubblegum, Lavender, Crimson, Teal, Aqua, Lime, Mono and Coral. **Effect themes** also add a live effect: **Matrix** (green code font, glow, falling code behind the chat), **Thunder** (electric blue glow with lightning flashes and bolts), **Fire** and **Lava** (flickering fire glow with rising embers), **Aurora** (glow shifting green → cyan → purple), **Cyberpunk**, **Synthwave** and **Toxic** (neon glow), and **Liquid Glass** (clear or **frosted**: iOS-style glass that bends what is behind the chat; on OBS it can show the game's picture through *OBS ▸ Liquid Glass on stream*). Picking a theme never changes your *Background opacity*: raise it to see the live backgrounds of effect and game themes (falling code, lightning, embers, game scenes), or keep it at 0 % for only the messages. You can still fine-tune each colour afterwards. Under the simple colour themes, **Styled colour themes** are the same colours with their own texture, animation, shape and event card. |
| **Big effects on messages** | Effect and game themes: now and then a message gets a big theme effect and flares up – each theme has **three different effects, picked at random** (e.g. Thunder: lightning strike, storm or arc lightning; Football: goal, red card or volley; Minecraft: TNT, block break or XP orbs). They are rare surprises: **For:** some VIP / mod / sub messages, about 1 in 60 random messages, or both, and at most one every 45 seconds. Also on the OBS chat page. Untick to turn them off. |
| **Game themes** | Their own row under *Theme*: **Football** (grass name tab with mowing stripes and chalk lines, a pitch behind the chat, big effect: a ball curls into the net with confetti and **GOAL!**; tick **Footballs rain now and then** for footballs falling every few minutes), **Valorant style** (cut corners, sharp shards, slash effect), **Counter-Strike style** (brushed steel, hazard stripes, flashbang or smoke effect), **Fortnite style** (glossy blue, building grid, closing storm), **PUBG style** (camo, crate-wood tab, a plane drops a supply crate), **Dota 2 style** (cracked stone, crimson and gold, rune circle) and **GTA 6 style** (neon sunset, palms, police lights and wanted stars) and **Minecraft style** (dirt and grass name tab, stone message box, a blocky landscape). Every theme button shows a picture of its game. All drawn by RetChat itself – no game logos or artwork. They work in the app, the chat overlay and on OBS. |
| **Streamer themes** | Their own row under *Theme*, with the streamer's picture on the button: **R3sTivE** (sausage world: black, red and orange-yellow fire over a hot grill, with ketchup, mustard and little flames on the messages; an animated hot dog runs in, jumps onto messages, sits, laughs and dances; big effects: ketchup + mustard squirt "SOSIS!", on the grill or a fire dance; theme rain: hot dogs) and **hamid_scorpion** (green energy on black: neon green outline, lightning texture, a rotating magic circle and a scorpion on patrol; big effects: magic circle, green lightning strike or a giant scorpion sting), **HysNixi** (soft pink windows with a title bar, pineapple-scale texture, a beating pineapple heart and a pineapple that hops onto special messages and dances; big effects: a pineapple jar that fills up, *love found!*, a pineapple grenade or a dance party) and **Miss Dawn** (one smooth violet and pink card per message with tiny twinkling stars and a butterfly that lands on special messages; big effects: first light, red silk or the butterfly) and **LolitaDiary** (strawberry-pink messages with an orange name tab and soft fawn spots – no two messages alike: their corners, the fawn ears, daisies and strawberries change from message to message; a fawn walks in, jumps onto the newest message, lies down and hops one message up or down at random; strawberries, hearts and daisies float over a pink fawn-spotted background; big effects: the fawn leaps by, a strawberry shower or a hello from the fawn; theme rain: strawberries) and **otokex** (raspberry-pink messages with gingham, cat ears and bows; a small kitty marches in, jumps from message to message, stomps and swipes at them until they shake, sulks and puffs up her cheeks; a black cat peeks out behind donations; big effects: happy kitty, kitty tantrum, claws out or *not angry at all*). In the app, the chat overlay and OBS. |
| **Downloaded themes and looks** | Themes from packs get their own **Downloaded themes** row. **🔄 Get new themes** looks on GitHub for new or updated packs and installs them (a bar also appears at start when new ones are out – switch it off in *Backup ▸ Updates*). **📥 Install from file…** installs a pack folder or .zip after checking it, **📁 Open packs folder** shows them, and the list below has a **✕** to remove a downloaded pack. Packs are pictures and settings only – nothing in them can run. Examples: *Sausage Party*, *Ocean Jelly* and a demo robot look for the name `retchat_demo`. Make your own with [packs/README.md](packs/README.md). A pack can also sit in **Game themes** (e.g. *Disco Elysium style*, *Harbor of Inner Weather*). New or updated themes get a **red dot** and a “· N new” note in their row until you try them. |
| **Colours** | Message text, name, message background, name background, message border and background. |
| **Message / background opacity** | How see-through the message boxes and the background behind them are. **Background opacity 0%** = fully transparent: only the messages show over your game or stream – what most streamers use. |
| **Name size** | Name size compared with the message text. |
| **Corner roundness / Border thickness** | Shape of the message boxes. |
| **Animation** *(Messages)* | How messages appear and leave: **The theme's own** (every theme has one), a ready-made one (Slide in, Pop, Cut in, Strips, Drop and bounce, Glitch, Typewriter, Jelly, Float, Fade, none) or **🎬 My animation**. |
| **🎬 Motion** | Make your own animation with simple choices for *Appear*, *While shown*, *Make room*, *Disappear*, *On a donation* and *On a trigger*, and try it in the preview (**New message**, **Remove one**, **Donation**, **Trigger**). **⚙ Advanced** shows the maths formulas behind it (see [packs/README.md](packs/README.md)). **📦 Save as a pack…** shares it. |
| **Shape** *(Messages)* | **The theme's shape**, or **My shape**: corners (round, cut, notch, square, scoop – size = corner roundness), slant, padding, name tab height, picture shape (circle, hexagon, diamond …) and size, space between messages. |
| **Animation opacity** | Effect, game and pack themes: how strong their animations are (falling code, lightning, embers, characters …). Separate from the background, so they also show at background 0. |
| **Fade out after** | Each message disappears after this many seconds (*never* = keep). Tick **Only fade in the overlay and OBS** to keep every message in the app window. |
| **Direction** | Two separate settings. **Message side** – the layout: where the profile picture, name and message box sit: **Left**, **Right**, or **Automatic** (each message on the side of its own language). **Text direction** – only which way the words run: **Automatic** (by each message's language), **Right-to-left** (Persian, Arabic) or **Left-to-right** (English). Each one's Automatic works on its own, e.g. messages always on the left with Persian text running right-to-left inside. New users who start in Persian get Right + right-to-left; in English Left + left-to-right. |
| **Messages shown** | Only the newest N messages are shown (e.g. 5). |
| **Show …** | Viewer name colours, platform icons, badges, time, older messages, profile pictures. |
| **Events** *(Messages)* | Show events as coloured cards in the chat, the overlay and OBS, and tick which ones: ✨ redeems, ⭐ follows, 🎉 subscriptions, 🎁 gifted subs, 💰 donations, tips and gifts (Kicks, bits, Super Chats, Aparat rubies 💎 and donations), 🚀 raids and 📢 announcements. **Show bot announcements as events** turns KickBot / BotRix messages like "Thanks for the follow @name" into follow cards, even while bot messages are hidden. Donations can start triggers (see [Trigger editor](#trigger-editor)); the other events don't, but they can play a video of yours (see [Alerts tab](#alerts-tab)). |
| **📌 Pin** | One message stands above the chat until its time is over. **You**: right-click a message in the main window ▸ **Pin this message**, or **Pin for…** 1, 5 or 15 minutes, 1 hour, or until you unpin it. To take it away, move the mouse over its label and click **✕ Unpin**, or right-click it. **Moderators** answer (reply to) a message with `!pin 5m` (also `1h`, `90s`; only `!pin` = the usual time); `!unpin` takes it away. YouTube has no answers in its live chat: there they write `!pin @name 5m` for that person's last message. The command itself isn't shown in the chat. **Look**: in the theme's own box, a banner or a paper note; the theme's colour or your own; text size and glow. **What it shows**: who pinned it, the time that is left, the profile picture. **Place**: above or below the chat, how it comes in, and whether the overlay and OBS show it. There is one pin at a time – a new one takes its place – and a message that is deleted is unpinned too. It is pinned only in RetChat, not on the site itself. |
| **Donation card** | What the card of a donation shows in the chat, the overlay and OBS, for every kind of donation: **the donor's name**, **the amount** and **the donor's message**, each on its own, with a sample. **The message is hidden until you turn it on**, so nobody can put words on your stream by donating. A change also counts for the cards that are already there. Triggers don't change: one that waits for a word in the message still starts when the message is hidden. |
| **Glow on messages that count toward a trigger** | Those messages glow in the trigger's colour. |
| **Viewer count** | **Where to show it:** above the chat in the app and/or in the chat overlay (each on its own), and/or in floating counters; show the **total**, and **show each site's number** (tick which sites). The total always counts every site; unticking a site only hides its number. Colours follow the theme. **+ New viewer counter** opens a floating counter (drag to move, right-click for layout / size / lock). Counters show the same total and sites as set here; change total or sites from a counter's right-click menu to give it its own, and **Same as the app** switches it back. **Unlock counters** and **Close counters** act on all of them. **Counter colours**: **Follow the chat theme** (a theme may bring its own), or switch it off and pick the outline, inside, text and total colours. |
| **Special effects** | Per site, give **Subscribers**, **VIPs** and **OG** users an effect on their messages: Glow, Pulse, Rainbow glow, Rainbow border or Shine (or none). |
| **Emoji rain** | A message's emoji or GIF emote rains over the chat (optionally only for trigger messages), with amount and a wait between rains. **Same emoji in** (messages) and **Within** (seconds) make it rain only when chat really joins in, e.g. when 10 messages with 🔥 come within 60 seconds: a message counts once for each different emoji in it, and after a rain the count starts again. *1 – every emoji* (the default) rains for any emoji. **Also rain over the whole screen** lets it fall over your whole monitor, on top of every window: pick the monitor, **Test** drops a test rain, clicks go through it, and it shows over borderless / windowed games. **Rain on the OBS chat page too** turns rain on the OBS chat page on or off (the OBS *Rain + media* page always rains). |
| **Bots** | Bot messages are hidden by default (**Show bot messages** turns them back on); they never count toward triggers. The list shows every bot name with a **✕** to remove it; type a name and press **+ Add** (several names at once work too), or **Reset to the default list**. Names of 7+ letters ending in "bot" count as bots too. **Not bots** lists names that are always shown. Quickest: right-click a message in the chat ▸ **Mark … as a bot** / **… is not a bot** – it saves the exact name with its site (e.g. `kick:@Restream`), so it counts only on that site; a name without a site counts everywhere. |
| **Backup** | **📤 Export settings…** saves your settings – all of them or only the parts you tick (appearance; alerts, triggers and groups; channels; bot names; games and the viewers' points; OBS, language and window size) – to one file. It can also hold your **videos, pictures and downloaded themes**, so everything works on another PC at once, and the list of all donations (not ticked at first). The keys of your donation sites are never in it: enter them again on the other PC. **📥 Import settings…** loads an export or a backup (pick which parts; RetChat restarts). **📁 Open backup folder** / **Change folder…** for the daily copies. If the settings file is ever missing, RetChat offers to restore the newest backup when it starts; the welcome tutorial can also import a settings file. |
| **Progress bars** *(Triggers)* | For all bars. **Bars follow the chat theme** (on by default): the bars take the chat theme's look – every theme has its own bar texture and animation when a bar fills. Off: plain bars. **Bar height**, **Bar text size** and **Bar spacing** (the space between bars; 0 = touching, for a compact stack). One trigger's own colour, size and where its bar shows are in its [editor](#trigger-editor). |
| **Countdown** *(Triggers)* | While a trigger blocks keys, the keyboard or the mouse, or is about to shut down the PC, the seconds that are left show on your screen in the theme's colours, texture and font. **Look**: a ring or a bar. **Position**, **Monitor**, **Size**, **Say what is blocked** (e.g. *Keyboard blocked*), **Say who set it off** (the last viewer or donor, e.g. *by Ali*; a donor's name stays hidden when *Donation card* hides it) and **Animation beside it** (a keyboard in chains, a mouse in a cage, the blocked keys behind a padlock). In a theme with its own character – the hot dog, the fawn, the pineapple … – the character runs in, pulls at the chain and jumps on the lock until it is free. Several show side by side, the last three seconds pulse, and clicks go through it. It shows over borderless / windowed games, not exclusive fullscreen. **▶ Show an example** tries it without blocking anything. |

### Games tab

Pick a game, set the few things it needs and press **Start**. Rarely used settings are under **More**; what all games share is behind the ⚙ button. While a game runs, the tab shows only that game and its buttons.

Viewers play by typing in chat. A round stays open for a while and everyone who answers in time counts, so stream delay doesn't matter; RetChat even waits a few extra seconds per site for late chat.

| Item | What it does |
|---|---|
| **📊 Poll** | A question with 2–6 options (each can press a key if it wins) and a time. Viewers type the number or the option name; the last vote counts. |
| **🎁 Raffle** | A join word (default `!join`) and a time; subscribers / VIPs can get 2 tickets. A name wheel picks the winner, who then has a while to answer in chat. **Draw again** picks someone else. |
| **🎡 Punishment wheel** | Fill it with up to 12 things: just a text, block the mouse / keyboard / a key, press a key, or one of your own triggers. A **donation** from the amount you set spins it, or enough viewers typing `!spin`, or you. What it lands on really happens, one after the other, with the same limits as triggers (**Esc 5 times** stops every block). Viewers can also vote on what goes on the wheel. *Shut down the PC* is never on it unless you add such a trigger yourself and confirm it. The wheel stays until you stop it, and waits while you play another game. |
| **👹 Boss fight** | Viewers type `!hit`, donations hit harder. Beaten in time = you get the punishment you chose; not beaten = you are safe. Its strength adapts to how many people are chatting. It can be your chat theme's character. |
| **🚩 Site against site** | Tug of war: Twitch against Kick and so on, or two words of your choice. For sites the **share** of viewers counts, so a small site can win. |
| **🏁 Viewer race** | Viewers type `!join` and get a runner with their name. Who wins is pure luck. Works with 5 or 500 runners. |
| **🔤 Guess the word** | A hidden word, Persian or English, random or your own. Every 20 seconds the letter with the most votes is played; whoever knows the word can type it. |
| **🔮 Prediction** | Ask "Will I win this round?" before the round. Viewers answer with points (`Yes 50`); afterwards you choose what happened and the winners share the points. Everybody starts with 100 and earns more by playing games. Points are only for fun: they can't be bought, sold or turned into money, and donations don't give any. |
| **Settings** | Moderators can run games from chat · same name on different sites = one person · chat delay per site · how long the result stays · show in the app / overlay / OBS · **Follow the chat theme** (on by default): the game box takes the theme's look – card shape, colours, texture and font – in the app, overlay and OBS; off = the classic dark box. |
| **🛡 Moderator commands** | Typed in chat by moderators (or you), on any site: `!poll 60 Question? \| A \| B` · `!raffle !join 2m` · `!wheel` · `!spin` · `!boss 2m` · `!war Cats \| Dogs` · `!race 60` · `!word` · `!predict 60 Will I win? \| Yes \| No` · `!result 1` · `!top` (best players) · `!end` (end now / draw) · `!reroll` (another winner) · `!cancel` (stop) – also in Persian (`!نظرسنجی`, `!قرعه‌کشی`, `!پایان`, `!دوباره`, `!لغو`). **What moderators can type** (a button in the Games tab, in every game and in Appearance ▸ Pin) opens the full guide: every command piece by piece – what the time means, what may be left out, examples. Every command stands there in English and in Persian (both always work); the explanations are in the language you choose. All of it can be selected, and one button copies the whole guide to send to your moderators. Time in games: a plain number is **seconds** (`60`), `2m` or `2 minutes` = minutes; only in `!pin 10` a plain number means **minutes**. |
| **OBS** | The game box is on the *Chat + bars* page, or add the **Game** link (OBS tab) as its own source. |

### Chat panel and overlay

| Button | What it does |
|---|---|
| **⧉ Overlay** | Opens a transparent, always-on-top chat window. Drag it to move; resize from the corner. |
| **🔓 / 🔒** | Locks the overlay **and the viewer counters** so clicks go through them to the game underneath; they stay on top of other apps. A locked chat overlay hides its scroll bar and always stays at the newest message. Click again to unlock. |
| **💾** | Saves the chat as a JSON file. |
| **Links / right-click** | In the app window, links in messages are clickable (they open in your browser). Right-click a message to **copy the message, its text or its link**, or to **mark its sender as a bot** (or not a bot). (Not in the overlay or OBS.) |
| **🧹** | Clears the chat. |
| **Progress bars** | Bars of active triggers. They animate, and glow in their colour when a trigger fires. |
| **Viewer count** | The coloured chip is the total of your connected channels; the others show each site with its logo. Updates about every 30 seconds (OneFa live). |
| **Deleted messages** | When a moderator deletes a message, bans or times out a user, or clears the chat, those messages are removed from the app, the overlay and OBS (all five platforms). |

### OBS

1. **OBS** tab: tick **Serve chat as a web page** (it is on from the start).
2. Click **Copy** next to a link: **Chat + bars**, **Chat only**, **Bars only**, **Rain + media**, **Alerts**, **Viewers** or **Game** (the game box). **Chat only** and **Bars only** show only that – no emoji rain, game box or theme scenery.
3. In OBS: **Sources → + → Browser**, paste the link, size e.g. 400 × 600.

**Rain + media** shows only the emoji rain and the pictures / GIFs / videos of *Show media* triggers. Add it as its own Browser source at your **full canvas size** (e.g. 1920 × 1080), so they cover the whole stream. To make it rain only there, untick **Rain on the OBS chat page too** under *Emoji rain*. Video sound plays through the browser source (check it isn't muted in OBS's audio mixer). If you open the link in an ordinary browser to try it, click the page once: browsers keep it silent until then, OBS doesn't.

**Alerts** (it was called *Gift donations* before 5.12; the link is the same) shows only the videos of your [Alerts tab](#alerts-tab) – donations, followers, subs, gifted subs and raids, with the names on them – no chat, rain or trigger pictures. As a source of its own you can put it above or below other things, hide it, or change its sound without touching the rest. Add it at your **full canvas size** too. While it is open in OBS, these videos play only there, so nothing plays twice; if you don't add it (or OBS has closed it), they play on **Rain + media** as before. A hidden source still counts as open, unless you tick *Shutdown source when not visible* in its OBS properties.

**Viewers** shows only the viewer count (total and per site) on a transparent background. Add `&layout=column` for a column, `&align=right` to put it on the right, or `&size=1.5` to make it bigger. Add `&sites=none` for the total only, or `&total=0&sites=kick,twitch` for just those sites; without these, the *Viewer count* options apply. You can add the Viewers link several times with different options. Colours and effect follow the theme.

**OBS on another PC**: tick **Allow other PCs on my network**, pick this PC's address (usually `192.168.x.x`) and use that link on the OBS PC. If it doesn't load, click **Open firewall** and make sure both PCs are on the same network.

You can add `&fade=30` to a link to hide messages after 30 seconds.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Keys don't work in the game | Click **Turn on admin mode** if the game runs as administrator. Keep **Send keys as → Scan codes**. Raise **Hold for** to ~100 ms. Use **▶ Test** to check. |
| A channel can't connect | Set its **Route** to **Proxy** (and press **Test** on the proxy) or **System proxy**. The error line tells you the exact reason. |
| Kick chat stops after a while but still says *Connected* | Fixed in 3.7: RetChat renews Kick's connection before it expires and reconnects by itself if Kick goes quiet. Update to the latest version. |
| A word is counted twice | Keep **Bot messages count toward triggers** off. |
| Keyboard or mouse is still blocked | Press **Esc 5 times quickly**. Blocks also end by themselves after the set time. |
| Blocking doesn't work in the game | Click **Turn on admin mode** if the game runs as administrator. **Only the mouse** doesn't stop in the game: blocking the mouse in games needs admin mode. |
| A bot's messages still show, or a person is hidden as a bot | Right-click their message ▸ **Mark … as a bot** or **… is not a bot** (or edit the lists in *Appearance ▸ Bots*). |
| Windows Security says it blocked RetChat (*Controlled folder access*) | RetChat 4.3 no longer writes to protected folders like Documents. If you export settings or pick a backup folder there, choose another folder (e.g. Downloads) or allow RetChat in Windows Security ▸ Ransomware protection. |
| My settings are gone | Start RetChat: it offers to restore the newest daily backup. Or *Appearance ▸ Backup ▸ Import settings…* and pick an exported file or a backup from `%LOCALAPPDATA%\RetChat\Backups`. |
| Rain, trigger media or the countdown isn't visible in the game | Run the game in **borderless** or **windowed** mode; exclusive fullscreen draws over every window. |
| OBS on another PC can't open the page | Click **Open firewall**; both PCs must be on the same network (Windows network type: *Private*). |

## Make a theme pack

A pack is a folder with `pack.json` and pictures (SVG is easiest – AI models can write it). The full guide, with every option and three examples, is [packs/README.md](packs/README.md):

```bash
python src/pack_tool.py new my_pack            # a starting point
python src/pack_tool.py validate my_pack       # check it
python src/pack_tool.py index packs           # publish: update packs/index.json
```

Try it in RetChat with *Appearance ▸ Style ▸ Install from file…*.

## Run from source / build

```bash
pip install -r src/requirements.txt
python src/app.py
```

Build the `.exe` with PyInstaller:

```bash
pyinstaller src/RetChat2.spec
```

Test one channel without the window: `python src/connectors.py https://kick.com/r3stive 30`

<details>
<summary>How RetChat reads each platform</summary>

| Platform | Connection |
|---|---|
| Twitch | anonymous IRC over WebSocket; badges and profile pictures through Twitch's public GraphQL |
| Kick | Kick realtime WebSocket (Centrifugo), profile pictures from the public channel API |
| YouTube | the live-chat feed ("Live chat", not "Top chat") |
| Aparat | socket.io at `lws.aparat.com` |
| OneFa | socket.io at `onefa.ir` |

</details>

## License

[MIT](LICENSE) © 2026 DrPlague and R3sTivE. Free to use and modify, as long as the copyright notice stays.

---

<div align="center">

Made with ❤️ by **DrPlague** & **R3sTivE** · [kick.com/r3stive](https://kick.com/r3stive)

Thanks to **hamid_scorpion** for his character and theme · [Kick](https://kick.com/hamid-scorpion) · [YouTube](https://www.youtube.com/@hamid_scorpion)

</div>
