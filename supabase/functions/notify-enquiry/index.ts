// TheFitBuddies: email admin on new enquiry/claim insert.
// Called only by DB trigger (pg_net) with x-notify-secret header.
// Sends via Resend API using RESEND_API_KEY Edge Function secret.
// The Resend key must be set by the project owner in Supabase dashboard
// (Edge Functions > Secrets); it is never in the browser or repo.
const NOTIFY_SECRET = Deno.env.get("NOTIFY_WEBHOOK_SECRET") || "";
const RESEND_KEY = Deno.env.get("RESEND_API_KEY") || Deno.env.get("supabase-smtp") || "";
const ADMIN_EMAIL = "manojj@ashvions.com";
const FROM = "TheFitBuddies <hello@thefitbuddies.com>";

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
const esc = (s: unknown) =>
  String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]!)
  );

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") return json({ error: "method not allowed" }, 405);
  if (!NOTIFY_SECRET || req.headers.get("x-notify-secret") !== NOTIFY_SECRET) {
    return json({ error: "unauthorized" }, 401);
  }
  let payload: any;
  try { payload = await req.json(); } catch { return json({ error: "bad json" }, 400); }
  const kind = payload?.type === "claim" ? "claim" : "enquiry";
  const r = payload?.record || {};
  if (!RESEND_KEY) {
    return json({ error: "RESEND_API_KEY secret not set in Supabase Edge Functions secrets" }, 503);
  }
  const name = r.name || r.claimant_name || "(no name)";
  const email = r.email || r.claimant_email || "";
  const phone = r.phone || r.claimant_phone || "";
  const subject = kind === "claim"
    ? `New gym/shop claim: ${r.gym_slug || ""} - ${name}`
    : `New enquiry (${r.source || "website"}): ${name}`;
  const rows: [string, unknown][] = kind === "claim"
    ? [["Listing", r.gym_slug], ["Claimant", name], ["Email", email],
       ["Phone/WhatsApp", phone], ["Verification method", r.verification_method],
       ["Message", r.message], ["Claim ID", r.id], ["Received", r.created_at]]
    : [["Name", name], ["Email", email], ["Phone/WhatsApp", phone],
       ["Listing", r.gym_slug], ["Source", r.source], ["Message", r.message],
       ["Enquiry ID", r.id], ["Received", r.created_at]];
  const html = `<h2>${esc(subject)}</h2><table cellpadding="6">` +
    rows.filter(([, v]) => v).map(([k, v]) =>
      `<tr><td><b>${esc(k)}</b></td><td>${esc(v)}</td></tr>`).join("") +
    `</table><p>Review in <a href="https://thefitbuddies.com/admin/">TheFitBuddies Admin</a>.` +
    (kind === "claim" ? ` Verify the claimant on the listing's official phone/Instagram before Approve &amp; Invite.` : "") +
    `</p>`;
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${RESEND_KEY}`,
      "Content-Type": "application/json",
      "User-Agent": "TheFitBuddies/1.0 (Resend API client)",
    },
    body: JSON.stringify({
      from: FROM, to: [ADMIN_EMAIL], subject, html,
      ...(email ? { reply_to: email } : {}),
    }),
  });
  const text = await res.text();
  if (!res.ok) return json({ error: `Resend ${res.status}`, detail: text.slice(0, 500) }, 502);
  let id = "";
  try { id = JSON.parse(text).id || ""; } catch { /* ignore */ }
  return json({ ok: true, kind, email_id: id });
});
