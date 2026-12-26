Site follow-ups, Dec 26 (after the restyle 8b141f3). Internal, not served.

deletion/before, deletion/after: /deletion/ at 375 and 1280 px, before and after removing the
two deletion.css overrides (card and heading), so it uses the shared card and heading.

home/before, home/after: the home page at 375 and 1280 px, before and after replacing
hosting.webp, date-spot.webp and messages.webp with captures of the current app.

home/held/discover-new.webp: the new Discover capture, held back. It shows the map's own
logo and Legal link in the bottom-left corner; images/discover.webp stays the old image
until that is decided.

Source of the captures: app repo, WhatIfIOS/Previews/WebsiteScreenPreviews.swift (#Preview
only, made-up sample data), rendered on iPhone 17, then scripts/website-shot-fullbleed.swift
(fills the canvas frame, scales to 720x1565) and cwebp -q 88 -m 6.
