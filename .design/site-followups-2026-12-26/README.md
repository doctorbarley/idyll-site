Site follow-ups, Dec 26 (after the restyle 8b141f3). Internal, not served.

deletion/before, deletion/after: /deletion/ at 375 and 1280 px, before and after removing the
two deletion.css overrides (card and heading), so it uses the shared card and heading.

home/before, home/after: the home page at 375 and 1280 px, before and after replacing
all four phone images with captures of the current app.

images/discover.webp: published Dec 26 (Tim's decision): the Apple Maps logo and Legal link
MapKit draws on Apple's own map are required attribution and name no backend or vendor. It is
the one exception in tests/check_site.py check 8, pinned by hash. The home/after shots were
retaken with it.

Source of the captures: app repo, WhatIfIOS/Previews/WebsiteScreenPreviews.swift (#Preview
only, made-up sample data), rendered on iPhone 17, then scripts/website-shot-fullbleed.swift
(fills the canvas frame, scales to 720x1565) and cwebp -q 88 -m 6.
