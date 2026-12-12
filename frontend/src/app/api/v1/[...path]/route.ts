import { type NextRequest, NextResponse } from "next/server";
import { backendFetch } from "@/lib/server/backend";
import { forbidden, isCrossSite } from "@/lib/server/csrf";

/** Same-origin proxy to the Django API: no CORS, tokens stay in httpOnly cookies.
 * The path is forwarded verbatim (Django requires the trailing slash). */
async function proxy(req: NextRequest) {
  if (isCrossSite(req)) return forbidden();
  const headers = new Headers();
  for (const h of ["content-type", "idempotency-key", "accept-language"]) {
    const v = req.headers.get(h);
    if (v) headers.set(h, v);
  }
  const hasBody = !["GET", "HEAD"].includes(req.method);
  const res = await backendFetch(`${req.nextUrl.pathname}${req.nextUrl.search}`, {
    method: req.method,
    headers,
    body: hasBody ? await req.arrayBuffer() : undefined,
  });
  if (res.status >= 300 && res.status < 400) return NextResponse.redirect(res.headers.get("location") ?? "/");
  const out = new Headers();
  for (const h of ["content-type", "content-disposition"]) {
    const v = res.headers.get(h);
    if (v) out.set(h, v);
  }
  return new NextResponse(res.status === 204 ? null : res.body, { status: res.status, headers: out });
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
