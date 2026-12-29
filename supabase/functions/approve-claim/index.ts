// TheFitBuddies: Approve & Invite / Reject a gym or shop claim.
// Server-side only. The service-role key is injected by Supabase into this
// function's environment and never reaches the browser. The caller must
// present a valid user JWT whose profile role is "admin".
const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const ANON_KEY = Deno.env.get("SUPABASE_ANON_KEY")!;
const REDIRECT = "https://thefitbuddies.com/owner-login/";
const ALLOWED_ORIGINS = new Set([
  "https://thefitbuddies.com",
  "https://www.thefitbuddies.com",
]);

function cors(req: Request): Record<string, string> {
  const origin = req.headers.get("origin") || "";
  return {
    "Access-Control-Allow-Origin": ALLOWED_ORIGINS.has(origin)
      ? origin
      : "https://thefitbuddies.com",
    "Access-Control-Allow-Headers":
      "authorization, x-client-info, apikey, content-type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Vary": "Origin",
  };
}
function json(req: Request, body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...cors(req), "Content-Type": "application/json" },
  });
}
async function svc(path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`${SUPABASE_URL}${path}`, {
    ...init,
    headers: {
      "apikey": SERVICE_KEY,
      "Authorization": `Bearer ${SERVICE_KEY}`,
      "Content-Type": "application/json",
      ...(init.headers || {}),
    },
  });
}
async function svcJson(path: string, init: RequestInit = {}): Promise<any> {
  const r = await svc(path, init);
  const text = await r.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!r.ok) {
    throw new Error(
      `Supabase ${r.status}: ${
        (data && (data.message || data.msg || data.error)) || text.slice(0, 300)
      }`,
    );
  }
  return data;
}
const enc = encodeURIComponent;

async function audit(
  actor: any,
  action: string,
  claim: any,
  details: Record<string, unknown>,
) {
  await svcJson("/rest/v1/audit_log", {
    method: "POST",
    headers: { "Prefer": "return=minimal" },
    body: JSON.stringify({
      actor_id: actor.id,
      actor_email: actor.email,
      action,
      entity: "claim",
      entity_id: claim.id,
      details,
    }),
  }).catch(() => {}); // audit failure must not undo a completed invite
}

async function handle(req: Request): Promise<Response> {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: cors(req) });
  }
  if (req.method !== "POST") return json(req, { error: "POST only" }, 405);

  // ---- authenticate caller and require admin role
  const auth = req.headers.get("authorization") || "";
  const jwt = auth.replace(/^Bearer\s+/i, "");
  if (!jwt || jwt === ANON_KEY) return json(req, { error: "Sign in required" }, 401);
  const userRes = await fetch(`${SUPABASE_URL}/auth/v1/user`, {
    headers: { "apikey": ANON_KEY, "Authorization": `Bearer ${jwt}` },
  });
  if (!userRes.ok) return json(req, { error: "Invalid session" }, 401);
  const actor = await userRes.json();
  const profiles = await svcJson(
    `/rest/v1/profiles?id=eq.${enc(actor.id)}&select=id,email,role`,
  );
  if (!profiles.length || profiles[0].role !== "admin") {
    return json(req, { error: "Admin access only" }, 403);
  }

  // ---- 2FA enforcement: if the admin has a verified TOTP factor, this
  // session must be AAL2 (password + authenticator code). Admins without a
  // factor enrolled are not locked out; enrolling turns enforcement on.
  let aal = "aal1";
  try {
    const part = jwt.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    aal = JSON.parse(atob(part.padEnd(Math.ceil(part.length / 4) * 4, "="))).aal || "aal1";
  } catch { /* keep aal1 */ }
  if (aal !== "aal2") {
    const adminUser = await svcJson(`/auth/v1/admin/users/${enc(actor.id)}`)
      .catch(() => null);
    const factors = (adminUser && adminUser.factors) || [];
    const hasTotp = factors.some((f: any) =>
      f.factor_type === "totp" && f.status === "verified");
    if (hasTotp) {
      return json(req, {
        error: "Two-factor verification required: sign out, sign in again " +
          "and enter your authenticator code, then retry. Nothing was changed.",
        code: "mfa_required",
      }, 403);
    }
  }

  let body: any;
  try { body = await req.json(); } catch {
    return json(req, { error: "Invalid JSON" }, 400);
  }
  const claimId = String(body.claim_id || "");
  const action = String(body.action || "");
  if (!/^[0-9a-f-]{36}$/i.test(claimId) || !["approve", "reject"].includes(action)) {
    return json(req, { error: "claim_id and action (approve|reject) required" }, 400);
  }

  const claims = await svcJson(
    `/rest/v1/claims?id=eq.${enc(claimId)}&select=*`,
  );
  if (!claims.length) return json(req, { error: "Claim not found" }, 404);
  const claim = claims[0];
  const now = new Date().toISOString();

  // ---- reject (idempotent)
  if (action === "reject") {
    if (claim.status === "rejected") {
      return json(req, { ok: true, already: true, status: "rejected" });
    }
    if (claim.status === "approved") {
      return json(req, { error: "Claim already approved; cannot reject" }, 409);
    }
    const updated = await svcJson(
      `/rest/v1/claims?id=eq.${enc(claimId)}&status=in.(pending,approving)`,
      {
        method: "PATCH",
        headers: { "Prefer": "return=representation" },
        body: JSON.stringify({
          status: "rejected",
          reviewed_by: actor.id,
          reviewed_at: now,
        }),
      },
    );
    if (!updated.length) return json(req, { error: "Claim changed; refresh" }, 409);
    await audit(actor, "claim_rejected", claim, { gym_slug: claim.gym_slug });
    return json(req, { ok: true, status: "rejected" });
  }

  // ---- approve & invite
  const email = String(claim.claimant_email || "").trim().toLowerCase();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    return json(req, { error: "Claim has no valid claimant email" }, 422);
  }
  const resend = claim.status === "approved";
  if (!resend) {
    // Conditional transition: only one concurrent click wins. A second
    // click sees "approving"/"approved" and cannot send a duplicate invite.
    const claimed = await svcJson(
      `/rest/v1/claims?id=eq.${enc(claimId)}&status=in.(pending,rejected)`,
      {
        method: "PATCH",
        headers: { "Prefer": "return=representation" },
        body: JSON.stringify({ status: "approving" }),
      },
    );
    if (!claimed.length) {
      return json(req, {
        ok: true,
        already: true,
        status: claim.status,
        message: "Already being processed or approved.",
      });
    }
  }
  const revert = async () => {
    if (!resend) {
      await svc(`/rest/v1/claims?id=eq.${enc(claimId)}&status=eq.approving`, {
        method: "PATCH",
        headers: { "Prefer": "return=minimal" },
        body: JSON.stringify({ status: "pending" }),
      }).catch(() => {});
    }
  };

  try {
    // Resolve the listing: gym first, then supplement shop.
    let kind = "gym";
    let listings = await svcJson(
      `/rest/v1/gyms?slug=eq.${enc(claim.gym_slug)}&select=id,slug,name,claimed_by,verification_status`,
    );
    if (!listings.length) {
      kind = "shop";
      listings = await svcJson(
        `/rest/v1/shops?slug=eq.${enc(claim.gym_slug)}&select=id,slug,name,claimed_by,verification_status`,
      );
    }
    if (!listings.length) {
      await revert();
      return json(req, { error: `No gym or shop found for slug ${claim.gym_slug}` }, 422);
    }
    const listing = listings[0];

    // Invite (new user) or set-password email (existing user). 24h expiry
    // is the project's mailer_otp_exp setting.
    let ownerId: string | null = null;
    let emailKind = "invite";
    const inviteRes = await svc(
      `/auth/v1/invite?redirect_to=${enc(REDIRECT)}`,
      {
        method: "POST",
        body: JSON.stringify({
          email,
          data: { claimant_name: claim.claimant_name, gym_slug: claim.gym_slug },
        }),
      },
    );
    if (inviteRes.ok) {
      const invited = await inviteRes.json();
      ownerId = invited.id;
    } else {
      const errText = await inviteRes.text();
      if (inviteRes.status === 429 || /rate limit/i.test(errText)) {
        throw new Error("Email limit reached: Supabase built-in email allows " +
          "2 emails/hour for the whole project. Claim left pending - retry " +
          "in an hour, or set up custom SMTP (e.g. Resend) to remove this cap.");
      }
      if (!/already|registered|exists/i.test(errText)) {
        throw new Error(`Invite failed (${inviteRes.status}): ${errText.slice(0, 300)}`);
      }
      // Existing account: find it, then email a set-password link.
      emailKind = "set-password";
      for (let page = 1; page <= 10 && !ownerId; page++) {
        const data = await svcJson(
          `/auth/v1/admin/users?page=${page}&per_page=200`,
        );
        const users = data.users || [];
        const found = users.find((u: any) =>
          String(u.email || "").toLowerCase() === email
        );
        if (found) ownerId = found.id;
        if (users.length < 200) break;
      }
      if (!ownerId) throw new Error("Existing user could not be located");
      const recoverRes = await fetch(
        `${SUPABASE_URL}/auth/v1/recover?redirect_to=${enc(REDIRECT)}`,
        {
          method: "POST",
          headers: { "apikey": ANON_KEY, "Content-Type": "application/json" },
          body: JSON.stringify({ email }),
        },
      );
      if (!recoverRes.ok) {
        throw new Error(`Set-password email failed (${recoverRes.status})`);
      }
    }
    if (!ownerId) throw new Error("Invite did not return a user");

    if (listing.claimed_by && listing.claimed_by !== ownerId) {
      await revert();
      return json(req, {
        error: `${listing.name} is already claimed by another account. ` +
          "Resolve ownership manually before approving.",
      }, 409);
    }

    // Profile: create/link as gym_owner, never downgrade admin/area_rep.
    const existing = await svcJson(
      `/rest/v1/profiles?id=eq.${enc(ownerId)}&select=id,role`,
    );
    const profile: Record<string, unknown> = {
      id: ownerId,
      email,
      gym_id: kind === "gym" ? listing.id : null,
      shop_id: kind === "shop" ? listing.id : null,
    };
    if (!existing.length || !["admin", "area_rep"].includes(existing[0].role)) {
      profile.role = "gym_owner";
    }
    await svcJson("/rest/v1/profiles?on_conflict=id", {
      method: "POST",
      headers: { "Prefer": "resolution=merge-duplicates,return=minimal" },
      body: JSON.stringify(profile),
    });

    // Link listing to owner and mark verified.
    const table = kind === "gym" ? "gyms" : "shops";
    await svcJson(`/rest/v1/${table}?id=eq.${enc(listing.id)}`, {
      method: "PATCH",
      headers: { "Prefer": "return=minimal" },
      body: JSON.stringify({
        claimed_by: ownerId,
        verification_status: "verified",
        updated_at: now,
      }),
    });

    await svcJson(`/rest/v1/claims?id=eq.${enc(claimId)}`, {
      method: "PATCH",
      headers: { "Prefer": "return=minimal" },
      body: JSON.stringify({
        status: "approved",
        gym_id: kind === "gym" ? listing.id : null,
        reviewed_by: actor.id,
        reviewed_at: now,
      }),
    });
    await audit(actor, resend ? "claim_invite_resent" : "claim_approved_invited", claim, {
      gym_slug: claim.gym_slug,
      listing_kind: kind,
      listing_name: listing.name,
      claimant_email: email,
      email_kind: emailKind,
    });
    return json(req, {
      ok: true,
      status: "approved",
      resent: resend,
      email_kind: emailKind,
      listing: listing.name,
      kind,
      message: resend
        ? `Fresh set-password link emailed to ${email} (valid 24 hours).`
        : `Invite emailed to ${email} (valid 24 hours). ${listing.name} is now linked to them.`,
    });
  } catch (e) {
    await revert();
    return json(req, { error: String((e as Error).message || e) }, 502);
  }
}
Deno.serve(async (req: Request) => {
  try { return await handle(req); } catch (e) {
    return json(req, { error: String((e as Error).message || e) }, 500);
  }
});
