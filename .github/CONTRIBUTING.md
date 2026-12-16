# Contributing to RetChat

Thanks for helping! RetChat is a Windows app (Python + PyQt6) that reads live chat from Twitch, Kick, YouTube, Aparat
and OneFa and shows it in an app window, an overlay and an OBS browser source. There are many ways to help – you don't
have to write code.

## Ways to help

- **Report a bug** – use *Issues ▸ New issue ▸ Bug report*. Say which RetChat version and which site(s) you use, what
  you did, what happened, and what you expected. Screenshots help a lot.
- **Suggest a feature** – *Issues ▸ New issue ▸ Feature request*.
- **Make a theme pack** – themes and special looks are just files (`pack.json` + pictures), no code. The full guide is
  [packs/README.md](../packs/README.md). Check your pack with `python src/pack_tool.py validate <folder>`, then share it
  with *Issues ▸ New issue ▸ Theme pack* or a pull request that adds it to `packs/`.
- **Translate** – the Persian text lives in `src/i18n.py` (English → Persian). Fixes and better wording are welcome.
- **Write code** – see below.

Please read the [code of conduct](CODE_OF_CONDUCT.md) first. For security problems, **don't open a public issue** –
see [SECURITY.md](SECURITY.md).

## Run from source

```powershell
git clone https://github.com/DrPlaguePutMask/RetChat.git
cd RetChat
python -m pip install -r src/requirements.txt
python src/app.py
```

Python 3.12 on Windows 10 / 11 is what we build with.

## Build the exe

```powershell
python -m pip install -r src/requirements-build.txt
python -m PyInstaller src/RetChat2.spec --noconfirm
```

To give someone a **test version** with the donation log (*Donations ▸ Log for testing*), set
`$env:RETCHAT_TEST_BUILD = "1"` first; the exe then has `_test` in its name. From source: `$env:RETCHAT_TEST = "1"`.
Tests for donations (made-up payloads, no real site is contacted): `python src/tests/test_donations.py`.

The exe appears in `dist/`. Official releases are built by GitHub Actions from a version tag
(`.github/workflows/release.yml`) – please don't attach your own builds to issues as "fixed versions".

## Code guidelines

- Keep changes small and focused; one topic per pull request.
- Match the style around you: plain names, short comments that say *why*, no new dependencies unless really needed.
- **Every user-visible text** goes through `T("…")` and gets a Persian translation in `src/i18n.py`. Check the layout in
  both languages – Persian is right-to-left.
- What the app shows must look the same in the app, the overlay and the OBS page (`obs_*.py`).
- **Theme packs stay data only** – never add a way for a pack to run code. New pack options are new keys in
  `pack.json`, checked in `src/packs.py` and documented in `packs/README.md` and `packs/schema.json`.
- No game logos or copied game art – game themes are "in the style of", drawn by RetChat itself.
- Never commit tokens, stream keys, passwords or personal data.

## Pull requests

1. Fork the repository and create a branch (`fix-kick-emotes`, `pack-neon-city` …).
2. Make your change and try it: run the app, check the overlay / OBS page if you touched them, and run
   `python src/pack_tool.py validate` for packs.
3. Open a pull request and fill in the template: what changed, why, and how you tested it (screenshots for anything
   visual).

The maintainers review pull requests when they can. Thank you!

---

## مشارکت (خلاصه)

راه‌های کمک: گزارش باگ و پیشنهاد در بخش *Issues*، ساخت بسته‌ی تم (فقط فایل – راهنما: [packs/README.md](../packs/README.md))،
بهبود ترجمه‌ی فارسی در `src/i18n.py`، یا نوشتن کد. برای اجرا از سورس: `pip install -r src/requirements.txt` و `python src/app.py`.
هر متن جدید باید با `T("…")` نوشته شود و ترجمه‌ی فارسی داشته باشد، و برنامه، اورلی و OBS باید یکسان دیده شوند.
مشکل‌های امنیتی را عمومی گزارش نکنید – [SECURITY.md](SECURITY.md) را ببینید.
