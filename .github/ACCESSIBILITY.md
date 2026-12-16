# Accessibility

We want RetChat to work for every streamer and every viewer – including people with low vision, colour blindness,
motion sensitivity, or who read right-to-left languages.

## What RetChat does today

- **Two languages, both directions**: the whole interface is in English and Persian, with right-to-left layout and
  right-to-left messages handled per message (or forced in *Messages ▸ Text direction*).
- **Readable text**: chat font and text size can be changed (up to 40 px), and the name size separately. The trigger
  bars, viewer counters and the OBS page can be made bigger too.
- **Contrast**: high-contrast colour themes (e.g. *Light*, *Mono*), and every colour can be set by hand – message
  text, names, boxes, borders, background, viewer counters. Dark text on light themes and light text on dark ones
  are chosen automatically where RetChat picks the colour.
- **Colour isn't the only signal**: event cards also show an icon and text (💰 donation, 🎉 sub …), trigger rows
  have captions under their icons (*Test, Edit, Delete*), and bars show their numbers.
- **Less motion**: *Messages ▸ Animation ▸ No animation* turns off message animations; *Animation opacity* at 0 hides
  theme animations; big theme effects and emoji rain can be switched off; any theme can be used with its background
  at 0.
- **No time pressure for streamers**: games keep rounds open for a while, and nothing in the app needs fast clicks.
- **Keyboard**: the trigger editor and dialogs work with Tab / Enter / Esc; *Esc pressed 5 times* always ends every
  input block.

## Known limitations

- The chat itself is drawn as a picture for speed, so **screen readers can't read the messages** in the app window.
  The OBS page is real HTML text and works better with assistive tools.
- Some theme textures and animated themes can lower text contrast – choose a simple colour theme if text is hard to
  read.
- Not every control has a full keyboard shortcut yet, and some tooltips are the only description of a setting.
- Theme packs made by other people may not follow these guidelines.

## Tell us about a barrier

If something in RetChat is hard or impossible for you to use, please open an issue
(*Issues ▸ New issue ▸ Bug report*, and start the title with **"Accessibility:"**), or message
[@DrPlaguePutMask](https://github.com/DrPlaguePutMask) or [kick.com/r3stive](https://kick.com/r3stive). Tell us what
you tried to do, what got in the way, and what assistive technology you use, if any. Accessibility problems are
treated as bugs.

---

## دسترسی‌پذیری (خلاصه)

RetChat کاملاً دوزبانه (انگلیسی و فارسی) و راست‌به‌چپ است، اندازه‌ی متن و همه‌ی رنگ‌ها قابل تغییرند، تم‌های پرکنتراست دارد،
رویدادها علاوه بر رنگ آیکون و متن دارند، و انیمیشن‌ها با «بدون انیمیشن» و «شفافیت انیمیشن‌ها = ۰» خاموش می‌شوند. چت در
پنجره‌ی برنامه به‌صورت تصویر کشیده می‌شود و صفحه‌خوان‌ها نمی‌توانند آن را بخوانند (صفحه‌ی OBS متن واقعی است). اگر چیزی
برایتان سخت یا غیرممکن است، یک Issue با عنوان شروع‌شونده با **«Accessibility:»** باز کنید یا پیام دهید.
