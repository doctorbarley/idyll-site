"""Text sign-up drift check. Exits 1 on any failure.

    python3 -I ~/Documents/idyll-site/tests/check_site.py

  1. Switch off: the home page's visible text equals today's home page
     (tests/fixtures/index_main_b637822.html.txt, a byte copy of index.html at main@b637822).
     Template contents, scripts, styles and comments are not visible text.
  2. The text sign-up screen on the home page (inside its templates) is the frozen v2 screen,
     character for character: the channel choice (Text before Email, neither chosen) and the
     consent box (unchecked). The consent text is 558 characters with sha256 d840254d...7448,
     equals legal/sms/v1/consent.txt and legal/sms/v2/consent.txt (v2 keeps v1's text); the
     screen markup hash is 603b8aa7...5fbc.
  3. legal/sms/v1/ and legal/sms/v2/ match their MANIFEST.txt files, and the preview page is the
     v2 frozen copy (its URL and its two screenshots' URLs never change).
  4. One wording version everywhere: the form's hidden field, functions/subscribe.js and the
     current manifest all say sms-consent-v2.
  5. The waitlist pages carry exactly one of the two allowed notices (static files: the "off"
     notice) and the original body sentence once (approved edit, attorney email 2026-12-21:
     with the switch on, "When text sign-up opens, " is removed and the next word capitalised);
     functions/_middleware.js uses the same notices and sentence pairs.
  6. No page loads a third-party script, and no site file names the messaging provider.
  7. No visitor-reachable file names the backend provider or its hostname. Reachable: every
     repo file except .git/, functions/ and what functions/[[path]].js answers 404 for.
  8. Provider marks in images: the one allowed mark is the Apple Maps attribution MapKit draws
     on Apple's own map in images/discover.webp (pinned by sha256; Tim, 2026-12-26). No other
     image may show a provider mark, and checks 6 and 7 still apply to every file.
  9. The legal pages (/terms, /terms/1.0, /privacy, /safety) carry the attorney's Word text plus
     exactly Tim's instructed edits and nothing else: runs legal/compare.py --local, which reads
     the Word files from ~/Documents/Legal (never in this repo; override with IDYLL_LEGAL_SOURCE)
     and fails if they are missing.
 10. Icons: every HTML page the site serves, except the frozen legal/sms/ copies and the text
     sign-up preview, links exactly the current icon set (the home page's: favicon-32.png and
     apple-touch-icon.png at ?v=3) and no other icon or manifest link; legal/build.py's two
     page templates carry the same set.
"""
import hashlib
import html.parser
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONSENT_SHA256 = "d840254dfd2cdc39aaf7f2e0891e5b6b4bb855d0962dee9cd210263765407448"
CONSENT_MARKUP_SHA256 = "885d6634efda6d7ba6c96b20190421b8d40e759f1a769c8ac236d82340a71b5f"
SCREEN_MARKUP_SHA256 = "603b8aa7dcfbf0bfc11841d66cdf4f432335e1a1d849db897e6be5c38c215fbc"
VERSION = "sms-consent-v2"
FROZEN = ("legal/sms/v1/", "legal/sms/v2/")
CURRENT = "legal/sms/v2/"
# Typed here from the brief, not imported from the middleware.
NOTICE_OFF = ("Idyll has not launched. This page applies to the joinidyll.com waitlist. "
              "Only email sign-up is currently open.")
NOTICE_ON = "Idyll has not launched. This page applies to the joinidyll.com waitlist."
# The attorney's approved edit (email, 2026-12-21): (page, original sentence, sentence while
# text sign-up is open). Remove only "When text sign-up opens, " and capitalise the next word.
# Visible text of the static (switch off) waitlist pages, as at main@b637822, before text
# sign-up existed. With the switch off they must stay word for word the same.
WAITLIST_OFF_TEXT_SHA256 = {
    "waitlist/terms/index.html": "57c7b213db089799d616fe9538fd836802ad6400f1582038d4def78671cda2e1",
    "waitlist/privacy/index.html": "58d8c3a00ba5ffb8ca099327350ae7b0b5a4b76d65a48cf14d9496e4701ecb5f",
}
SENTENCES = (
    ("waitlist/terms/index.html",
     "When text sign-up opens, New York residents can choose the Text option, enter their own U.S. "
     "mobile number, check the separate SMS consent box and submit the form.",
     "New York residents can choose the Text option, enter their own U.S. mobile number, check the "
     "separate SMS consent box and submit the form."),
    ("waitlist/privacy/index.html",
     "When text sign-up opens, only New York residents can opt in.",
     "Only New York residents can opt in."),
)


# 9. The published effective dates (Tim, Jan 1, 2027), typed here: the Word files keep their
# placeholders, and the pages must carry these in their place.
LEGAL_FILLS = ("[publication date]=January 1, 2027", "[insert date when published]=January 1, 2027")


# 10. The current icon links (the interlaced symbol, Dec 26; ?v=3 from Jan 1, 2027 so browsers
# that cached the two-hearts icon fetch again). Typed here, not read from the home page.
ICON_LINKS = ('<link rel="icon" type="image/png" sizes="32x32" href="/images/favicon-32.png?v=3">',
              '<link rel="apple-touch-icon" href="/images/apple-touch-icon.png?v=3">')
ICON_FROZEN = ("legal/sms/", "waitlist/text-preview/")


def read(rel, mode="r"):
    with open(os.path.join(ROOT, rel), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


class Visible(html.parser.HTMLParser):
    """Text a visitor can see in <body>: skips template, script, style, head and comments."""
    SKIP = {"template", "script", "style", "head", "title", "noscript"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def visible_text(page):
    p = Visible()
    p.feed(page)
    return re.sub(r"\s+", " ", " ".join(p.parts)).strip()


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


# 7. The backend's provider name and its project hostname, as sha256 of the lowercase word
# (so this file does not name them either). Every file a visitor can reach is checked:
# everything in the repo except .git/, functions/ (Pages runs it and does not serve it) and
# the paths functions/[[path]].js answers 404 for. No exceptions.
BACKEND_NEEDLES = {
    8: "4d7594e57f7d03f35ede2d316cda4cdb7df66b28963738e836a2f16d9fc9eb4d",
    20: "b911ad880a152a15e3a966ae26edabb680f6da17b3809d6a1f36c0eb42146fba",
}
found_count = [0]

# 8. Provider marks in images. Checks 6 and 7 read bytes, not pixels, so an image that shows a
# provider's name or logo is listed here by path and sha256. There is one exception, and only
# for this mark: the Apple Maps logo and "Legal" link that MapKit draws on Apple's own map, in
# the bottom-left of the home page's Discover screenshot. It is required map attribution and
# names no backend or vendor (Tim's decision, 2026-12-26). Any other provider name or logo,
# in text or in an image, is still not allowed; checks 6 and 7 still read this file too.
# Changing the image changes its hash and fails here until the new image is looked at again.
MAP_ATTRIBUTION = "Apple Maps attribution on Apple's own map"
PROVIDER_MARK_IMAGES = {
    "images/discover.webp": (MAP_ATTRIBUTION,
                             "c4e5039ab5f6365e5ee81524aa36c22f356943a930eb5e2175eb79f52a67f53b"),
}


def private_rules():
    """PRIVATE_FILES and PRIVATE_DIRS from functions/[[path]].js (the one list)."""
    import json
    src = read("functions/[[path]].js")
    files = json.loads(re.search(r"export const PRIVATE_FILES = (\[[^\]]*\]);", src).group(1))
    dirs = json.loads(re.search(r"export const PRIVATE_DIRS = (\[[^\]]*\]);", src).group(1))
    return files, dirs


def reachable(rel, rules):
    """Mirror of isPrivate() for repo paths: False for files the catch-all answers 404."""
    files, dirs = rules
    p = "/" + rel.replace(os.sep, "/").lower()
    if p in files or any(p == d or p.startswith(d + "/") for d in dirs):
        return False
    return not any(seg.startswith(".") and seg != ".well-known" for seg in p.split("/"))


def names_backend(data):
    """True if any lowercase alphanumeric run contains a needle."""
    for word in set(re.findall(r"[a-z0-9]+", data.lower())):
        for n, digest in BACKEND_NEEDLES.items():
            for i in range(len(word) - n + 1):
                if hashlib.sha256(word[i:i + n].encode()).hexdigest() == digest:
                    return True
    return False


def backend_named_files():
    found = []
    rules = private_rules()
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if os.path.relpath(dirpath, ROOT) == ".":
            dirnames[:] = [d for d in dirnames if d not in (".git", "functions")]
        for fn in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT)
            if not reachable(rel, rules):
                continue
            found_count[0] += 1
            if names_backend(read(rel, "rb").decode("latin-1")):
                found.append(rel)
    return found


def main():
    failures = []
    ok = lambda cond, msg: None if cond else failures.append(msg)

    home = read("index.html")
    baseline = read("tests/fixtures/index_main_b637822.html.txt")

    # 1. Switch off: same visible text as today.
    a, b = visible_text(baseline), visible_text(home)
    print("1. visible text, switch off: today %d words, this branch %d words: %s"
          % (len(a.split()), len(b.split()), "identical" if a == b else "DIFFERENT"))
    ok(a == b, "home page visible text differs from main@b637822 with the switch off")

    # 2. The text sign-up screen: channel choice and consent box.
    span = r'<label class="sms text-only"><input type="checkbox" name="sms_consent" value="yes"> <span id="sms-consent-text">(.*?)</span></label>'
    label = r'<label class="sms text-only"><input type="checkbox" name="sms_consent" value="yes"> <span id="sms-consent-text">.*?</span></label>'
    fieldset = r'<fieldset class="opts channel">.*?</fieldset>'
    preview_path = "waitlist/text-preview/index.html"
    frozen = read(CURRENT + "index.html")
    home_m, frozen_m = re.findall(span, home, re.S), re.findall(span, frozen, re.S)
    home_l, frozen_l = re.findall(label, home, re.S), re.findall(label, frozen, re.S)
    home_f, frozen_f = re.findall(fieldset, home, re.S), re.findall(fieldset, frozen, re.S)
    for name, found in (("home consent box", home_m), ("frozen consent box", frozen_m),
                        ("home channel choice", home_f), ("frozen channel choice", frozen_f)):
        ok(len(found) == 1, "%s found %d times (expected 1)" % (name, len(found)))
    if home_m and frozen_m and home_f and frozen_f:
        markup = home_m[0]
        text = strip_tags(markup)
        text_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        markup_sha = hashlib.sha256(markup.encode("utf-8")).hexdigest()
        screen_sha = hashlib.sha256((home_f[0] + "\n" + home_l[0]).encode("utf-8")).hexdigest()
        print("2. consent box: %d characters, text sha256 %s, consent markup sha256 %s, screen markup sha256 %s"
              % (len(text), text_sha, markup_sha, screen_sha))
        ok(home_l[0] == frozen_l[0], "home consent box markup differs from the frozen v2 copy")
        ok(home_f[0] == frozen_f[0], "home channel choice differs from the frozen v2 copy")
        ok(len(text) == 558, "consent text is %d characters (expected 558)" % len(text))
        ok(text_sha == CONSENT_SHA256, "consent text sha256 %s (expected %s)" % (text_sha, CONSENT_SHA256))
        ok(markup_sha == CONSENT_MARKUP_SHA256, "consent markup sha256 %s (expected %s)" % (markup_sha, CONSENT_MARKUP_SHA256))
        ok(screen_sha == SCREEN_MARKUP_SHA256, "screen markup sha256 %s (expected %s)" % (screen_sha, SCREEN_MARKUP_SHA256))
        for d in FROZEN:
            ok(text == read(d + "consent.txt"), "consent text differs from %sconsent.txt" % d)
        f = home_f[0]
        ok(f.find('id="channel-text"') < f.find('id="channel-email"'), "Text is not listed before Email")
        ok(not re.search(r"\bchecked\b", f), "a channel is chosen when the page loads")
    ok(not re.search(r'name="sms_consent"[^>]*\bchecked\b', home), "home page: consent box is pre-checked")
    ok(not re.search(r'name="age18"[^>]*\bchecked\b', home), "home page: 18+ box is pre-checked")

    # 3. Frozen copies (v1 stays the record of what earlier sign-ups saw; v2 is current).
    manifests = {}
    for d in FROZEN:
        manifest = read(d + "MANIFEST.txt")
        manifests[d] = manifest
        ok("status: frozen" in manifest, "%sMANIFEST.txt is not frozen" % d)
        entries = re.findall(r"^(\S+) sha256:([0-9a-f]{64})$", manifest, re.M)
        ok(len(entries) == 5, "%sMANIFEST lists %d files (expected 5)" % (d, len(entries)))
        for name, digest in entries:
            actual = hashlib.sha256(read(d + name, "rb")).hexdigest()
            ok(actual == digest, "%s%s sha256 %s does not match the manifest %s" % (d, name, actual, digest))
        print("3. frozen copy %s: %d files checked against MANIFEST.txt" % (d, len(entries)))
    ok(SCREEN_MARKUP_SHA256 in manifests[CURRENT], "the v2 manifest does not carry the screen markup hash")
    ok(read(preview_path, "rb") == read(CURRENT + "index.html", "rb"),
       "%s no longer matches the frozen copy %sindex.html" % (preview_path, CURRENT))
    for png in ("opt-in-375.png", "opt-in-1280.png"):
        ok(read("waitlist/text-preview/" + png, "rb") == read(CURRENT + png, "rb"),
           "waitlist/text-preview/%s differs from %s%s" % (png, CURRENT, png))

    # 4. One version.
    sub = read("functions/subscribe.js")
    form_version = re.findall(r'name="consent_version" value="([^"]+)"', home)
    sub_version = re.findall(r'export const CONSENT_VERSION = "([^"]+)"', sub)
    ok(form_version == [VERSION], "form consent_version %s (expected [%s])" % (form_version, VERSION))
    ok(sub_version == [VERSION], "subscribe.js CONSENT_VERSION %s (expected [%s])" % (sub_version, VERSION))
    ok("version: %s" % VERSION in manifests[CURRENT], "current MANIFEST version is not %s" % VERSION)
    ok("version: sms-consent-v1" in manifests["legal/sms/v1/"], "v1 MANIFEST no longer says sms-consent-v1")
    print("4. wording version: form %s, subscribe.js %s, manifest %s" % (form_version, sub_version, VERSION))

    # 5. Notices and the one edited sentence per waitlist page.
    mw = read("functions/_middleware.js")
    ok('"%s"' % NOTICE_ON in mw, "_middleware.js NOTICE_ON is not the allowed on-notice")
    ok(NOTICE_OFF.split(". Only")[0] in mw and "Only email sign-up is currently open." in mw,
       "_middleware.js NOTICE_OFF is not the allowed off-notice")
    for rel, off, on in SENTENCES:
        page = read(rel)
        n_off = page.count(NOTICE_OFF)
        n_on = page.count(NOTICE_ON) - n_off  # the on-notice is a prefix of the off-notice
        ok(n_off == 1 and n_on == 0, "%s carries %d off and %d on notices (expected the off notice once)" % (rel, n_off, n_on))
        ok(page.count(off) == 1, "%s carries the original sentence %d times (expected 1)" % (rel, page.count(off)))
        rest = off[len("When text sign-up opens, "):]
        ok(on == rest[0].upper() + rest[1:], "%s: the edited sentence is not exactly the approved edit" % rel)
        ok('"%s"' % off in mw and '"%s"' % on in mw, "_middleware.js does not carry %s's sentence pair" % rel)
        vis = hashlib.sha256(visible_text(page).encode("utf-8")).hexdigest()
        ok(vis == WAITLIST_OFF_TEXT_SHA256[rel], "%s visible text (switch off) changed: %s" % (rel, vis))
    print("5. waitlist notices and sentences checked")

    # 6. No third-party scripts; the provider is not named.
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for fn in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT)
            if not fn.endswith((".html", ".js", ".css", ".md", ".txt", ".py", ".toml", ".json")) and fn not in ("_headers", "_redirects"):
                continue
            body = read(rel)
            ok(not re.search("twi" + "lio", body, re.I), "%s names the messaging provider" % rel)
            if fn.endswith(".html"):
                for src in re.findall(r'<script[^>]*\ssrc="([^"]+)"', body):
                    ok(not re.match(r"(https?:)?//", src), "%s loads a third-party script %s" % (rel, src))
    print("6. provider name and third-party scripts checked")

    # 7. No visitor-readable file names the backend provider or its hostname.
    found = sorted(backend_named_files())
    for rel in found:
        ok(False, "%s names the backend provider or its hostname (visitors can reach it)" % rel)
    print("7. backend name: %d visitor-reachable files checked, %d name it" % (found_count[0], len(found)))

    # 8. Images that show a provider mark: only the map attribution, only on the listed image.
    rules = private_rules()
    for rel, (mark, digest) in sorted(PROVIDER_MARK_IMAGES.items()):
        ok(mark == MAP_ATTRIBUTION, "%s: only Apple's map attribution is allowed, not %r" % (rel, mark))
        ok(os.path.isfile(os.path.join(ROOT, rel)), "%s is listed as showing a provider mark but is missing" % rel)
        if os.path.isfile(os.path.join(ROOT, rel)):
            ok(reachable(rel, rules), "%s is listed but visitors cannot reach it" % rel)
            actual = hashlib.sha256(read(rel, "rb")).hexdigest()
            ok(actual == digest, "%s changed (sha256 %s): look at the new image, then update its hash"
               % (rel, actual))
    ok(len(PROVIDER_MARK_IMAGES) == 1, "only the Discover map screenshot may show a provider mark")
    print("8. provider marks in images: %d allowed (%s)" % (len(PROVIDER_MARK_IMAGES), MAP_ATTRIBUTION))

    # 9. Legal pages = Word text + Tim's edits, nothing else.
    source = os.environ.get("IDYLL_LEGAL_SOURCE", os.path.expanduser("~/Documents/Legal"))
    run = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "legal", "compare.py"), "--local",
                          "--source", source] + [a for f in LEGAL_FILLS for a in ("--fill", f)],
                         capture_output=True, text=True, timeout=120)
    result = (run.stdout.strip().splitlines() or ["no output"])[-1]
    ok(run.returncode == 0, "legal pages differ from the Word text plus the edits (run legal/compare.py --local): "
       + result + run.stderr[-300:])
    print("9. legal pages against the Word files: %s" % result)

    # 10. Icon links on every served page except the frozen items.
    rules = private_rules()
    pages = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for fn in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fn), ROOT)
            if fn.endswith(".html") and reachable(rel, rules) and not rel.startswith(ICON_FROZEN):
                pages.append(rel)
    icon_rel = re.compile(r'<link\b[^>]*\brel="[^"]*(icon|manifest)[^"]*"[^>]*>', re.I)
    for rel in sorted(pages):
        found = [m.group(0) for m in icon_rel.finditer(read(rel))]
        ok(sorted(found) == sorted(ICON_LINKS), "%s icon links are %s, not the current set" % (rel, found or "missing"))
    build = read("legal/build.py")
    ok(build.count(ICON_LINKS[0]) == 2 and build.count(ICON_LINKS[1]) == 2,
       "legal/build.py's page templates do not both carry the current icon links")
    print("10. icon links: %d pages carry the current set (frozen items not checked)" % len(pages))

    if failures:
        print("FAILED")
        for f in failures:
            print("  - " + f)
        sys.exit(1)
    print("ALL CHECKS PASS")


if __name__ == "__main__":
    main()
