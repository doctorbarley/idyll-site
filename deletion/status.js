// /deletion/ page script. Reads the link token from the URL fragment, removes it from the
// address bar, posts it to /deletion-status (same origin) and shows the answer.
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

/// The token from a location hash ("#abc" → "abc"), or null.
export function tokenFrom(hash) {
  const t = typeof hash === "string" ? hash.replace(/^#/, "") : "";
  return t === "" ? null : t;
}

export function render(doc, el, lines) {
  el.replaceChildren(...lines.map((line) => {
    const p = doc.createElement("p");
    p.textContent = line;
    return p;
  }));
}

/// Runs the page: win is window, doc is document, post sends the token and resolves to the
/// parsed answer (throws on a network failure).
export async function run(win, doc, post) {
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
  render(doc, el, linesFor(body));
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
