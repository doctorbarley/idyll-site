// Run: deno test --no-lock --allow-read tests/
//
// deletion/status.js and deletion/index.html: what the page shows for each answer, the word
// filter, the fragment handling (read once, removed from the address bar before the call),
// textContent only, and the page itself (heading, noscript line, noindex, one same-origin
// script, no inline script).
import { assert, assertEquals } from "jsr:@std/assert@1.0.19";
import { forbidden, linesFor, run, TEXT, tokenFrom } from "../deletion/status.js";

const EXPIRED = "This link has expired. Contact support@joinidyll.com.";
const IN_PROGRESS = "Your account is closed. Deletion is in progress. We'll confirm deletion separately.";
const COMPLETE_TEXT =
  "Idyll Social LLC certifies that, as of December 20, 2026, it has deleted your personal and private account material from its systems and its service providers' systems, including applicable database backups.";
const STATUS_TEXT =
  "Idyll Social LLC certifies that, as of December 20, 2026, it has deleted your personal and private account material except payment records, which we must keep until December 20, 2033. We'll confirm when those records have been deleted.";
const page = (state, extra = {}) => ({ request_id: "r", state, closed_on: null, certificate: null, message: null, ...extra });
const cert = (kind, text) => ({ kind, subject: "s", text, date: "December 20, 2026" });

Deno.test("placeholder lines are the brief's wording", () => {
  assertEquals(TEXT.rateLimited, "Too many tries. Please wait a few minutes and reload this page.");
  assertEquals(TEXT.noLink, EXPIRED);
  assertEquals(TEXT.failed, "That didn't go through. Try again in a minute.");
  assertEquals(TEXT.inProgress, IN_PROGRESS);
  for (const t of Object.values(TEXT)) assert(!forbidden(t), t);
});

Deno.test("in_progress: the message as returned, then the closure date when present", () => {
  assertEquals(linesFor(page("in_progress", { message: IN_PROGRESS, closed_on: "December 20, 2026" })),
    [IN_PROGRESS, "Account closed: December 20, 2026"]);
  assertEquals(linesFor(page("in_progress", { message: "Backend words." })), ["Backend words."]);
  assertEquals(linesFor(page("in_progress")), [IN_PROGRESS]);
});

Deno.test("complete and status: the certificate text exactly as returned, nothing around it", () => {
  assertEquals(linesFor(page("complete", { certificate: cert("complete", COMPLETE_TEXT) })), [COMPLETE_TEXT]);
  assertEquals(linesFor(page("status", { certificate: cert("status", STATUS_TEXT) })), [STATUS_TEXT]);
  assertEquals(linesFor(page("complete")), [TEXT.failed]);
  assertEquals(linesFor(page("complete", { certificate: { text: 5 } })), [TEXT.failed]);
});

Deno.test("expired: the message as returned", () => {
  assertEquals(linesFor(page("expired", { message: EXPIRED })), [EXPIRED]);
  assertEquals(linesFor(page("expired")), [EXPIRED]);
});

Deno.test("rate_limited, unavailable, unknown or missing answers", () => {
  assertEquals(linesFor(page("rate_limited", { message: "ignored" })), [TEXT.rateLimited]);
  assertEquals(linesFor(page("unavailable")), [TEXT.failed]);
  assertEquals(linesFor(page("something_new", { message: "x" })), [TEXT.failed]);
  assertEquals(linesFor(null), [TEXT.failed]);
  assertEquals(linesFor("text"), [TEXT.failed]);
});

Deno.test("an answer mentioning a hold, report, review, ban or the police shows the in-progress placeholder", () => {
  const bad = [
    "Your deletion is on hold.", "Held for legal reasons.", "A report was filed.", "Under review.",
    "Reviewed by staff.", "This account was banned.", "BAN", "We contacted the police.", "Reporting obligations apply.",
  ];
  for (const m of bad) {
    assert(forbidden(m), m);
    assertEquals(linesFor(page("in_progress", { message: m })), [IN_PROGRESS]);
    assertEquals(linesFor(page("in_progress", { message: IN_PROGRESS, closed_on: m })), [IN_PROGRESS]);
    assertEquals(linesFor(page("expired", { message: m })), [IN_PROGRESS]);
    assertEquals(linesFor(page("complete", { certificate: cert("complete", m) })), [IN_PROGRESS]);
    assertEquals(linesFor(page("status", { certificate: cert("status", STATUS_TEXT.replace("payment records", m)) })), [IN_PROGRESS]);
  }
  // Whole words only: the real texts pass.
  for (const ok of [COMPLETE_TEXT, STATUS_TEXT, EXPIRED, IN_PROGRESS, "banking records", "household", "upheld"]) {
    assert(!forbidden(ok), ok);
  }
});

Deno.test("tokenFrom", () => {
  assertEquals(tokenFrom(""), null);
  assertEquals(tokenFrom("#"), null);
  assertEquals(tokenFrom("#abc"), "abc");
  assertEquals(tokenFrom(undefined), null);
});

// Minimal DOM stand-ins: elements record textContent; innerHTML is a trap.
function fakeDom() {
  const made = [];
  const el = {
    children: [],
    replaceChildren(...c) { this.children = c; },
  };
  const doc = {
    getElementById: (id) => (id === "result" ? el : null),
    createElement(tag) {
      const node = { tag, textContent: "" };
      Object.defineProperty(node, "innerHTML", { set() { throw new Error("innerHTML used"); } });
      made.push(node);
      return node;
    },
  };
  return { doc, el, shown: () => el.children.map((c) => c.textContent) };
}

function fakeWin(hash) {
  const events = [];
  const win = {
    location: { hash, pathname: "/deletion/", search: "" },
    history: {
      replaceState(_s, _t, url) {
        events.push(["replaceState", url]);
        win.location.hash = "";
      },
    },
  };
  return { win, events };
}

Deno.test("run: no fragment shows the expired line and sends nothing", async () => {
  const { doc, shown } = fakeDom();
  const { win, events } = fakeWin("");
  let posts = 0;
  await run(win, doc, () => { posts++; });
  assertEquals(shown(), [EXPIRED]);
  assertEquals(posts, 0);
  assertEquals(events, []);
});

Deno.test("run: the fragment is removed from the address bar before the call, then the answer shows", async () => {
  const { doc, shown } = fakeDom();
  const { win, events } = fakeWin("#tok123");
  await run(win, doc, (token) => {
    events.push(["post", token, win.location.hash]);
    return page("in_progress", { message: IN_PROGRESS, closed_on: "December 20, 2026" });
  });
  assertEquals(events, [["replaceState", "/deletion/"], ["post", "tok123", ""]]);
  assertEquals(shown(), [IN_PROGRESS, "Account closed: December 20, 2026"]);
});

Deno.test("run: a network failure shows the try-again line", async () => {
  const { doc, shown } = fakeDom();
  const { win } = fakeWin("#tok123");
  await run(win, doc, () => { throw new TypeError("offline"); });
  assertEquals(shown(), [TEXT.failed]);
});

Deno.test("run: a rate-limited answer", async () => {
  const { doc, shown } = fakeDom();
  const { win } = fakeWin("#tok123");
  await run(win, doc, () => page("rate_limited"));
  assertEquals(shown(), [TEXT.rateLimited]);
});

Deno.test("the script sets text with textContent only and calls only the same-origin path", async () => {
  const src = await Deno.readTextFile(new URL("../deletion/status.js", import.meta.url));
  assert(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function/.test(src));
  const urls = src.match(/fetch\(([^,]+),/g);
  assertEquals(urls, ['fetch("/deletion-status",']);
  assert(!/https?:\/\//.test(src), "the script names no other host");
});

Deno.test("the page: heading, noscript line, noindex, one same-origin module script, no inline script", async () => {
  const html = await Deno.readTextFile(new URL("../deletion/index.html", import.meta.url));
  assert(html.includes("<h1>Idyll account deletion</h1>"));
  assert(html.includes("<noscript><p>This page needs JavaScript to check your deletion link.</p></noscript>"));
  assert(html.includes('<meta name="robots" content="noindex">'));
  const scripts = html.match(/<script\b[^>]*>[\s\S]*?<\/script>/g);
  assertEquals(scripts, ['<script type="module" src="/deletion/status.js"></script>']);
  assert(!/<form\b|<input\b/.test(html), "no form in this stage");
  assert(!/\bon[a-z]+=/.test(html), "no inline handlers");
  const headers = await Deno.readTextFile(new URL("../_headers", import.meta.url));
  assert(/\/deletion\/\*\n  X-Robots-Tag: noindex/.test(headers));
});
