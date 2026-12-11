# joinidyll.com

Static site for Idyll (Idyll Social LLC). Hosted on Cloudflare Pages from this repo.

- `index.html` — landing page with the NYC email waitlist form and the attorney's notice under the button
- `support/`, `privacy/`, `terms/`, `thanks/` — one page each (`thanks/` is shown after every successful sign-up, new or repeat)
- `styles.css` — brand tokens (see BrandColors.md in the app repo)
- `functions/subscribe.js` — waitlist Pages Function: sends only the email, the 18+ confirmation and the sign-up page to Supabase `join_waitlist_site`

Deploy: push to `main`. Cloudflare Pages settings: framework None, build command empty, output directory `/`.

Waitlist rules (attorney's notice, 2026-12-08)
- The form collects an email address and the "I am 18 or older." box. Nothing else: no phone, no texts, no gender, no trial offer.
- The notice under the button is the attorney's text word for word. Do not edit it; any change needs his new wording, and the form and the function must still match it.
- No analytics, advertising or other third-party scripts or pixels on any page. Adding one needs a separate disclosure first.
- The sign-up page is set in `functions/subscribe.js` (`SOURCE`), never by the browser. A new value must also be added to `join_waitlist_site`'s list in the app repo.
- On a backend failure the person sees "That didn't go through. Try again in a minute." and never the thanks page.

Going live with the waitlist (in this order)
1. App repo: Tim applies `supabase/migrations/20261208_waitlist_site.sql` in the Supabase SQL editor, then runs `supabase/verification/20261208_waitlist_site_verify.sql` (17/17 PASS), `20261120_lockdown_verify.sql` and `drift_check.sql` (zero rows).
2. Push the `waitlist-email` branch, open its Cloudflare preview, and check the form, the notice, `/thanks` and the error states.
3. Merge to `main` (this deploys the live site).
