"""Publish gate for the legal pages. Fails (exit 1) while any of these
is true, so the pages cannot go live by accident:

  - a date placeholder is still on a page:
      "[publication date]" (terms, terms/1.0)
      "[insert date when published]" (privacy)
  - a legal page still carries robots noindex (unless --noindex-ok: Tim,
    Jan 1, 2027, published with noindex kept for now);
  - legal/manifest.txt is not frozen, or its checksum for terms/1.0
    does not match the file;
  - /terms and /terms/1.0 do not carry the same legal text while 1.0
    is the current version;
  - a waitlist page (/waitlist/terms, /waitlist/privacy) does not carry
    exactly one of the two allowed notices, outside the legal text: the
    "off" notice (text sign-up closed; the static files) or the "on"
    notice (functions/_middleware.js while TEXT_SIGNUP_OPEN is "true"),
    each with its own version of the one edited body sentence: the
    original with "off", the approved edit with "on" (attorney email,
    2026-12-21: "When text sign-up opens, " removed and the next word
    capitalised; nothing else changes and the effective date stays).
    The static files must be the "off" version; the middleware must hold
    the same notices and sentence pairs.

Run from anywhere:
    python3 -I ~/Documents/idyll-site/legal/check.py
Only the waitlist rule (works on main, which does not carry terms/1.0
or legal/manifest.txt; those live on legal-pages-v1):
    python3 -I ~/Documents/idyll-site/legal/check.py --waitlist
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START, END = "<!-- legal:start -->", "<!-- legal:end -->"

PLACEHOLDERS = {
    "terms/index.html": "[publication date]",
    "terms/1.0/index.html": "[publication date]",
    "privacy/index.html": "[insert date when published]",
}
LEGAL_PAGES = ["terms/index.html", "terms/1.0/index.html", "privacy/index.html", "safety/index.html"]
WAITLIST_PAGES = ["waitlist/terms/index.html", "waitlist/privacy/index.html"]
NOTICE_OFF = ("Idyll has not launched. This page applies to the joinidyll.com waitlist. "
              "Only email sign-up is currently open.")
NOTICE_ON = "Idyll has not launched. This page applies to the joinidyll.com waitlist."
# The approved edit (attorney email, 2026-12-21): page -> (original sentence,
# sentence while text sign-up is open). Typed here from the brief.
SENTENCES = {
    "waitlist/terms/index.html": (
        "When text sign-up opens, New York residents can choose the Text option, enter their own "
        "U.S. mobile number, check the separate SMS consent box and submit the form.",
        "New York residents can choose the Text option, enter their own U.S. mobile number, check "
        "the separate SMS consent box and submit the form."),
    "waitlist/privacy/index.html": (
        "When text sign-up opens, only New York residents can opt in.",
        "Only New York residents can opt in."),
}


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def legal_text(text):
    return "\n".join(re.findall(re.escape(START) + r"(.*?)" + re.escape(END), text, re.S))


def waitlist_failures():
    failures = []
    mw = read("functions/_middleware.js")
    for rel in WAITLIST_PAGES:
        page = read(rel)
        off, on = SENTENCES[rel]
        notices = re.findall(r'<p class="notice waitlist-notice" role="note">(.*?)</p>', page, re.S)
        if len(notices) != 1 or notices[0] not in (NOTICE_OFF, NOTICE_ON):
            failures.append("%s: notice %r is not exactly one of the two allowed notices" % (rel, notices))
        elif notices[0] in legal_text(page):
            failures.append("%s: the notice is inside the legal text" % rel)
        elif notices[0] != NOTICE_OFF:
            failures.append("%s: the static file must carry the off notice" % rel)
        if legal_text(page).count(off) != 1:
            failures.append("%s: the original sentence is not in the legal text exactly once" % rel)
        rest = off[len("When text sign-up opens, "):]
        if on != rest[0].upper() + rest[1:]:
            failures.append("%s: the on sentence is not exactly the approved edit" % rel)
        if '"%s"' % off not in mw or '"%s"' % on not in mw:
            failures.append("%s: functions/_middleware.js does not hold this sentence pair" % rel)
    for n in (NOTICE_OFF.split(". Only")[0], "Only email sign-up is currently open.", '"%s"' % NOTICE_ON):
        if n not in mw:
            failures.append("functions/_middleware.js does not hold the notice text %r" % n)
    return failures


def main():
    if sys.argv[1:] == ["--waitlist"]:
        failures = waitlist_failures()
        if failures:
            print("WAITLIST PAGES NOT AS APPROVED")
            for f in failures:
                print("  - " + f)
            sys.exit(1)
        print("Waitlist pages: off notice and original sentences in the static files; the middleware holds the approved on notice and edits.")
        return
    failures = []
    for rel, ph in PLACEHOLDERS.items():
        if ph in read(rel):
            failures.append("%s: placeholder %s is still present" % (rel, ph))
    for rel in LEGAL_PAGES:
        if "--noindex-ok" not in sys.argv[1:] and re.search(r'<meta name="robots" content="[^"]*noindex', read(rel)):
            failures.append("%s: robots noindex is still present" % rel)

    manifest = read("legal/manifest.txt")
    if "status: frozen" not in manifest:
        failures.append("legal/manifest.txt: status is not frozen (run the publish build)")
    for rel, digest in re.findall(r"^(\S+/index\.html) sha256:([0-9a-f]{64})$", manifest, re.M):
        actual = hashlib.sha256(legal_text(read(rel)).encode("utf-8")).hexdigest()
        if actual != digest:
            failures.append("%s: legal text checksum %s does not match manifest %s" % (rel, actual, digest))

    if legal_text(read("terms/index.html")) != legal_text(read("terms/1.0/index.html")):
        failures.append("terms/index.html and terms/1.0/index.html carry different legal text")

    failures += waitlist_failures()

    if failures:
        print("NOT READY TO PUBLISH")
        for f in failures:
            print("  - " + f)
        sys.exit(1)
    print("Ready to publish: no placeholders, %s, archive checksum matches."
          % ("noindex allowed (--noindex-ok)" if "--noindex-ok" in sys.argv[1:] else "no noindex"))


if __name__ == "__main__":
    main()
