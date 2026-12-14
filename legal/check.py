"""Publish gate for the legal pages. Fails (exit 1) while any of these
is true, so the pages cannot go live by accident:

  - a date placeholder is still on a page:
      "[publication date]" (terms, terms/1.0)
      "[insert date when published]" (privacy)
  - a legal page still carries robots noindex;
  - legal/manifest.txt is not frozen, or its checksum for terms/1.0
    does not match the file;
  - /terms and /terms/1.0 do not carry the same legal text while 1.0
    is the current version.

Run from anywhere:
    python3 -I ~/Documents/idyll-site/legal/check.py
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


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def legal_text(text):
    return "\n".join(re.findall(re.escape(START) + r"(.*?)" + re.escape(END), text, re.S))


def main():
    failures = []
    for rel, ph in PLACEHOLDERS.items():
        if ph in read(rel):
            failures.append("%s: placeholder %s is still present" % (rel, ph))
    for rel in LEGAL_PAGES:
        if re.search(r'<meta name="robots" content="[^"]*noindex', read(rel)):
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

    if failures:
        print("NOT READY TO PUBLISH")
        for f in failures:
            print("  - " + f)
        sys.exit(1)
    print("Ready to publish: no placeholders, no noindex, archive checksum matches.")


if __name__ == "__main__":
    main()
