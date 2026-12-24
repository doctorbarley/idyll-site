// /deletion/ page script. Reads the link token from the URL fragment, removes it from the
// address bar, posts it to /deletion-status (same origin) and shows the answer. A certificate
// (complete or status) can be downloaded as a plain-text file made in the browser from the
// answer itself (a Blob URL; nothing else is fetched and nothing is emailed).
// Text is set with textContent only.

// Wording: inProgress is the attorney's (Dec 22), exactly; noLink is kept as it is on his
// instruction; the rest is the planner's placeholder.
export const TEXT = {
  inProgress: "Your account is closed. Your confirmation will appear here once we verify deletion.",
  closedOn: "Account closed: ",
  rateLimited: "Too many tries. Please wait a few minutes and reload this page.",
  noLink: "This link has expired. Contact support@joinidyll.com.",
  failed: "That didn't go through. Try again in a minute.",
  checking: "Checking your link…",
  // DRAFT, NOT ATTORNEY-APPROVED: the download button's label.
  download: "Download certificate",
};

// Nothing on this page may mention any of these, whatever the answer says.
const FORBIDDEN = /\b(hold|holds|held|holding|report|reports|reported|reporting|review|reviews|reviewed|reviewing|ban|bans|banned|banning|police)\b/i;

export function forbidden(s) {
  return FORBIDDEN.test(s);
}

const str = (v) => (typeof v === "string" && v.trim() !== "" ? v : null);

/// The lines to show for an answer from /deletion-status (or null on a failed call).
export function linesFor(body) {
  if (!body || typeof body !== "object") return [TEXT.failed];
  let lines;
  switch (body.state) {
    case "in_progress": {
      const message = str(body.message) ?? TEXT.inProgress;
      const closed = str(body.closed_on);
      lines = closed ? [message, TEXT.closedOn + closed] : [message];
      break;
    }
    case "complete":
    case "status": {
      const text = body.certificate && typeof body.certificate === "object" ? str(body.certificate.text) : null;
      if (!text) return [TEXT.failed];
      lines = [text];
      break;
    }
    case "expired":
      lines = [str(body.message) ?? TEXT.noLink];
      break;
    case "rate_limited":
      return [TEXT.rateLimited];
    default: // unavailable or anything unexpected
      return [TEXT.failed];
  }
  return lines.some(forbidden) ? [TEXT.inProgress] : lines;
}

/// The file for a certificate answer: its subject and text (the text carries the date), or
/// null when there is no certificate to offer (any other state, a missing text, or an answer
/// the word filter replaced).
export function certificateFile(body) {
  if (!body || typeof body !== "object" || (body.state !== "complete" && body.state !== "status")) return null;
  const c = body.certificate && typeof body.certificate === "object" ? body.certificate : null;
  const text = c ? str(c.text) : null;
  if (!text) return null;
  const subject = str(c.subject);
  const date = str(c.date);
  if ([text, subject ?? "", date ?? ""].some(forbidden)) return null;
  const slug = (date ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return {
    name: `idyll-deletion-certificate${slug ? "-" + slug : ""}.txt`,
    content: (subject ? subject + "\n\n" : "") + text + "\n",
  };
}

/// The token from a location hash ("#abc" → "abc"), or null.
export function tokenFrom(hash) {
  const t = typeof hash === "string" ? hash.replace(/^#/, "") : "";
  return t === "" ? null : t;
}

/// Shows the lines; with a download ({ href, name }) a "Download certificate" link follows.
export function render(doc, el, lines, download = null) {
  const nodes = lines.map((line) => {
    const p = doc.createElement("p");
    p.textContent = line;
    return p;
  });
  if (download) {
    const a = doc.createElement("a");
    a.className = "download";
    a.href = download.href;
    a.download = download.name;
    a.textContent = TEXT.download;
    nodes.push(a);
  }
  el.replaceChildren(...nodes);
}

/// A Blob URL for the file (made in the browser; never sent anywhere).
function blobUrl(file) {
  return URL.createObjectURL(new Blob([file.content], { type: "text/plain;charset=utf-8" }));
}

/// Runs the page: win is window, doc is document, post sends the token and resolves to the
/// parsed answer (throws on a network failure); makeUrl turns a certificate file into a link.
export async function run(win, doc, post, makeUrl = blobUrl) {
  const el = doc.getElementById("result");
  if (!el) return;
  const token = tokenFrom(win.location.hash);
  if (token === null) return render(doc, el, [TEXT.noLink]);
  // Read once: take it out of the address bar (and this history entry) before anything else.
  win.history.replaceState(null, "", win.location.pathname + win.location.search);
  render(doc, el, [TEXT.checking]);
  let body = null;
  try {
    body = await post(token);
  } catch {
    body = null;
  }
  const file = certificateFile(body);
  render(doc, el, linesFor(body), file ? { href: makeUrl(file), name: file.name } : null);
}

async function postToken(token) {
  const res = await fetch("/deletion-status", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ token }),
    cache: "no-store",
    credentials: "omit",
  });
  return res.json();
}

if (typeof window !== "undefined" && typeof document !== "undefined") {
  run(window, document, postToken);
}
