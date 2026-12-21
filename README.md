# joinidyll.com

Static site for Idyll (Idyll Social LLC). Hosted on Cloudflare Pages from this repo.

- `index.html` — landing page with the NYC waitlist form. Email sign-up with the attorney's notice under the button; the Text option is in the page but inert until text sign-up is switched on (below)
- `support/`, `privacy/`, `terms/`, `thanks/` — one page each (`thanks/` is shown after every successful email sign-up, new or repeat)
- `thanks/text/` — shown after every text sign-up (new, repeat, or after an earlier STOP); served only while text sign-up is on
- `waitlist/terms/`, `waitlist/privacy/` — the attorney's waitlist documents, with the notice above each
- `waitlist/text-preview/` — the text sign-up screen as the carrier reviewed it (not a form; kept as it is)
- `legal/sms/v1/` — frozen copy of that screen: the page, its styles, the two screenshots, the consent text and `MANIFEST.txt` with each file's sha256
- `styles.css` — brand tokens (see BrandColors.md in the app repo)
- `functions/subscribe.js` — waitlist Pages Function. Email: sends only the email, the 18+ confirmation and the sign-up page to Supabase `join_waitlist_site`. Text: passes the text fields to the `waitlist-text-signup` function in Supabase
- `functions/_middleware.js` — the text sign-up switch
- `deletion/` — the deletion link page (`https://joinidyll.com/deletion#<token>`, noindex). `status.js` reads the token from the fragment, removes it from the address bar, posts it to `/deletion-status` and shows the answer (textContent only). Its wording is placeholder, awaiting the attorney
- `functions/deletion-status.js` — POST only. Checks the token is 43 base64url characters (else answers as an expired link), forwards `{ token }` to the backend's deletion-status function using the same backend URL setting as `subscribe.js`, and returns its JSON unchanged. Logs nothing
- `functions/[[path]].js` — answers 404 for files visitors have no reason to fetch: this README, everything under `tests/` and `legal/`, and dotfiles. Pages serves the whole repo and has no ignore list for static files, so this is the only gate; a new internal file or folder goes in its `PRIVATE_FILES` / `PRIVATE_DIRS`. `check_site.py` check 7 fails if any file still reachable names the backend provider
- `_headers` — keeps `/tests/`, `/legal/`, `/thanks/text` and `/deletion/` out of search results; `/deletion/` also gets no-referrer, no-store and a same-origin-only CSP
- `tests/` — checks for the switch, the email path, the consent wording and the deletion page (run them before merging)

Deploy: push to `main`. Cloudflare Pages settings: framework None, build command empty, output directory `/`.

Waitlist rules (attorney's notice, 2026-12-08)
- Email sign-up collects an email address and the "I am 18 or older." box. Nothing else.
- The notice under the button is the attorney's text word for word. Do not edit it; any change needs his new wording, and the form and the function must still match it.
- No analytics, advertising or other third-party scripts or pixels on any page. Adding one needs a separate disclosure first.
- The sign-up page is set in `functions/subscribe.js` (`SOURCE`), never by the browser. A new value must also be added to `join_waitlist_site`'s list in the app repo.
- On a backend failure the person sees "That didn't go through. Try again in a minute." and never the thanks page.

Text sign-up rules (attorney's conditions, carrier campaign approved 2026-12-16)
- New York residents only. "Another state" is refused with nothing stored.
- The consent box is separate, unchecked, directly above the button, and is the attorney's text character for character: 558 characters, sha256 `d840254dfd2cdc39aaf7f2e0891e5b6b4bb855d0962dee9cd210263765407448`, the same as `/waitlist/text-preview/` and `legal/sms/v1/consent.txt`. Do not edit it. A new wording needs a new version (`sms-consent-v2`) in the app repo's `sms_consent_wordings`, a new `legal/sms/v2/` and the version in the form and in `subscribe.js`.
- Each opt-in is recorded with the number, state, 18+, time, the form's address, the wording version and the checkbox; no IP address or user agent is stored.
- Texts: one sign-up confirmation (sent once per number, ever) and one NYC launch announcement (sent by hand in the attorney's window). No offer or price in any text or on `/get/`.
- The download reminder is not sent and not built: people who have not downloaded the app cannot be reliably identified.
- STOP and HELP are answered by the messaging provider's built-in opt-out handling; an opt-out is also recorded on our side and stops any later send. These replies are set in the provider's console, word for word:
  - STOP: `Idyll: You're unsubscribed. We won't send any more waitlist texts.`
  - HELP: `Idyll: For help, email support@joinidyll.com. Msg & data rates may apply. Reply STOP to opt out.`
- The messaging provider is never named on the site.
- Keys for the messaging provider are never in this repo, a log or a chat. They live only in the Supabase function secrets.

The switch
- One Cloudflare setting, `TEXT_SIGNUP_OPEN` (Pages → Settings → Variables and Secrets, Production). Text sign-up is open only while it is exactly `true`.
- Off, unset, or the middleware failing: the home page shows email only (its visible text is the same as before text sign-up existed), the waitlist pages say "Only email sign-up is currently open.", `/thanks/text` is not served, and a posted text sign-up stores nothing.
- On: the Text option appears (Email stays the default), the waitlist pages' notice becomes "Idyll has not launched. This page applies to the joinidyll.com waitlist." (placeholder wording, awaiting the attorney), and text sign-ups go through.
- A change to the setting takes effect only after a new deployment (Deployments → the latest → Retry deployment).
- Also needed for text sign-up: `SITE_SIGNUP_SECRET` (type Secret), the same value as the Supabase function secret of that name.

Checks (run before merging; none needs network beyond the test library)
- `deno test --no-lock --allow-read tests/` — the switch, the email path (run against the main@b637822 copy in `tests/fixtures/`) and the text path
- `python3 -I tests/check_site.py` — visible text with the switch off, the consent box and its hashes, the frozen copy, one wording version, the notices, no third-party scripts
- `python3 -I legal/compare.py --target waitlist --base http://localhost:8765` (with `python3 -I -m http.server 8765` running) — accepts either waitlist notice

Going live with text sign-up: follow `docs/runbooks/waitlist_text.md` in the app repo. In short: database change, function secrets, function deploys, provider console, this branch merged with the switch off, the phone test, then the switch on and a redeploy.
