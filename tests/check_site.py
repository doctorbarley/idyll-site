"""Text sign-up drift check. Exits 1 on any failure.

    python3 -I ~/Documents/idyll-site/tests/check_site.py

  1. Switch off: the home page's visible text equals today's home page
     (tests/fixtures/index_main_b637822.html.txt, a byte copy of index.html at main@b637822).
     Template contents, scripts, styles and comments are not visible text.
  2. The consent box on the home page (inside its template) is the preview's markup, character
     for character; its visible text is 558 characters with sha256 d840254d...7448; it equals
     legal/sms/v1/consent.txt; the consent box is unchecked.
  3. legal/sms/v1/ matches its MANIFEST.txt, and the preview page (while it exists) is still the
     frozen copy.
  4. One wording version everywhere: the form's hidden field, functions/subscribe.js and the
     manifest all say sms-consent-v1.
  5. The waitlist pages carry exactly one of the two allowed notices (static files: the "off"
     notice), and functions/_middleware.js uses the same two sentences.
  6. No page loads a third-party script, and no site file names the messaging provider.
  7. No visitor-reachable file names the backend provider or its hostname. Reachable: every
     repo file except .git/, functions/ and what functions/[[path]].js answers 404 for.
"""
import hashlib
import html.parser
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONSENT_SHA256 = "d840254dfd2cdc39aaf7f2e0891e5b6b4bb855d0962dee9cd210263765407448"
CONSENT_MARKUP_SHA256 = "885d6634efda6d7ba6c96b20190421b8d40e759f1a769c8ac236d82340a71b5f"
VERSION = "sms-consent-v1"
# Typed here from the brief, not imported from the middleware.
NOTICE_OFF = ("Idyll has not launched. This page applies to the joinidyll.com waitlist. "
              "Only email sign-up is currently open.")
NOTICE_ON = "Idyll has not launched. This page applies to the joinidyll.com waitlist."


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

    # 2. Consent box.
    span = r'<label class="sms text-only"><input type="checkbox" name="sms_consent" value="yes"> <span id="sms-consent-text">(.*?)</span></label>'
    home_m = re.findall(span, home, re.S)
    preview_path = "waitlist/text-preview/index.html"
    frozen = read("legal/sms/v1/index.html")
    frozen_m = re.findall(span, frozen, re.S)
    ok(len(home_m) == 1, "home page: consent box found %d times (expected 1)" % len(home_m))
    ok(len(frozen_m) == 1, "legal/sms/v1/index.html: consent box found %d times (expected 1)" % len(frozen_m))
    if home_m and frozen_m:
        markup = home_m[0]
        text = strip_tags(markup)
        text_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        markup_sha = hashlib.sha256(markup.encode("utf-8")).hexdigest()
        print("2. consent box: %d characters, text sha256 %s, markup sha256 %s" % (len(text), text_sha, markup_sha))
        ok(markup == frozen_m[0], "home consent box markup differs from the frozen preview")
        ok(len(text) == 558, "consent text is %d characters (expected 558)" % len(text))
        ok(text_sha == CONSENT_SHA256, "consent text sha256 %s (expected %s)" % (text_sha, CONSENT_SHA256))
        ok(markup_sha == CONSENT_MARKUP_SHA256, "consent markup sha256 %s (expected %s)" % (markup_sha, CONSENT_MARKUP_SHA256))
        ok(text == read("legal/sms/v1/consent.txt"), "consent text differs from legal/sms/v1/consent.txt")
    ok(not re.search(r'name="sms_consent"[^>]*\bchecked\b', home), "home page: consent box is pre-checked")
    ok(not re.search(r'name="age18"[^>]*\bchecked\b', home), "home page: 18+ box is pre-checked")

    # 3. Frozen copy.
    manifest = read("legal/sms/v1/MANIFEST.txt")
    ok("status: frozen" in manifest, "legal/sms/v1/MANIFEST.txt is not frozen")
    entries = re.findall(r"^(\S+) sha256:([0-9a-f]{64})$", manifest, re.M)
    ok(len(entries) == 5, "MANIFEST lists %d files (expected 5)" % len(entries))
    for name, digest in entries:
        actual = hashlib.sha256(read("legal/sms/v1/" + name, "rb")).hexdigest()
        ok(actual == digest, "legal/sms/v1/%s sha256 %s does not match the manifest %s" % (name, actual, digest))
    if os.path.exists(os.path.join(ROOT, preview_path)):
        ok(read(preview_path, "rb") == read("legal/sms/v1/index.html", "rb"),
           "%s no longer matches the frozen copy legal/sms/v1/index.html" % preview_path)
    print("3. frozen copy: %d files checked against MANIFEST.txt" % len(entries))

    # 4. One version.
    sub = read("functions/subscribe.js")
    form_version = re.findall(r'name="consent_version" value="([^"]+)"', home)
    sub_version = re.findall(r'export const CONSENT_VERSION = "([^"]+)"', sub)
    ok(form_version == [VERSION], "form consent_version %s (expected [%s])" % (form_version, VERSION))
    ok(sub_version == [VERSION], "subscribe.js CONSENT_VERSION %s (expected [%s])" % (sub_version, VERSION))
    ok("version: %s" % VERSION in manifest, "MANIFEST version is not %s" % VERSION)
    print("4. wording version: form %s, subscribe.js %s, manifest %s" % (form_version, sub_version, VERSION))

    # 5. Notices.
    mw = read("functions/_middleware.js")
    ok('"%s"' % NOTICE_ON in mw, "_middleware.js NOTICE_ON is not the allowed on-notice")
    ok(NOTICE_OFF.split(". Only")[0] in mw and "Only email sign-up is currently open." in mw,
       "_middleware.js NOTICE_OFF is not the allowed off-notice")
    for rel in ("waitlist/terms/index.html", "waitlist/privacy/index.html"):
        page = read(rel)
        n_off = page.count(NOTICE_OFF)
        n_on = page.count(NOTICE_ON) - n_off  # the on-notice is a prefix of the off-notice
        ok(n_off + n_on == 1, "%s carries %d off and %d on notices (expected one of either)" % (rel, n_off, n_on))
    print("5. waitlist notices checked")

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

    if failures:
        print("FAILED")
        for f in failures:
            print("  - " + f)
        sys.exit(1)
    print("ALL CHECKS PASS")


if __name__ == "__main__":
    main()
