// Run: deno test --no-lock --allow-read tests/
//
// functions/[[path]].js: internal files answer 404; every public page, image, font and the
// carrier's opt-in screenshots pass through untouched.
import { assert, assertEquals } from "jsr:@std/assert@1.0.19";
import { isPrivate, onRequest } from "../functions/[[path]].js";

const PRIVATE = [
  "/README.md", "/readme.md", "/README.md/", "//README.md", "/%52EADME.md", "/%2FREADME.md",
  "/tests", "/tests/", "/tests/check_site.py", "/tests/subscribe_test.js", "/Tests/check_site.py",
  "/tests/fixtures/subscribe_main_b637822.js", "/tests/fixtures/index_main_b637822.html.txt",
  "/legal", "/legal/", "/legal/build.py", "/legal/check.py", "/legal/compare.py",
  "/legal/sms/v1/MANIFEST.txt", "/legal/sms/v1/consent.txt", "/legal/sms/v1/index.html",
  "/legal/sms/v1/opt-in-375.png", "/legal/sms/v1/opt-in-1280.png", "/legal/sms/v1/styles.css",
  "/.gitignore", "/.DS_Store", "/images/.DS_Store", "/.git/config", "/%E0%A4%A", "/legal%2Fbuild.py",
];

const PUBLIC = [
  "/", "/index.html", "/styles.css", "/fonts/fonts.css", "/fonts/font-1.woff2",
  "/images/icon.png", "/assets/email/idyll-wordmark.png", "/favicon.ico", "/images/favicon-32.png", "/images/apple-touch-icon.png", "/images/discover.webp",
  "/safety", "/safety/", "/support", "/support/", "/privacy/", "/terms/", "/reset/", "/get/",
  "/thanks", "/thanks/", "/thanks/text", "/waitlist/terms", "/waitlist/privacy",
  "/waitlist/text-preview/", "/waitlist/text-preview/opt-in-375.png", "/waitlist/text-preview/opt-in-1280.png",
  "/deletion", "/deletion/", "/deletion/status.js", "/subscribe", "/deletion-status", "/api/reset",
  "/.well-known/security.txt", "/legalese", "/testsuite", "/readme",
];

Deno.test("internal paths are private", () => {
  for (const p of PRIVATE) assert(isPrivate(p), p);
});

Deno.test("public paths are not", () => {
  for (const p of PUBLIC) assert(!isPrivate(p), p);
});

Deno.test("onRequest: 404 for private paths (any method), next() untouched otherwise", async () => {
  const sentinel = new Response("asset");
  for (const method of ["GET", "HEAD", "POST"]) {
    for (const p of ["/README.md", "/tests/check_site.py", "/legal/sms/v1/MANIFEST.txt", "/.gitignore"]) {
      let called = false;
      const res = await onRequest({ request: new Request("https://joinidyll.com" + p, { method }), next: () => { called = true; return sentinel; } });
      assertEquals(res.status, 404, `${method} ${p}`);
      assertEquals(called, false);
    }
  }
  for (const p of PUBLIC) {
    const res = await onRequest({ request: new Request("https://joinidyll.com" + p), next: () => sentinel });
    assertEquals(res, sentinel, p);
  }
});

async function walk(dir, rel = "") {
  const out = [];
  for await (const e of Deno.readDir(new URL(dir, import.meta.url))) {
    const r = rel + "/" + e.name;
    if (e.isDirectory) {
      if (r === "/.git" || r === "/functions") continue;
      out.push(...await walk(dir + e.name + "/", r));
    } else out.push(r);
  }
  return out;
}

Deno.test("every file in the repo is either a known internal file or public", async () => {
  const files = await walk("../");
  const priv = files.filter(isPrivate).filter((f) => !f.endsWith(".DS_Store")).sort();
  const expected = files.filter((f) =>
    f === "/README.md" || f === "/.gitignore" || f.startsWith("/tests/") || f.startsWith("/legal/") ||
    f.startsWith("/.design/") // design screenshots: a dot-folder, so already private
  ).filter((f) => !f.endsWith(".DS_Store")).sort();
  assertEquals(priv, expected);
  for (const f of ["/index.html", "/waitlist/text-preview/index.html", "/waitlist/text-preview/opt-in-375.png",
    "/waitlist/text-preview/opt-in-1280.png", "/deletion/index.html", "/deletion/status.js"]) {
    assert(files.includes(f) && !isPrivate(f), f);
  }
});
