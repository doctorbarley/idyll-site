"""Builds /terms, /terms/1.0, /privacy and /safety from the attorney's
Word files. The words come straight out of the .docx XML; nothing is
retyped. Standard library only.

Draft build (placeholders kept, pages carry robots noindex):
    python3 -I legal/build.py

Publish build (fills both dates, drops noindex, freezes the archive):
    python3 -I legal/build.py --publish \
        --terms-date "December 10, 2026" --privacy-date "December 10, 2026"
Add --keep-noindex to publish but keep robots noindex (the Jan 1, 2027
publication, by Tim's decision).

Waitlist build (only /waitlist/terms and /waitlist/privacy, from the
attorney's two waitlist Word files; no noindex, no link changes):
    python3 -I legal/build.py --target waitlist

Source folder defaults to ~/Documents/Legal; override with --source.

The only changes made to the documents' content are the approved ones,
none of which alter a word:
  - two adjacent links to the same address (the FTC link) become one;
  - a full stop at the end of an email link's text moves outside it;
  - the plain addresses joinidyll.com/safety, joinidyll.com/terms and
    reportaproblem.apple.com become links.
The only changes to the words are Tim's instructed edits in
legal/edits.py (Jan 1, 2027); each target must be found exactly once or
the build stops.
Word's page header and footer are not used.
The waitlist target makes none of those changes: every word, bold run and
link is kept exactly as in the Word file.
"""
import argparse
import hashlib
import html
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from edits import EDITS  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DOCS = {
    "terms": "01_Idyll_Terms_of_Service.docx",
    "privacy": "02_Idyll_Privacy_Policy.docx",
    "safety": "03_Idyll_Safety.docx",
}

PLACEHOLDERS = {
    "terms": "[publication date]",
    "privacy": "[insert date when published]",
}

# Plain addresses in the text that become links (approved).
LINKIFY = [
    ("joinidyll.com/safety", "/safety"),
    ("joinidyll.com/terms", "/terms"),
    ("reportaproblem.apple.com", "https://reportaproblem.apple.com/"),
]

WAITLIST_DOCS = {
    "terms": "Idyll_NYC_Waitlist_Terms.docx",
    "privacy": "Idyll_NYC_Waitlist_Privacy_Policy.docx",
}

# Shown above each waitlist document, outside the legal markers: it is
# not part of the attorney's text.
WAITLIST_NOTICE = ("Idyll has not launched. This page applies to the joinidyll.com waitlist. "
                   "Only email sign-up is currently open.")

TERMS_VERSION = "1.0"
LEGAL_START = "<!-- legal:start -->"
LEGAL_END = "<!-- legal:end -->"

# Paragraph styles whose whole text Word shows in bold.
BOLD_STYLES = {"Title", "Heading1", "Tablelabel", "Tableheader", "Requirednotice"}


# ---------------------------------------------------------------- docx model

def load_docx(path):
    z = zipfile.ZipFile(path)
    doc = ET.fromstring(z.read("word/document.xml"))
    rels = ET.fromstring(z.read("word/_rels/document.xml.rels"))
    targets = {r.get("Id"): r.get("Target") for r in rels}
    numbering = ET.fromstring(z.read("word/numbering.xml"))
    abstract = {a.get(W + "abstractNumId"): a for a in numbering.findall(W + "abstractNum")}
    num_fmt = {}
    for n in numbering.findall(W + "num"):
        a = abstract[n.find(W + "abstractNumId").get(W + "val")]
        lvl = a.find(W + "lvl")
        num_fmt[n.get(W + "numId")] = (lvl.find(W + "numFmt").get(W + "val"),
                                       lvl.find(W + "lvlText").get(W + "val"))
    return doc, targets, num_fmt


def run_text(run):
    out = ""
    for el in run:
        if el.tag == W + "t":
            out += el.text or ""
        elif el.tag == W + "tab":
            out += "\t"
        elif el.tag in (W + "br", W + "cr"):
            out += "\n"
        elif el.tag == W + "noBreakHyphen":
            out += "‑"
    return out


def run_bold(run):
    rpr = run.find(W + "rPr")
    if rpr is None:
        return None
    b = rpr.find(W + "b")
    if b is None:
        return None
    return b.get(W + "val") not in ("0", "false")


def para_style(p):
    ppr = p.find(W + "pPr")
    style, num = "", None
    if ppr is not None:
        ps = ppr.find(W + "pStyle")
        if ps is not None:
            style = ps.get(W + "val")
        np_ = ppr.find(W + "numPr")
        if np_ is not None and np_.find(W + "numId") is not None:
            num = np_.find(W + "numId").get(W + "val")
    return style, num


def segments(p, targets):
    """Inline content of a paragraph as [(text, bold, href)], with
    adjacent same-format pieces merged."""
    style, _ = para_style(p)
    style_bold = style in BOLD_STYLES
    segs = []

    def add(run, href):
        t = run_text(run)
        if not t:
            return
        b = run_bold(run)
        segs.append((t, style_bold if b is None else b, href))

    for el in p:
        if el.tag == W + "r":
            add(el, None)
        elif el.tag == W + "hyperlink":
            href = targets.get(el.get(R + "id")) or ("#" + (el.get(W + "anchor") or ""))
            for r in el.iter(W + "r"):
                add(r, href)
        elif el.tag in (W + "ins", W + "smartTag", W + "sdt", W + "customXml"):
            for r in el.iter(W + "r"):
                add(r, None)
    return merge(segs)


def merge(segs):
    out = []
    for t, b, h in segs:
        if out and out[-1][1] == b and out[-1][2] == h:
            out[-1] = (out[-1][0] + t, b, h)
        else:
            out.append((t, b, h))
    return out


def approved_link_changes(segs):
    # 1. Link, whitespace, link to the same address: one link (FTC).
    changed = True
    while changed:
        changed = False
        for i in range(len(segs) - 2):
            a, mid, c = segs[i], segs[i + 1], segs[i + 2]
            if a[2] and a[2] == c[2] and mid[2] is None and mid[0].strip() == "" and a[1] == c[1]:
                segs[i:i + 3] = [(a[0] + mid[0] + c[0], a[1], a[2])]
                changed = True
                break
    # 2. Full stop at the end of an email link's text moves outside it.
    out = []
    for t, b, h in segs:
        if h and h.startswith("mailto:") and t.endswith(".") and len(t) > 1:
            out.append((t[:-1], b, h))
            out.append((".", b, None))
        else:
            out.append((t, b, h))
    segs = merge(out)
    # 3. Plain addresses become links.
    for needle, href in LINKIFY:
        out = []
        for t, b, h in segs:
            if h is not None or needle not in t:
                out.append((t, b, h))
                continue
            parts = t.split(needle)
            for k, part in enumerate(parts):
                if part:
                    out.append((part, b, None))
                if k < len(parts) - 1:
                    out.append((needle, b, href))
        segs = out
    return segs


def render_inline(segs):
    html_out = ""
    for t, b, h in segs:
        piece = html.escape(t, quote=False).replace("\n", "<br>")
        if b:
            piece = "<strong>%s</strong>" % piece
        if h:
            piece = '<a href="%s">%s</a>' % (html.escape(h), piece)
        html_out += piece
    return html_out


def plain(segs):
    return "".join(t for t, _, _ in segs)


# ------------------------------------------------------------ document parse

def parse(path, approved_changes=True):
    """Returns (title, detail, blocks). Blocks are dicts in order:
    heading / para / bullets / notice / table. approved_changes=False
    keeps every link exactly as in the Word file (waitlist target)."""
    fix = approved_link_changes if approved_changes else (lambda segs: segs)
    doc, targets, num_fmt = load_docx(path)
    body = doc.find(W + "body")
    title, detail, blocks = None, None, []
    counters = {}
    for el in body:
        if el.tag == W + "p":
            style, num = para_style(el)
            segs = segments(el, targets)
            if not plain(segs).strip():
                continue
            segs = fix(segs)
            if style == "Title":
                title = plain(segs)
            elif style in ("Documentdetail", "Effectivedate"):
                detail = plain(segs)
            elif style == "Heading1":
                number = None
                if num and num_fmt.get(num, ("",))[0] == "decimal":
                    counters[num] = counters.get(num, 0) + 1
                    number = num_fmt[num][1].replace("%1", str(counters[num]))
                blocks.append({"kind": "heading", "number": number, "text": plain(segs)})
            elif style == "Requirednotice":
                blocks.append({"kind": "notice", "segs": segs})
            elif num and num_fmt.get(num, ("",))[0] == "bullet":
                if blocks and blocks[-1]["kind"] == "bullets":
                    blocks[-1]["items"].append(segs)
                else:
                    blocks.append({"kind": "bullets", "items": [segs]})
            else:
                blocks.append({"kind": "para", "segs": segs})
        elif el.tag == W + "tbl":
            rows = []
            for tr in el.findall(W + "tr"):
                trpr = tr.find(W + "trPr")
                is_head = trpr is not None and trpr.find(W + "tblHeader") is not None
                cells = []
                for tc in tr.findall(W + "tc"):
                    paras = []
                    style = ""
                    for p in tc.findall(W + "p"):
                        s, _ = para_style(p)
                        style = style or s
                        segs = fix(segments(p, targets))
                        if plain(segs).strip():
                            paras.append(segs)
                    cells.append({"style": style, "paras": paras})
                rows.append({"head": is_head, "cells": cells})
            blocks.append({"kind": "table", "rows": rows})
    return title, detail, blocks


# ------------------------------------------------------------ Tim's edits

def seg_lists(blocks):
    """Every inline run list in the document, in order."""
    for b in blocks:
        if b["kind"] in ("para", "notice"):
            yield b["segs"]
        elif b["kind"] == "bullets":
            yield from b["items"]
        elif b["kind"] == "table":
            for r in b["rows"]:
                for c in r["cells"]:
                    yield from c["paras"]


def replace_once(blocks, old, new, label, within=None):
    """Replaces the one occurrence of `old` in the document. It must sit
    inside a single run (no bold or link change across it)."""
    hits = [s for s in seg_lists(blocks) if (within is None or within in plain(s))
            for _ in range(plain(s).count(old))]
    everywhere = sum(plain(s).count(old) for s in seg_lists(blocks))
    if len(hits) != 1 or everywhere != 1:
        sys.exit("edit %r: target found %d times (expected exactly once); nothing built" % (label, everywhere))
    segs = hits[0]
    for i, (t, b, h) in enumerate(segs):
        if old in t:
            segs[i] = (t.replace(old, new), b, h)
            return
    sys.exit("edit %r: target crosses a bold or link boundary; nothing built" % label)


def apply_edits(key, blocks):
    for e in (e for e in EDITS if e["doc"] == key):
        if e["kind"] == "replace":
            replace_once(blocks, e["old"], e["new"], e["label"])
        elif e["kind"] == "insert_before":
            replace_once(blocks, e["anchor"], e["new"] + " " + e["anchor"], e["label"], within=e["within"])
        elif e["kind"] == "section_body":
            starts = [i for i, b in enumerate(blocks) if b["kind"] == "heading"
                      and b["number"] == e["section"] and b["text"] == e["heading"]]
            if len(starts) != 1:
                sys.exit("edit %r: heading found %d times (expected exactly once); nothing built"
                         % (e["label"], len(starts)))
            start = starts[0] + 1
            end = next((i for i in range(start, len(blocks)) if blocks[i]["kind"] == "heading"), len(blocks))
            blocks[start:end] = [{"kind": "para", "segs": [(p, False, None)]} for p in e["paragraphs"]]
        else:
            sys.exit("edit %r: unknown kind %r" % (e["label"], e["kind"]))
    return blocks


# ------------------------------------------------------------------- render

def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def heading_id(block):
    if block["number"]:
        return "section-" + block["number"].rstrip(".")
    return slug(block["text"])


def heading_label(block):
    return ("%s %s" % (block["number"], block["text"])) if block["number"] else block["text"]


def render_table(block, stacked):
    rows = block["rows"]
    head = [r for r in rows if r["head"]]
    rest = [r for r in rows if not r["head"]]
    labels = [plain(c["paras"][0]) if c["paras"] else "" for c in head[0]["cells"]] if head else []
    # Stacked tables keep explicit roles: Safari drops table semantics
    # once rows are display:block on small screens.
    role = (lambda r: ' role="%s"' % r) if stacked else (lambda r: "")
    cls = ' class="stack"' if stacked else ""
    out = ["<table%s%s>" % (cls, role("table"))]

    def cell_html(c):
        # Header and label cells are bold by style; <th> carries it.
        paras = [strip_heading_bold(p) for p in c["paras"]] if c["style"] in BOLD_STYLES else c["paras"]
        if len(paras) == 1:
            return render_inline(paras[0])
        return "".join("<p>%s</p>" % render_inline(p) for p in paras)

    if head:
        out.append("<thead%s>" % role("rowgroup"))
        for r in head:
            out.append("<tr%s>" % role("row") + "".join('<th scope="col"%s>%s</th>' % (role("columnheader"), cell_html(c))
                                                       for c in r["cells"]) + "</tr>")
        out.append("</thead>")
    out.append("<tbody%s>" % role("rowgroup"))
    for r in rest:
        cells = []
        for k, c in enumerate(r["cells"]):
            label = ' data-label="%s"' % html.escape(labels[k]) if stacked and k < len(labels) else ""
            if c["style"] == "Tablelabel":
                cells.append('<th scope="row"%s%s>%s</th>' % (role("rowheader"), label, cell_html(c)))
            else:
                cells.append("<td%s%s>%s</td>" % (role("cell"), label, cell_html(c)))
        out.append("<tr%s>" % role("row") + "".join(cells) + "</tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


def strip_heading_bold(segs):
    # Heading, label and notice paragraphs are bold by style; the HTML
    # element carries that weight, so no <strong> inside them.
    return [(t, False, h) for t, _, h in segs]


def render_body(blocks, page):
    out = []
    disclosure_done = False
    for b in blocks:
        k = b["kind"]
        if k == "heading":
            out.append('<h2 id="%s">%s</h2>' % (heading_id(b), html.escape(heading_label(b), quote=False)))
        elif k == "para":
            out.append("<p>%s</p>" % render_inline(b["segs"]))
        elif k == "bullets":
            out.append("<ul>\n" + "\n".join("<li>%s</li>" % render_inline(i) for i in b["items"]) + "\n</ul>")
        elif k == "notice":
            text = plain(b["segs"])
            inner = render_inline(strip_heading_bold(b["segs"]))
            if text.isupper() or text == text.upper():
                # The capitalised background-check line: the existing
                # disclosure style.
                out.append('<p class="disclosure"><strong>%s</strong></p>' % inner)
                disclosure_done = True
            else:
                out.append('<p class="notice" role="note"><strong>%s</strong></p>' % inner)
        elif k == "table":
            first = b["rows"][0]["cells"][0]["paras"]
            stacked = bool(first) and plain(first[0]) == "Category"
            out.append(render_table(b, stacked))
    return "\n".join(out)


def render_toc(blocks):
    items = ['<li><a href="#%s">%s</a></li>' % (heading_id(b), html.escape(heading_label(b), quote=False))
             for b in blocks if b["kind"] == "heading"]
    return ('<nav class="toc" aria-label="On this page">\n<p class="eyebrow">On this page</p>\n<ol>\n'
            + "\n".join(items) + "\n</ol>\n</nav>")


HEAD = ('<!doctype html><html lang="en"><head><title>{title}</title><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">{robots}'
        '<link rel="icon" type="image/png" sizes="32x32" href="/images/favicon-32.png?v=3">'
        '<link rel="apple-touch-icon" href="/images/apple-touch-icon.png?v=3">'
        '<link rel="stylesheet" href="/fonts/fonts.css"><link rel="stylesheet" href="/styles.css?v=8">'
        '<style>html{{scroll-behavior:smooth}}@media (prefers-reduced-motion:reduce){{html{{scroll-behavior:auto}}}}</style>'
        '</head><body>')

NAV_ITEMS = [("/safety", "Safety"), ("/support", "Support"), ("/privacy", "Privacy"), ("/terms", "Terms")]

FOOT = ('<footer class="site-foot"><div class="wrap-wide"><a class="brand" href="/"><img src="/images/icon.png?v=2" width="24" height="24" alt="">'
        '<span class="wordmark">idyll</span></a><span>© 2026 Idyll Social LLC · Sugar Land, Texas · '
        '<a href="mailto:support@joinidyll.com">support@joinidyll.com</a></span><nav aria-label="Footer">'
        '<a href="/safety">Safety</a><a href="/privacy">Privacy Policy</a><a href="/terms">Terms of Service</a>'
        '<a href="/support">Support</a></nav></div></footer>\n</body></html>\n')


def header(current):
    links = "".join('<a href="%s"%s>%s</a>' % (h, ' aria-current="page"' if h == current else "", t)
                    for h, t in NAV_ITEMS)
    return ('<header class="site-head"><div class="wrap-wide"><a class="brand" href="/"><img src="/images/icon.png?v=2" '
            'width="32" height="32" alt=""><span class="wordmark">idyll</span></a><nav class="site-nav" '
            'aria-label="Main">%s</nav></div></header>' % links)


def page(*, html_title, nav_current, doc_title, detail, blocks, robots, before_head="", after_body=""):
    meta = '\n<p class="meta">%s</p>' % html.escape(detail, quote=False) if detail else ""
    return "\n".join([
        HEAD.format(title=html.escape(html_title), robots='<meta name="robots" content="noindex">' if robots else ""),
        header(nav_current),
        '<main class="legal">',
        '<div class="wrap-wide page-head">%s' % before_head,
        LEGAL_START,
        "<h1>%s</h1>%s" % (html.escape(doc_title, quote=False), meta),
        LEGAL_END,
        "</div>",
        '<div class="wrap-wide page-body doc-grid">',
        render_toc(blocks),
        "<div>",
        '<div class="prose">',
        LEGAL_START,
        render_body(blocks, nav_current),
        LEGAL_END,
        "</div>%s" % after_body,
        "</div>",
        "</div>",
        "</main>",
        FOOT,
    ])


def legal_regions(text):
    return re.findall(re.escape(LEGAL_START) + r"(.*?)" + re.escape(LEGAL_END), text, re.S)


def legal_hash(text):
    return hashlib.sha256("\n".join(legal_regions(text)).encode("utf-8")).hexdigest()


def manifest_frozen(path):
    return os.path.exists(path) and "status: frozen" in open(path, encoding="utf-8").read()


def write(rel, content):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("wrote", rel)


# ------------------------------------------------------------ waitlist pages

WAITLIST_NAV = [("/safety", "Safety"), ("/support", "Support"),
                ("/waitlist/privacy", "Privacy"), ("/waitlist/terms", "Terms")]

WAITLIST_HEAD = ('<!doctype html><html lang="en"><head><title>{title}</title><meta charset="utf-8">'
                 '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
                 '<link rel="icon" type="image/png" sizes="32x32" href="/images/favicon-32.png?v=3">'
                 '<link rel="apple-touch-icon" href="/images/apple-touch-icon.png?v=3">'
                 '<link rel="stylesheet" href="/fonts/fonts.css"><link rel="stylesheet" href="/styles.css?v=4">'
                 '</head><body>')

WAITLIST_FOOT = ('<footer class="site-foot"><div class="wrap-wide"><a class="brand" href="/"><img src="/images/icon.png" '
                 'width="24" height="24" alt=""><span class="wordmark">idyll</span></a><span>© 2026 Idyll Social LLC · '
                 'Sugar Land, Texas · <a href="mailto:support@joinidyll.com">support@joinidyll.com</a></span>'
                 '<nav aria-label="Footer"><a href="/safety">Safety</a><a href="/waitlist/privacy">Privacy Policy</a>'
                 '<a href="/waitlist/terms">Terms of Service</a><a href="/support">Support</a></nav></div></footer>\n'
                 '</body></html>\n')


def waitlist_page(*, html_title, nav_current, doc_title, detail, blocks):
    """Same layout as the site's other text pages (page-head, then a
    reading-width prose column). The notice sits above the document and
    outside the legal markers."""
    links = "".join('<a href="%s"%s>%s</a>' % (h, ' aria-current="page"' if h == nav_current else "", t)
                    for h, t in WAITLIST_NAV)
    head = ('<header class="site-head"><div class="wrap-wide"><a class="brand" href="/"><img src="/images/icon.png" '
            'width="32" height="32" alt=""><span class="wordmark">idyll</span></a><nav class="site-nav" '
            'aria-label="Main">%s</nav></div></header>' % links)
    meta = '\n<p class="meta">%s</p>' % html.escape(detail, quote=False) if detail else ""
    return "\n".join([
        WAITLIST_HEAD.format(title=html.escape(html_title)),
        head,
        "<main>",
        '<div class="wrap-wide page-head">',
        '<p class="notice waitlist-notice" role="note">%s</p>' % html.escape(WAITLIST_NOTICE, quote=False),
        LEGAL_START,
        "<h1>%s</h1>%s" % (html.escape(doc_title, quote=False), meta),
        LEGAL_END,
        "</div>",
        '<div class="wrap-wide page-body"><div class="wrap-read prose">',
        LEGAL_START,
        render_body(blocks, nav_current),
        LEGAL_END,
        "</div></div>",
        "</main>",
        WAITLIST_FOOT,
    ])


def build_waitlist(source):
    for key, html_title, path in (("terms", "Waitlist Terms — Idyll", "/waitlist/terms"),
                                  ("privacy", "Waitlist Privacy Policy — Idyll", "/waitlist/privacy")):
        title, detail, blocks = parse(os.path.join(source, WAITLIST_DOCS[key]), approved_changes=False)
        write("waitlist/%s/index.html" % key,
              waitlist_page(html_title=html_title, nav_current=path, doc_title=title,
                            detail=detail, blocks=blocks))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.path.expanduser("~/Documents/Legal"))
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--terms-date")
    ap.add_argument("--privacy-date")
    ap.add_argument("--keep-noindex", action="store_true",
                    help="publish build that still carries robots noindex (Tim, Jan 1, 2027: for now)")
    ap.add_argument("--target", choices=("full", "waitlist"), default="full",
                    help="waitlist: build only /waitlist/terms and /waitlist/privacy")
    args = ap.parse_args()
    if args.target == "waitlist":
        build_waitlist(args.source)
        return
    if args.publish and not (args.terms_date and args.privacy_date):
        sys.exit("--publish needs --terms-date and --privacy-date")
    robots = not args.publish or args.keep_noindex

    manifest = os.path.join(ROOT, "legal", "manifest.txt")
    if manifest_frozen(manifest):
        sys.exit("legal/manifest.txt is frozen: terms/%s is a published archive and must not be rebuilt." % TERMS_VERSION)

    parsed = {}
    for k, v in DOCS.items():
        title, detail, blocks = parse(os.path.join(args.source, v))
        parsed[k] = (title, detail, apply_edits(k, blocks))

    def fill(key, detail):
        date = {"terms": args.terms_date, "privacy": args.privacy_date}.get(key)
        if date and detail:
            detail = detail.replace(PLACEHOLDERS[key], date)
        return detail

    # Terms: the line under the title, exactly as in the Word file.
    t_title, t_detail, t_blocks = parsed["terms"]
    t_line = fill("terms", t_detail)
    versions = ('\n<p class="versions">Archived versions: <a href="/terms/%s">Version %s</a></p>'
                % (TERMS_VERSION, TERMS_VERSION))
    current = page(html_title="Terms of Service — Idyll", nav_current="/terms", doc_title=t_title,
                   detail=t_line, blocks=t_blocks, robots=robots, after_body=versions)
    archive_note = ('\n<p class="notice archive-note" role="note">This is version %s of the Terms of Service, kept '
                    'unchanged. The current Terms of Service are at <a href="/terms">joinidyll.com/terms</a>.</p>'
                    % TERMS_VERSION)
    archive = page(html_title="Terms of Service, Version %s — Idyll" % TERMS_VERSION, nav_current="/terms",
                   doc_title=t_title, detail=t_line, blocks=t_blocks, robots=robots, before_head=archive_note)
    write("terms/index.html", current)
    write("terms/%s/index.html" % TERMS_VERSION, archive)

    p_title, p_detail, p_blocks = parsed["privacy"]
    write("privacy/index.html", page(html_title="Privacy Policy — Idyll", nav_current="/privacy", doc_title=p_title,
                                     detail=fill("privacy", p_detail), blocks=p_blocks, robots=robots))

    s_title, s_detail, s_blocks = parsed["safety"]
    write("safety/index.html", page(html_title="Safety — Idyll", nav_current="/safety", doc_title=s_title,
                                    detail=s_detail, blocks=s_blocks, robots=robots))

    status = "frozen" if args.publish else "draft (regenerated by every draft build; frozen by the publish build)"
    write("legal/manifest.txt",
          "# Archived legal versions. Checksum is sha256 of the text between the\n"
          "# legal:start / legal:end markers, joined by newlines (legal/build.py legal_hash).\n"
          "status: %s\n"
          "terms/%s/index.html sha256:%s\n" % (status, TERMS_VERSION, legal_hash(archive)))


if __name__ == "__main__":
    main()
