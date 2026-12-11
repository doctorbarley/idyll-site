// Cloudflare Pages Function: writes waitlist sign-ups to Supabase via the join_waitlist_site RPC
// (app repo: supabase/migrations/20261208_waitlist_site.sql).
// Env vars (Pages → Settings → Environment variables): SUPABASE_URL, SUPABASE_ANON_KEY.
//
// Sends only what the notice on the home page names: the email address, the 18+ confirmation
// and the page where the person signed up. Any other form field is ignored.
//
// Answers:
//   success (new or repeat address)  → /thanks (the same page either way)
//   bad or missing email             → /#join-email
//   18+ box not ticked               → /#join-age
//   backend missing or refused       → /#join-retry ("That didn't go through. Try again in a minute.")

// The page is set here, never by the browser. Each value must be in join_waitlist_site's list.
// The home page is the only page with the form.
const SOURCE = "joinidyll.com/";

const back = (request, hash) => Response.redirect(new URL("/#" + hash, request.url), 303);

export async function onRequestPost({ request, env }) {
  let form;
  try {
    form = await request.formData();
  } catch {
    return back(request, "join-email");
  }

  const email = String(form.get("email") || "").trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) return back(request, "join-email");
  if (form.get("age18") !== "yes") return back(request, "join-age");

  if (!env.SUPABASE_URL || !env.SUPABASE_ANON_KEY) return back(request, "join-retry");

  try {
    const res = await fetch(`${env.SUPABASE_URL}/rest/v1/rpc/join_waitlist_site`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        apikey: env.SUPABASE_ANON_KEY,
        // Legacy anon keys are JWTs and need a bearer header; publishable keys (sb_publishable_...) do not.
        ...(env.SUPABASE_ANON_KEY.startsWith("eyJ") ? { Authorization: `Bearer ${env.SUPABASE_ANON_KEY}` } : {})
      },
      body: JSON.stringify({ p_email: email, p_age18: true, p_source: SOURCE })
    });
    // Never claim a sign-up the database did not take.
    if (!res.ok) return back(request, "join-retry");
  } catch {
    return back(request, "join-retry");
  }

  return Response.redirect(new URL("/thanks", request.url), 303);
}
