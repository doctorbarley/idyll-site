// Cloudflare Pages Function: catch-all. Keeps the repo's internal files away from visitors.
//
// Pages serves every file in the repo (output directory "/") and has no ignore list for
// static files, so this route answers 404 for the paths below and passes everything else
// through unchanged. More specific routes (/subscribe, /api/reset, /deletion-status) still
// match first, and functions/_middleware.js still runs before this.
//
// Private (404): README.md, everything under /tests/ and /legal/ (tooling and the frozen
// copies), and any dotfile or dot-directory (.gitignore, .DS_Store, ...).
// tests/check_site.py reads the two lists below (keep them JSON: double quotes, no trailing
// comma) and fails if any file a visitor can still reach names the backend provider.

export const PRIVATE_FILES = ["/readme.md"];
export const PRIVATE_DIRS = ["/tests", "/legal"];

/// True for a path visitors may not fetch. Case-insensitive; decodes, collapses repeated
/// slashes and ignores a trailing slash, so /README.md/, //readme.md and /%52EADME.md match.
export function isPrivate(pathname) {
  let p = String(pathname || "/");
  try {
    p = decodeURIComponent(p);
  } catch {
    return true; // malformed escape: refuse
  }
  p = p.replace(/\\/g, "/").replace(/\/{2,}/g, "/").toLowerCase();
  if (p.length > 1) p = p.replace(/\/+$/, "");
  if (PRIVATE_FILES.includes(p)) return true;
  if (PRIVATE_DIRS.some((d) => p === d || p.startsWith(d + "/"))) return true;
  return p.split("/").some((seg) => seg.startsWith(".") && seg !== ".well-known");
}

export async function onRequest({ request, next }) {
  let path;
  try {
    path = new URL(request.url).pathname;
  } catch {
    return notFound();
  }
  if (isPrivate(path)) return notFound();
  return next();
}

function notFound() {
  return new Response("Not found", {
    status: 404,
    headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" },
  });
}
