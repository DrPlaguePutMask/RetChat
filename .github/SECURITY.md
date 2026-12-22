# Security policy

## Supported versions

Only the **latest release** gets security fixes. RetChat tells you when a new version is out (*Update now*), so
please keep it up to date.

| Version | Supported |
|---|---|
| latest (5.5.1) | ✅ |
| older | ❌ – please update |

## Reporting a vulnerability

Please **don't** report security problems in public issues.

1. Open the repository's **[Security tab ▸ Report a vulnerability](https://github.com/DrPlaguePutMask/RetChat/security/advisories/new)**
   and describe the problem privately.
2. If that button isn't available, open a normal issue that only says *"I found a security problem – please contact
   me"* (no details), or message **[@DrPlaguePutMask](https://github.com/DrPlaguePutMask)** on GitHub, and we'll
   arrange a private way to talk.

Please include: the RetChat version, what an attacker could do, and the steps to reproduce it. We'll confirm we got
your report, keep you updated, and credit you in the release notes if you like.

## Good to know

- **Official downloads** come only from this repository's **Releases** page. Since 4.6 every release is built by
  GitHub Actions from the repository's code, with a `.sha256` file and a signed build-provenance attestation:
  `gh attestation verify RetChat_5.5.1.exe --repo DrPlaguePutMask/RetChat`. RetChat's own *Update now* checks the
  file's SHA-256 before starting it.
- RetChat **sends no data anywhere** of its own: it reads public chat and checks GitHub for updates and new theme
  packs (see *Privacy* in the README).
- **Donation site keys** (Donofa, Reymit, Sibmo) are sent only to their own site, encrypted for your Windows user in
  `%USERPROFILE%\.retchat2_donations.json`, and never written to logs, exports or backups. A way to read one from
  anywhere else counts as a security problem.
- **Theme packs are data only** – JSON, pictures and maths formulas read by RetChat's own parser. Nothing in a pack
  can run code; SVGs with scripts or links are refused, and every downloaded file is checked against its checksum.
  A way around these rules counts as a security problem.
- The OBS page is served on your PC only (`127.0.0.1`) unless you turn on *Allow other PCs on my network*.

---

## سیاست امنیتی (خلاصه)

فقط آخرین نسخه به‌روزرسانی امنیتی می‌گیرد. مشکل‌های امنیتی را **عمومی گزارش نکنید**: از
**[Security ▸ Report a vulnerability](https://github.com/DrPlaguePutMask/RetChat/security/advisories/new)** استفاده
کنید، یا اگر در دسترس نبود به **[@DrPlaguePutMask](https://github.com/DrPlaguePutMask)** پیام دهید. نسخه‌های رسمی فقط
از صفحه‌ی Releases همین مخزن هستند و از ۴.۶ با GitHub Actions ساخته می‌شوند (فایل `.sha256` و گواهی منشأ ساخت).
بسته‌های تم فقط داده‌اند و هیچ کدی اجرا نمی‌کنند.
