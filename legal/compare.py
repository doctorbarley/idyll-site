"""Proof that a published legal page carries exactly the attorney's text.

Fetches each page over HTTP (a local static server or a preview), takes
the text between the legal:start / legal:end markers, and compares it
line by line with the text of the Word file. Then compares bold phrases,
links, heading order and table cell counts. Word text is read here with
its own small parser, separate from legal/build.py.

    python3 -I -m http.server 8765 --directory ~/Documents/idyll-site &
    python3 -I legal/compare.py --base http://localhost:8765

At publish, pass the dates so the filled lines are expected:
    python3 -I legal/compare.py --base ... \
        --fill "[publication date]=December 10, 2026" \
        --fill "[insert date when published]=December 10, 2026"

Waitlist pages (/waitlist/terms, /waitlist/privacy): proves each page's
text is the Word text plus exactly the one notice, and nothing else. The
legal-marker text must equal the Word text; the whole text of <main> must
equal the notice followed by the Word text. No link changes are expected
on these pages. One approved edit (attorney email, 2026-12-21): while text
sign-up is open (the "on" notice is served), one sentence in each body
loses "When text sign-up opens, " and its next word is capitalised; the
Word text is expected with exactly that edit, and nothing else changes.
With the "off" notice the Word text is expected unchanged.
    python3 -I legal/compare.py --target waitlist --base http://localhost:8765

Exits 1 if any comparison differs.
"""
import argparse
import difflib
import html.parser
import os
import re
import sys
import urllib.request
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

PAGES = [
    ("/terms/", "01_Idyll_Terms_of_Service.docx"),
    ("/terms/1.0/", "01_Idyll_Terms_of_Service.docx"),
    ("/privacy/", "02_Idyll_Privacy_Policy.docx"),
    ("/safety/", "03_Idyll_Safety.docx"),
]

# Approved link changes (none alter a word). Applied to the Word side so
# the comparison expects them.
LINKIFIED = {
    "joinidyll.com/safety": "/safety",
    "joinidyll.com/terms": "/terms",
    "reportaproblem.apple.com": "https://reportaproblem.apple.com/",
}

# Tim's instructed edits (Jan 1, 2027), typed here from his brief, not
# imported from legal/edits.py, so a slip in one shows up against the
# other. Applied to the Word side; each target must be found exactly
# once. (docx, kind, target, new text). Kinds: "replace" a sentence;
# "insert" new text and a space before an anchor; "section" replaces
# every line between a numbered heading and the next heading with the
# given paragraphs.
TERMS_DOCX, PRIVACY_DOCX = "01_Idyll_Terms_of_Service.docx", "02_Idyll_Privacy_Policy.docx"
EDITS = [
    (TERMS_DOCX, "replace",
     "If you separately opt in on joinidyll.com, Idyll Social LLC may send one automated NYC launch "
     "announcement and up to two reminders to the mobile number you provide.",
     "If you separately opt in on joinidyll.com, Idyll Social LLC may send up to three automated texts to "
     "the mobile number you provide: one sign-up confirmation, one NYC launch announcement and at most one "
     "reminder to download Idyll."),
    (TERMS_DOCX, "section", "4. How the Service works", [
        "At the NYC launch, New York and New Jersey residents can sign up when their device is within 80 km "
        "(about 50 miles) of lower Manhattan. After joining, members can use Idyll while traveling. All date "
        "spots must be at public venues in New York City's five boroughs. These rules also apply to Idyll+.",
        "A host posts a venue, category and short description. The spot appears in discovery for up to 72 "
        "hours. At its pending-request limit, it is hidden until the host responds. Requests remain pending "
        "until the host responds or the spot expires. Accepting a request closes the spot to further requests.",
        "Members initially see a limited profile preview. A reveal displays the host's full profile. Reveals "
        "are limited and refill over time. Sending a join request lets the host see the requester's full "
        "profile. Acceptance lets both members see each other's full profiles and opens private chat. "
        "Section 2's age requirements apply. We may access reported messages as described in the Privacy "
        "Policy and make disclosures required or permitted by law.",
        "Discovery uses rounded device location, member preferences and the selected venue radius. That "
        "radius controls which venues you browse. Other members see venue locations and approximate "
        "distances. Your precise device location is not displayed.",
        "Service areas may change. If you permanently move outside all areas we serve, email "
        "support@joinidyll.com to end Idyll+. We will arrange a prorated refund for unused paid time from "
        "the date you notify us and help stop future charges. We may change features subject to Sections 6 "
        "and 16. We do not guarantee a meeting or any member's attendance, conduct or identity.",
    ]),
    (TERMS_DOCX, "insert", "We retain covered material",
     "For Idyll+, we destroy this material and delete all electronic copies no later than 30 days after the "
     "contract or the services under it end, whichever comes first, subject to the legally required "
     "retention described below."),
    (PRIVACY_DOCX, "replace",
     "What we send: one automated text when Idyll is available in New York City and up to two automated "
     "reminders about getting the app (three campaign texts maximum).",
     "If you opt in to NYC waitlist texts, we use your mobile number to send one automated sign-up "
     "confirmation, one automated NYC launch announcement and at most one automated download reminder."),
    # Dec 17 passage B10, Tim's decisions (Jan 1, 2027).
    (TERMS_DOCX, "replace", "Your precise device location is not displayed.",
     "Your precise device location is not displayed. After joining, you can turn off location in iOS "
     "Settings and still use Idyll. Discover then shows date spots near Midtown Manhattan by default."),
    (PRIVACY_DOCX, "replace",
     "turn off location access in iOS Settings; discovery will stop working but your account remains.",
     "After joining, you can turn off location in iOS Settings and still use Idyll. Discover then shows "
     "date spots near Midtown Manhattan by default."),
    (PRIVACY_DOCX, "replace", "Yes, for discovery",
     "Used to check the sign-up area. Optional for discovery after sign-up."),
]


def apply_edits(docx, word):
    """The Word model with Tim's edits applied. Returns (model, notes, ok)."""
    lines = list(word["lines"])
    bold_at, links_at = list(word["bold_at"]), list(word["links_at"])
    notes, ok = [], True
    for doc, kind, target, new in (e for e in EDITS if e[0] == docx):
        if kind in ("replace", "insert"):
            found = sum(l.count(target) for l in lines)
            repl = new if kind == "replace" else new + " " + target
            lines = [l.replace(target, repl) for l in lines]
            notes.append("%s %r: found %d time(s) (expected 1)" % (kind, target[:48] + "...", found))
            ok &= found == 1
        else:
            starts = [i for i, l in enumerate(lines) if l == target and l in word["headings"]]
            notes.append("section %r: heading found %d time(s) (expected 1)" % (target, len(starts)))
            if len(starts) != 1:
                ok = False
                continue
            a = starts[0] + 1
            b = next((i for i in range(a, len(lines)) if lines[i] in word["headings"]), len(lines))
            notes.append("  %d Word lines replaced by %d paragraphs; %d bold phrase(s) and %d link(s) in them go"
                         % (b - a, len(new), sum(a <= i < b for i, _ in bold_at),
                            sum(a <= i < b for i, _ in links_at)))
            shift = len(new) - (b - a)
            move = lambda pairs: [(i if i < a else i + shift, x) for i, x in pairs if not a <= i < b]
            bold_at, links_at = move(bold_at), move(links_at)
            lines = lines[:a] + list(new) + lines[b:]
    out = dict(word)
    out.update(lines=lines, bold=[x for _, x in bold_at], links=sorted(x for _, x in links_at))
    return out, notes, ok


WAITLIST_PAGES = [
    ("/waitlist/terms/", "Idyll_NYC_Waitlist_Terms.docx"),
    ("/waitlist/privacy/", "Idyll_NYC_Waitlist_Privacy_Policy.docx"),
]

# The one notice allowed on a waitlist page besides the Word text: the
# "off" notice (static files, text sign-up closed) or the "on" notice
# (served by functions/_middleware.js while TEXT_SIGNUP_OPEN is "true";
# approved by the attorney, email 2026-12-21). Typed here from the brief,
# not imported from build.py or the middleware.
WAITLIST_NOTICE = ("Idyll has not launched. This page applies to the joinidyll.com waitlist. "
                   "Only email sign-up is currently open.")
WAITLIST_NOTICE_TEXT_OPEN = "Idyll has not launched. This page applies to the joinidyll.com waitlist."
WAITLIST_NOTICES = (WAITLIST_NOTICE, WAITLIST_NOTICE_TEXT_OPEN)

# The approved edit (attorney email, 2026-12-21), shown only with the "on"
# notice: (page, original sentence, sentence while text sign-up is open).
# Remove "When text sign-up opens, " and capitalise the next word; nothing
# else in his text changes and the effective date stays.
WAITLIST_OPEN_EDITS = {
    "/waitlist/terms/": (
        "When text sign-up opens, New York residents can choose the Text option, enter their own "
        "U.S. mobile number, check the separate SMS consent box and submit the form.",
        "New York residents can choose the Text option, enter their own U.S. mobile number, check "
        "the separate SMS consent box and submit the form."),
    "/waitlist/privacy/": (
        "When text sign-up opens, only New York residents can opt in.",
        "Only New York residents can opt in."),
}


def open_edit(lines, path):
    """The Word lines with the approved edit applied, and how many lines it changed."""
    off, on = (norm(x) for x in WAITLIST_OPEN_EDITS[path])
    out, changed = [], 0
    for l in lines:
        if off in l:
            changed += l.count(off)
            l = l.replace(off, on)
        out.append(l)
    return out, changed

BOLD_STYLES = {"Title", "Heading1", "Tablelabel", "Tableheader", "Requirednotice"}
NOTICE_STYLES = {"Requirednotice"}


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


# ----------------------------------------------------------------- Word side

def word_model(path, approved=True):
    z = zipfile.ZipFile(path)
    doc = ET.fromstring(z.read("word/document.xml"))
    targets = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("word/_rels/document.xml.rels"))}
    numbering = ET.fromstring(z.read("word/numbering.xml"))
    abstract = {a.get(W + "abstractNumId"): a for a in numbering.findall(W + "abstractNum")}
    fmt = {}
    for n in numbering.findall(W + "num"):
        lvl = abstract[n.find(W + "abstractNumId").get(W + "val")].find(W + "lvl")
        fmt[n.get(W + "numId")] = (lvl.find(W + "numFmt").get(W + "val"), lvl.find(W + "lvlText").get(W + "val"))

    lines, bold, links, headings, tables = [], [], [], [], []
    bold_at, links_at = [], []
    counters = {}

    def runs(p):
        # (text, bold, href) per run, in order.
        out = []
        for el in p:
            if el.tag == W + "r":
                out.append((el, None))
            elif el.tag == W + "hyperlink":
                for r in el.iter(W + "r"):
                    out.append((r, targets.get(el.get(R + "id"))))
        res = []
        for r, href in out:
            t = "".join((e.text or "") if e.tag == W + "t" else
                        ("\t" if e.tag == W + "tab" else ("\n" if e.tag in (W + "br", W + "cr") else ""))
                        for e in r)
            rpr = r.find(W + "rPr")
            b = rpr.find(W + "b") if rpr is not None else None
            res.append((t, b is not None and b.get(W + "val") not in ("0", "false"), href))
        return res

    def style_of(p):
        ppr = p.find(W + "pPr")
        if ppr is None:
            return "", None
        ps = ppr.find(W + "pStyle")
        num = ppr.find(W + "numPr/" + W + "numId")
        return (ps.get(W + "val") if ps is not None else ""), (num.get(W + "val") if num is not None else None)

    def collect(p):
        style, num = style_of(p)
        rs = runs(p)
        text = "".join(t for t, _, _ in rs)
        if not text.strip():
            return None
        idx = len(lines)
        nb, nl = len(bold), len(links)
        line = collect_marks(style, num, rs, text)
        bold_at.extend([idx] * (len(bold) - nb))
        links_at.extend([idx] * (len(links) - nl))
        return line

    def collect_marks(style, num, rs, text):
        # Bold phrases: runs bold in their own right (not by paragraph
        # style); a notice paragraph counts as one bold phrase.
        if style in NOTICE_STYLES:
            bold.append(norm(text))
        elif style not in BOLD_STYLES:
            cur = ""
            for t, b, _ in rs:
                if b:
                    cur += t
                elif cur:
                    if cur.strip():
                        bold.append(norm(cur))
                    cur = ""
            if cur.strip():
                bold.append(norm(cur))
        # Links: adjacent pieces with the same address are one link.
        cur_t, cur_h = "", None
        for t, _, h in rs + [("", False, "__end__")]:
            if h and h == cur_h:
                cur_t += t
            elif h is None and cur_h and not t.strip() and t:
                cur_t += t  # whitespace between two parts of one link
            else:
                if cur_h and cur_h != "__end__":
                    links.append((norm(cur_t), cur_h))
                cur_t, cur_h = t, h
        for needle, href in (LINKIFIED.items() if approved else ()):
            for _ in range(text.count(needle)):
                links.append((needle, href))
        if style == "Heading1":
            label = text
            if num and fmt.get(num, ("",))[0] == "decimal":
                counters[num] = counters.get(num, 0) + 1
                label = "%s %s" % (fmt[num][1].replace("%1", str(counters[num])), text)
            headings.append(norm(label))
            return norm(label)
        return norm(text)

    for el in doc.find(W + "body"):
        if el.tag == W + "p":
            line = collect(el)
            if line:
                lines.append(line)
        elif el.tag == W + "tbl":
            shape = []
            for tr in el.findall(W + "tr"):
                tcs = tr.findall(W + "tc")
                shape.append(len(tcs))
                for tc in tcs:
                    for p in tc.findall(W + "p"):
                        line = collect(p)
                        if line:
                            lines.append(line)
            tables.append(shape)
    # Approved: a full stop at the end of an email link's text sits outside it.
    if approved:
        links = [(t[:-1], h) if h.startswith("mailto:") and t.endswith(".") else (t, h) for t, h in links]
    return {"lines": lines, "bold": bold, "links": sorted(links), "headings": headings, "tables": tables,
            "bold_at": list(zip(bold_at, bold)), "links_at": list(zip(links_at, links))}


# ----------------------------------------------------------------- page side

BLOCK = {"h1", "h2", "h3", "p", "li", "th", "td"}


class LegalText(html.parser.HTMLParser):
    """scope "markers": text between legal:start / legal:end.
    scope "main": every piece of text inside <main>."""

    def __init__(self, scope="markers"):
        super().__init__(convert_charrefs=True)
        self.scope = scope
        self.inside = False
        self.lines, self.bold, self.links, self.headings, self.tables = [], [], [], [], []
        self.buf = None
        self.tag_stack = []
        self.strong = None
        self.link = None
        self.row = None

    def handle_comment(self, data):
        if self.scope != "markers":
            return
        if data.strip() == "legal:start":
            self.inside = True
        elif data.strip() == "legal:end":
            self.inside = False

    def handle_starttag(self, tag, attrs):
        if self.scope == "main" and tag == "main":
            self.inside = True
            return
        if not self.inside:
            return
        a = dict(attrs)
        if tag in BLOCK and self.buf is None:
            self.buf, self.block = "", tag
        if tag == "br" and self.buf is not None:
            self.buf += "\n"
        if tag == "strong":
            self.strong = ""
        if tag == "a":
            self.link = ["", a.get("href")]
        if tag == "table":
            self.tables.append([])
        if tag == "tr":
            self.row = 0
        if tag in ("td", "th"):
            self.row += 1

    def handle_endtag(self, tag):
        if self.scope == "main" and tag == "main":
            self.inside = False
            return
        if not self.inside:
            return
        if tag == "strong" and self.strong is not None:
            self.bold.append(norm(self.strong))
            self.strong = None
        if tag == "a" and self.link:
            self.links.append((norm(self.link[0]), self.link[1]))
            self.link = None
        if tag == "tr":
            self.tables[-1].append(self.row)
        if self.buf is not None and tag == self.block:
            text = norm(self.buf)
            if text:
                self.lines.append(text)
                if tag == "h2":
                    self.headings.append(text)
            self.buf = None

    def handle_data(self, data):
        if not self.inside:
            return
        if self.buf is None and data.strip():
            # Text outside any block element would escape the line
            # comparison; record it so it shows up as a difference.
            self.lines.append("[loose text] " + norm(data))
        if self.buf is not None:
            self.buf += data
        if self.strong is not None:
            self.strong += data
        if self.link:
            self.link[0] += data


def page_model(url, scope="markers"):
    if url.startswith("file:"):
        with open(url[len("file:"):], encoding="utf-8") as f:
            body = f.read()
    else:
        with urllib.request.urlopen(url) as r:
            body = r.read().decode("utf-8")
    p = LegalText(scope)
    p.feed(body)
    return {"lines": p.lines, "bold": p.bold, "links": sorted(p.links), "headings": p.headings, "tables": p.tables}


# --------------------------------------------------------------------- main

def report(name, a, b, label):
    diff = list(difflib.unified_diff(a, b, "word:" + name, "page:" + name, lineterm="", n=1))
    print("  %s: %s" % (label, "match" if not diff else "DIFFERS"))
    for line in diff:
        print("    " + line)
    return not diff


def words(lines):
    return sum(len(l.split()) for l in lines)


def waitlist(args):
    ok = True
    for path, docx in WAITLIST_PAGES:
        url = args.base.rstrip("/") + path + ("index.html" if args.base.startswith("file:") else "")
        word = word_model(os.path.join(args.source, docx), approved=False)
        legal = page_model(url, "markers")
        whole = page_model(url, "main")
        # Either allowed notice; the page's first line says which one is served.
        first = whole["lines"][0] if whole["lines"] else ""
        notice = next((norm(n) for n in WAITLIST_NOTICES if norm(n) == first), norm(WAITLIST_NOTICE))
        is_open = notice == norm(WAITLIST_NOTICE_TEXT_OPEN)
        print("%s (%s)" % (path, docx))
        print("  notice: %s" % ("text sign-up open" if is_open else "email only"))
        edited, changed = open_edit(word["lines"], path)
        print("  approved edit: original sentence found %d time(s) in the Word text (expected 1); %s"
              % (changed, "applied (text sign-up open)" if is_open else "not applied (email only)"))
        ok &= changed == 1
        if is_open:
            word["lines"] = edited
        expected = [notice] + word["lines"]
        print("  words: Word file %d; notice %d; page legal text %d; page <main> text %d (expected %d)"
              % (words(word["lines"]), len(notice.split()), words(legal["lines"]), words(whole["lines"]),
                 words(expected)))
        print("  lines: Word file %d; page <main> %d (expected %d)"
              % (len(word["lines"]), len(whole["lines"]), len(expected)))
        ok &= report(path, word["lines"], legal["lines"], "legal-marker text = Word text")
        ok &= report(path, expected, whole["lines"], "<main> text = notice + Word text, nothing else")
        in_legal = any(norm(n) in l for n in WAITLIST_NOTICES for l in legal["lines"])
        print("  notice outside the legal text: %s" % ("no, DIFFERS" if in_legal else "yes"))
        ok &= not in_legal
        ok &= report(path, word["bold"], whole["bold"], "bold phrases (%d)" % len(word["bold"]))
        ok &= report(path, ["%s -> %s" % l for l in word["links"]], ["%s -> %s" % l for l in whole["links"]],
                     "links (%d)" % len(word["links"]))
        ok &= report(path, word["headings"], whole["headings"], "heading order (%d)" % len(word["headings"]))
    print("RESULT:", "all match" if ok else "DIFFERENCES FOUND")
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8765")
    ap.add_argument("--source", default=os.path.expanduser("~/Documents/Legal"))
    ap.add_argument("--fill", action="append", default=[], help="placeholder=value expected on the page")
    ap.add_argument("--target", choices=("full", "waitlist"), default="full")
    ap.add_argument("--local", action="store_true",
                    help="read the built pages from this repo instead of --base (no server needed)")
    args = ap.parse_args()
    if args.local:
        args.base = "file:" + os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not os.path.isdir(args.source):
        print("Word files not found in %s (pass --source)" % args.source)
        sys.exit(1)
    if args.target == "waitlist":
        waitlist(args)
    fills = [f.split("=", 1) for f in args.fill]

    ok = True
    for path, docx in PAGES:
        word = word_model(os.path.join(args.source, docx))
        word, notes, edits_ok = apply_edits(docx, word)
        ok &= edits_ok
        for k in ("lines",):
            word[k] = [l for l in word[k]]
            for ph, val in fills:
                word[k] = [l.replace(ph, val) for l in word[k]]
        page = page_model(args.base.rstrip("/") + path + ("index.html" if args.base.startswith("file:") else ""))
        wc_word = sum(len(l.split()) for l in word["lines"])
        wc_page = sum(len(l.split()) for l in page["lines"])
        print("%s (%s): words word+edits=%d page=%d" % (path, docx, wc_word, wc_page))
        for n in notes:
            print("  edit " + n)
        ok &= report(path, word["lines"], page["lines"], "text")
        ok &= report(path, word["bold"], page["bold"], "bold phrases (%d)" % len(word["bold"]))
        ok &= report(path, ["%s -> %s" % l for l in word["links"]], ["%s -> %s" % l for l in page["links"]],
                     "links (%d)" % len(word["links"]))
        ok &= report(path, word["headings"], page["headings"], "heading order (%d)" % len(word["headings"]))
        ok &= report(path, [str(t) for t in word["tables"]], [str(t) for t in page["tables"]],
                     "table cell counts (%d tables)" % len(word["tables"]))
    print("RESULT:", "all match" if ok else "DIFFERENCES FOUND")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
