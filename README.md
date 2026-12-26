# joinidyll.com

Static site for Idyll (Idyll Social LLC). Hosted on Cloudflare Pages from this repo.

- `index.html` — landing page with the NYC waitlist form. Email sign-up with the attorney's notice under the button; the Text option is in the page but inert until text sign-up is switched on (below)
- `support/`, `privacy/`, `terms/`, `thanks/` — one page each (`thanks/` is shown after every successful email sign-up, new or repeat)
- `thanks/text/` — shown after a new or repeat text sign-up, never after an earlier STOP (that attempt gets the same "try again" line as any other refusal); served only while text sign-up is on
- `waitlist/terms/`, `waitlist/privacy/` — the attorney's waitlist documents, with the notice above each
- `waitlist/text-preview/` — the current text sign-up screen (sms-consent-v2: Text first, nothing chosen on load; the two images show Text chosen so the consent box is visible). Not a form. Its address and the two image addresses must not change: the carrier registration points to them
- `legal/sms/v1/` — frozen copy of the screen the carrier first reviewed (sms-consent-v1), kept as the record of what earlier sign-ups saw
- `legal/sms/v2/` — frozen copy of the current screen (sms-consent-v2): the page, its styles, the two screenshots, the consent text and `MANIFEST.txt` with each file's sha256 and the screen markup hash
- `styles.css` — brand tokens (see BrandColors.md in the app repo)
- `assets/email/idyll-wordmark.png` — the wordmark at the top of the account emails (sign-up code, password reset). Its address must not change: the email templates in the Supabase dashboard load it from `https://joinidyll.com/assets/email/idyll-wordmark.png`. Made by `scripts/render-email-wordmark.swift` in the app repo
- `functions/subscribe.js` — waitlist Pages Function. Email: sends only the email, the 18+ confirmation and the sign-up page to Supabase `join_waitlist_site`. Text: passes the text fields to the `waitlist-text-signup` function in Supabase
- `functions/_middleware.js` — the text sign-up switch
- `deletion/` — the deletion link page (`https://joinidyll.com/deletion#<token>`, noindex). `status.js` reads the token from the fragment, removes it from the address bar, posts it to `/deletion-status` and shows the answer (textContent only). Its in-progress line is the attorney's (Dec 22); the other lines are placeholders or kept as they are
- `functions/deletion-status.js` — POST only. Checks the token is 43 base64url characters (else answers as an expired link), forwards `{ token }` to the backend's deletion-status function using the same backend URL setting as `subscribe.js`, and returns its JSON unchanged. Logs nothing
- `functions/[[path]].js` — answers 404 for files visitors have no reason to fetch: this README, everything under `tests/` and `legal/`, and dotfiles. Pages serves the whole repo and has no ignore list for static files, so this is the only gate; a new internal file or folder goes in its `PRIVATE_FILES` / `PRIVATE_DIRS`. `check_site.py` check 7 fails if any file still reachable names the backend provider (check 8: the only provider mark allowed in an image is the Apple Maps attribution on Apple's own map in `images/discover.webp`, required attribution that names no backend or vendor; Tim, Dec 26; pinned by hash)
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
- The consent box is separate, unchecked, directly above the button, and is the attorney's text character for character: 558 characters, sha256 `d840254dfd2cdc39aaf7f2e0891e5b6b4bb855d0962dee9cd210263765407448`, the same as `/waitlist/text-preview/` and `legal/sms/v1/consent.txt` and `legal/sms/v2/consent.txt`. Do not edit it. Any change to the text or to the screen around it (the channel choice and the consent box) needs a new version in the app repo's `sms_consent_wordings`, a new `legal/sms/vN/` and the version in the form and in `subscribe.js`. The site accepts only the current version (`sms-consent-v2`).
- The form (attorney's changes, 2026-12-21): Text is listed before Email and neither is chosen when the page loads; the consent box starts unchecked; it works without JavaScript. Submitting without a choice shows "Choose Text or Email." (placeholder, from the planner).
- Each opt-in is recorded with the number, state, 18+, the server's time, the form's address, the wording version and the checkbox. With JavaScript the form also sends two client-reported times (when the box was ticked, when the form was submitted, from `toISOString()`); `subscribe.js` passes them on only in exactly that shape, they are stored labelled as client-reported, and the server's time stays authoritative. No IP address or user agent is stored.
- A number that opted out (STOP) and signs up again does not see the thanks page, and the form never says that a particular number opted out: it gets "That didn't go through. Try again in a minute.", the same as any other refusal. Everyone who chooses Text sees the attorney's hint (Dec 22) above the number field: "If you opted out, text START to (607) 424-7618 from that phone, then sign up again." The sender number is the one constant `SMS_SENDER_DISPLAY` in `functions/_middleware.js`; the page carries a `{{SMS_SENDER}}` token in its place.
- Texts: one sign-up confirmation (sent once per number, ever) and one NYC launch announcement (sent by hand in the attorney's window). No offer or price in any text or on `/get/`.
- The download reminder is not sent and not built: people who have not downloaded the app cannot be reliably identified.
- STOP and HELP are answered by the messaging provider's built-in opt-out handling; an opt-out is also recorded on our side and stops any later send. These replies are set in the provider's console, word for word:
  - STOP: `Idyll: You're unsubscribed. We won't send any more waitlist texts.`
  - HELP: `Idyll: For help, email support@joinidyll.com. Msg & data rates may apply. Reply STOP to opt out.`
  - START: its reply wording is set in the provider's console too. START only lifts the opt-out: it never adds anyone to the waitlist and never resets the one-confirmation or one-launch limits.
- The messaging provider is never named on the site.
- Keys for the messaging provider are never in this repo, a log or a chat. They live only in the Supabase function secrets.

The switch
- One Cloudflare setting, `TEXT_SIGNUP_OPEN` (Pages → Settings → Variables and Secrets, Production). Text sign-up is open only while it is exactly `true`.
- Off, unset, or the middleware failing: the home page shows email only, and the home page and both waitlist pages are word for word what they were before text sign-up existed (the waitlist pages say "Only email sign-up is currently open." and keep "When text sign-up opens, ..."). `/thanks/text` is not served, and a posted text sign-up stores nothing.
- On: the Text and Email choice appears (Text first, neither chosen). On each waitlist page, in the same response, the notice becomes "Idyll has not launched. This page applies to the joinidyll.com waitlist." and one sentence loses "When text sign-up opens, " with the next word capitalised (approved by the attorney, email, 2026-12-21). If the notice or the sentence is not found exactly once, the page is served unchanged, so the notice and the body are always true together. Text sign-ups go through.
- A change to the setting takes effect only after a new deployment (Deployments → the latest → Retry deployment).
- Also needed for text sign-up: `SITE_SIGNUP_SECRET` (type Secret), the same value as the Supabase function secret of that name.

Checks (run before merging; none needs network beyond the test library)
- `deno test --no-lock --allow-read tests/` — the switch, the email path (run against the main@b637822 copy in `tests/fixtures/`) and the text path
- `python3 -I tests/check_site.py` — visible text with the switch off, the consent box and its hashes, the frozen copy, one wording version, the notices, no third-party scripts
- `python3 -I legal/compare.py --target waitlist --base http://localhost:8765` (with `python3 -I -m http.server 8765` running) — accepts either waitlist state: the off notice with the original sentences, or the on notice with the approved edit
- `python3 -I legal/check.py --waitlist` — the static waitlist pages carry the off notice and the original sentence once each, and the middleware holds the approved pairs

Going live with text sign-up: follow `docs/runbooks/waitlist_text.md` in the app repo. In short: database change, function secrets, function deploys, provider console, this branch merged with the switch off, the phone test, then the switch on and a redeploy.
