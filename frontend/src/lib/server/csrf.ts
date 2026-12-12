import "server-only";

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

/**
 * Defence in depth on top of SameSite=Lax cookies: refuse state-changing requests that the browser
 * says came from another origin (or a sibling subdomain, which SameSite does not stop).
 * `Sec-Fetch-Site` is sent by every modern browser; `Origin` covers the rest. Non-browser callers
 * (curl, server-to-server) send neither header and are unaffected - they have no ambient cookies.
 */
export function isCrossSite(req: Request): boolean {
  if (SAFE.has(req.method)) return false;
  const site = req.headers.get("sec-fetch-site");
  if (site) return site !== "same-origin" && site !== "none";
  const origin = req.headers.get("origin");
  if (!origin) return false;
  try {
    return new URL(origin).host !== (req.headers.get("x-forwarded-host") ?? req.headers.get("host"));
  } catch {
    return true;
  }
}

export const forbidden = () => Response.json({ error: { code: "cross_site", message: "درخواست از مبدأ نامعتبر", details: null } }, { status: 403 });
