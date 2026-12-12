import "server-only";
import { cookies } from "next/headers";

export const BACKEND = process.env.BACKEND_URL ?? "http://localhost:8000";
const SECURE = process.env.NODE_ENV === "production";
const opts = (maxAge: number) => ({ httpOnly: true, sameSite: "lax" as const, secure: SECURE, path: "/", maxAge });

/** Tokens live in httpOnly cookies: the browser JS never sees them (XSS cannot steal a session). */
export async function setTokens(t: { access: string; refresh?: string }) {
  const jar = await cookies();
  jar.set("access", t.access, opts(60 * 14));
  if (t.refresh) jar.set("refresh", t.refresh, opts(60 * 60 * 24 * 30));
}

export async function clearTokens() {
  const jar = await cookies();
  const refresh = jar.get("refresh")?.value;
  // Revoke server-side too; best effort (the cookie is cleared regardless).
  if (refresh)
    await fetch(`${BACKEND}/api/v1/auth/logout/`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ refresh }),
    }).catch(() => undefined);
  jar.delete("access");
  jar.delete("refresh");
}

async function refresh(): Promise<string | null> {
  const token = (await cookies()).get("refresh")?.value;
  if (!token) return null;
  const res = await fetch(`${BACKEND}/api/v1/auth/token/refresh/`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ refresh: token }),
  });
  if (!res.ok) return null;
  const data = (await res.json()) as { access: string; refresh?: string };
  await setTokens(data);
  return data.access;
}

/** Call the Django API on behalf of the logged-in user; transparently refreshes an expired access token once. */
export async function backendFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const send = async (access?: string) => {
    const headers = new Headers(init.headers);
    if (access) headers.set("authorization", `Bearer ${access}`);
    return fetch(`${BACKEND}${path}`, { ...init, headers, redirect: "manual", cache: "no-store" });
  };
  let res = await send((await cookies()).get("access")?.value);
  if (res.status === 401) {
    const fresh = await refresh();
    if (fresh) res = await send(fresh);
  }
  return res;
}
