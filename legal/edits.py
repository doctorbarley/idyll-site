"""Tim's instructed edits to the attorney's working copies (Jan 1, 2027).
legal/build.py applies exactly these and nothing else. legal/compare.py
keeps its own copy, typed separately, and proves each page is the Word
text plus exactly these edits.

Each edit's target must be found exactly once in its document, or the
build stops. Kinds:
  replace        - one sentence (or the whole text of one paragraph or
                   list item) is replaced by new text.
  insert_before  - new text and a space go immediately before an anchor.
  section_body   - everything between a numbered heading and the next
                   heading is replaced by plain paragraphs.

Left out (Tim, Jan 1): the Dec 17 maps paragraph (B10) and gender
sentence (B9), which have no stated position. Not applied (Tim, Jan 1): the attorney's age-check wording for Terms
sections 2 and 5 (for when the age check is live); the effective-date
placeholders stay until Tim says to publish.
"""

EDITS = [
    # 1. Terms section 1, the waitlist texts sentence.
    {"doc": "terms", "kind": "replace", "label": "Terms section 1, waitlist texts",
     "old": ("If you separately opt in on joinidyll.com, Idyll Social LLC may send one automated NYC launch "
             "announcement and up to two reminders to the mobile number you provide."),
     "new": ("If you separately opt in on joinidyll.com, Idyll Social LLC may send up to three automated texts "
             "to the mobile number you provide: one sign-up confirmation, one NYC launch announcement and at "
             "most one reminder to download Idyll.")},

    # 2. Terms section 4, the whole body.
    {"doc": "terms", "kind": "section_body", "label": "Terms section 4, How the Service works",
     "section": "4.", "heading": "How the Service works",
     "paragraphs": [
         ("At the NYC launch, New York and New Jersey residents can sign up when their device is within 80 km "
          "(about 50 miles) of lower Manhattan. After joining, members can use Idyll while traveling. All date "
          "spots must be at public venues in New York City's five boroughs. These rules also apply to Idyll+."),
         ("A host posts a venue, category and short description. The spot appears in discovery for up to 72 "
          "hours. At its pending-request limit, it is hidden until the host responds. Requests remain pending "
          "until the host responds or the spot expires. Accepting a request closes the spot to further requests."),
         ("Members initially see a limited profile preview. A reveal displays the host's full profile. Reveals "
          "are limited and refill over time. Sending a join request lets the host see the requester's full "
          "profile. Acceptance lets both members see each other's full profiles and opens private chat. Section "
          "2's age requirements apply. We may access reported messages as described in the Privacy Policy and "
          "make disclosures required or permitted by law."),
         ("Discovery uses rounded device location, member preferences and the selected venue radius. That radius "
          "controls which venues you browse. Other members see venue locations and approximate distances. Your "
          "precise device location is not displayed."),
         ("Service areas may change. If you permanently move outside all areas we serve, email "
          "support@joinidyll.com to end Idyll+. We will arrange a prorated refund for unused paid time from the "
          "date you notify us and help stop future charges. We may change features subject to Sections 6 and 16. "
          "We do not guarantee a meeting or any member's attendance, conduct or identity."),
     ]},

    # 3. Terms section 10, before "We retain covered material".
    {"doc": "terms", "kind": "insert_before", "label": "Terms section 10, Idyll+ 30 days",
     "within": "When your account closes",
     "anchor": "We retain covered material",
     "new": ("For Idyll+, we destroy this material and delete all electronic copies no later than 30 days after "
             "the contract or the services under it end, whichever comes first, subject to the legally required "
             "retention described below.")},

    # 4. Privacy Policy section 11, what waitlist texts are sent.
    {"doc": "privacy", "kind": "replace", "label": "Privacy Policy section 11, what we send",
     "old": ("What we send: one automated text when Idyll is available in New York City and up to two automated "
             "reminders about getting the app (three campaign texts maximum)."),
     "new": ("If you opt in to NYC waitlist texts, we use your mobile number to send one automated sign-up "
             "confirmation, one automated NYC launch announcement and at most one automated download reminder.")},

    # 5-7. Dec 17 clarification, passage B10 (Tim's decisions, Jan 1, 2027).
    # 5. Terms section 4: the location sentence at the end of the fourth
    #    paragraph (the one about location), after edit 2 has set it.
    {"doc": "terms", "kind": "replace", "label": "Terms section 4, B10 location sentence",
     "old": "Your precise device location is not displayed.",
     "new": ("Your precise device location is not displayed. After joining, you can turn off location in iOS "
             "Settings and still use Idyll. Discover then shows date spots near Midtown Manhattan by default.")},

    # 6. Privacy section 7: the conflicting statement, keeping "Location:".
    {"doc": "privacy", "kind": "replace", "label": "Privacy section 7, B10 location sentence",
     "old": "turn off location access in iOS Settings; discovery will stop working but your account remains.",
     "new": ("After joining, you can turn off location in iOS Settings and still use Idyll. Discover then shows "
             "date spots near Midtown Manhattan by default.")},

    # 7. Privacy section 2 table, the Location row's "Required?" cell.
    {"doc": "privacy", "kind": "replace", "label": "Privacy section 2, Location Required? cell",
     "old": "Yes, for discovery",
     "new": "Used to check the sign-up area. Optional for discovery after sign-up."},
]
