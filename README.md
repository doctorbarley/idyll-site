# joinidyll.com

Static site for Idyll (Idyll Dating LLC). Hosted on Cloudflare Pages from this repo.

- `index.html` — landing page (sign-up form paused, kept in an HTML comment)
- `support/`, `privacy/`, `terms/`, `thanks/` — one page each
- `styles.css` — brand tokens (see BrandColors.md in the app repo)
- `functions/subscribe.js` — waitlist Pages Function, switched off by `WAITLIST_OPEN = false` (every POST gets 410)

Deploy: push to `main`. Cloudflare Pages settings: framework None, build command empty, output directory `/`.

Restoring the waitlist (paused 2026-12-04 at the attorney's request; needs new approved wording first):
1. `index.html`: delete the `PAUSED` / `END PAUSED` comment lines around the form and around the lower button, remove the `.paused` notice, and set `var WAITLIST_OPEN = true;` in the page script.
2. `functions/subscribe.js`: set `const WAITLIST_OPEN = true;`; in `thanks/index.html` uncomment the old message and remove the notice; re-add the header `Join the waitlist` button if wanted.
3. Push to a branch, check the Cloudflare preview, then merge to `main`.
