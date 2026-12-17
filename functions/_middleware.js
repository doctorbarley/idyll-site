// Cloudflare Pages middleware: the Text sign-up switch.
//
// One setting, TEXT_SIGNUP_OPEN (Pages → Settings → Variables and Secrets, Production).
// Text sign-up is open only while it is exactly "true".
//
// The static files are the "off" version: the home page's Text option sits in three inert
// template blocks marked data-text-signup (not shown, not submitted) and the waitlist pages carry
// "Only email sign-up is currently open." So with the switch off, unset, or this middleware
// failing in any way, visitors get the email-only page, and /subscribe refuses a posted text
// sign-up (functions/subscribe.js checks the same setting).
//
// With the switch on, for GET requests only:
//   /                                  unwraps the templates, removes `required` from the
//                                      email field (hidden when Text is chosen) and turns off
//                                      form autofill restore
//   /waitlist/terms, /waitlist/privacy swaps the notice for the "on" notice
//   /thanks/text                       served (404 while off)
// Conditional request headers are dropped and the changed pages are sent without a validator,
// so a browser that cached the "off" page gets the "on" page after the switch (and back).
// A Pages variable change takes effect only after a new deployment.

export const NOTICE_OFF =
  "Idyll has not launched. This page applies to the joinidyll.com waitlist. Only email sign-up is currently open.";
// Placeholder wording (planner's), awaiting the attorney.
export const NOTICE_ON = "Idyll has not launched. This page applies to the joinidyll.com waitlist.";

const HOME = new Set(["/", "/index.html"]);
const WAITLIST = new Set([
  "/waitlist/terms", "/waitlist/terms/", "/waitlist/terms/index.html",
  "/waitlist/privacy", "/waitlist/privacy/", "/waitlist/privacy/index.html",
]);
const THANKS_TEXT = new Set(["/thanks/text", "/thanks/text/", "/thanks/text/index.html"]);

const TEMPLATE = /<template data-text-signup>([\s\S]*?)<\/template>/g;
const EMAIL_REQUIRED = 'maxlength="254" required aria-describedby="join-err join-notice"';
const FORM_OPEN = '<form class="capture" id="join" method="POST" action="/subscribe">';

export function textSignupOpen(env) {
  return !!env && env.TEXT_SIGNUP_OPEN === "true";
}

const count = (s, needle) => s.split(needle).length - 1;

/// The home page with the Text option, or null if the page is not the one this expects
/// (then the original is served: email only).
export function openHome(html) {
  if (typeof html !== "string") return null;
  const templates = html.match(TEMPLATE);
  if (!templates || templates.length !== 3) return null;
  if (count(html, EMAIL_REQUIRED) !== 1 || count(html, FORM_OPEN) !== 1) return null;
  return html
    .replace(TEMPLATE, "$1")
    .replace(EMAIL_REQUIRED, 'maxlength="254" aria-describedby="join-err join-notice"')
    .replace(FORM_OPEN, FORM_OPEN.slice(0, -1) + ' autocomplete="off">');
}

/// A waitlist page with the "on" notice, or null if the "off" notice is not there exactly once.
export function openWaitlistNotice(html) {
  if (typeof html !== "string" || count(html, NOTICE_OFF) !== 1) return null;
  return html.replace(NOTICE_OFF, NOTICE_ON);
}

function withoutConditionals(request) {
  const headers = new Headers(request.headers);
  headers.delete("if-none-match");
  headers.delete("if-modified-since");
  return new Request(request, { headers });
}

export async function onRequest(context) {
  const { request, env, next } = context;
  let open = false;
  let path = "";
  try {
    open = textSignupOpen(env);
    path = new URL(request.url).pathname;
  } catch {
    return next();
  }
  const isGet = request.method === "GET";

  if (!isGet || (!HOME.has(path) && !WAITLIST.has(path) && !THANKS_TEXT.has(path))) return next();
  if (THANKS_TEXT.has(path) && !open) return new Response("Not found", { status: 404 });
  if (!open || THANKS_TEXT.has(path)) return next();

  let response;
  try {
    response = await next(withoutConditionals(request));
  } catch {
    return next();
  }
  try {
    if (response.status !== 200 || !(response.headers.get("content-type") || "").includes("text/html")) {
      return response;
    }
    const html = await response.clone().text();
    const out = HOME.has(path) ? openHome(html) : openWaitlistNotice(html);
    if (out === null) return response;
    const headers = new Headers(response.headers);
    headers.delete("content-length");
    headers.delete("etag");
    headers.delete("last-modified");
    headers.set("cache-control", "no-cache");
    return new Response(out, { status: 200, headers });
  } catch {
    return response;
  }
}
