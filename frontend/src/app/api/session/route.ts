import { NextResponse } from "next/server";
import { BACKEND, clearTokens, setTokens } from "@/lib/server/backend";
import { forbidden, isCrossSite } from "@/lib/server/csrf";

/** Login: exchange phone + OTP for tokens and park them in httpOnly cookies. */
export async function POST(req: Request) {
  if (isCrossSite(req)) return forbidden();
  const res = await fetch(`${BACKEND}/api/v1/auth/otp/verify/`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: await req.text(),
  });
  const data = await res.json();
  if (!res.ok) return NextResponse.json(data, { status: res.status });
  await setTokens(data);
  return NextResponse.json({ user: data.user });
}

export async function DELETE(req: Request) {
  if (isCrossSite(req)) return forbidden();
  await clearTokens();
  return new NextResponse(null, { status: 204 });
}
