# Site restyle to the app's look (Dec 26): before and after

Private: everything under a dot-folder answers 404 on joinidyll.com (functions/[[path]].js).

Each page at 375px (phone; rendered in a 375px frame) and 1280px (desktop), light, reduced motion.
Long pages are cut at 5200px (phone) and 3400px (desktop).

- home: the home page as the static file serves it (text sign-up switch off: email only)
- home-text-on: the home page with the text sign-up blocks shown, as the live switch serves it
- home-text-chosen: the same with Text chosen, as the registered screenshots show it
- get, support, safety, privacy, terms, waitlist-privacy, waitlist-terms, thanks, thanks-text, reset
- deletion: identical before and after (byte-for-byte PNGs)
- waitlist-text-preview, legal-sms-v1, legal-sms-v2: the preview and the two frozen copies. Their own
  files are unchanged; they load the shared /styles.css, so the header, wordmark, page colour and
  the notice box follow the new look while their forms keep their own colours.

home-text-on and home-text-chosen are local copies made only for these screenshots (templates
unwrapped, START number filled in, Text ticked by a script); they are not in the site.
