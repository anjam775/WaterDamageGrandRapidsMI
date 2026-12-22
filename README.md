# Rapids Water Cleanup

Static referral site for water damage restoration in Grand Rapids, MI: waterdamagegrandrapidsmi.com.

- Edit pages in `scripts/content/*.html` (JSON meta block + HTML body). Shared values (brand, phone, domain, date) live in `SITE` in `scripts/build.py`.
- Static files (CSS, JS, images, `_headers`, robots) live in `static/`.
- Build: `python3 scripts/build.py` writes the site to `public/`.
- Audit: `python3 scripts/audit.py` must report `ISSUES: 0` before pushing.
- Cloudflare Pages: no build command, output directory `public`. The `functions/` folder provides `/api/lead`; set `RESEND_API_KEY` and `LEAD_TO_EMAIL` (optional `LEAD_FROM_EMAIL`).
- Swapping the phone: change `phone_display` and `phone_tel` in `scripts/build.py` and `PHONE_TEL` in `scripts/audit.py`, then rebuild.
- Progress: `STATUS.md` (where things stand), `RECORD_REGISTER.md` (every step), `PLAN.md` (sitemap and keyword map).
