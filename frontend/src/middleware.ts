import { type NextRequest, NextResponse } from "next/server";

/** Cheap gate: no session cookie → /login. (The API re-checks the token on every call.) */
export function middleware(req: NextRequest) {
  const loggedIn = req.cookies.has("refresh") || req.cookies.has("access");
  const { pathname, search } = req.nextUrl;
  if (!loggedIn && pathname !== "/login") {
    const url = new URL("/login", req.url);
    url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }
  if (loggedIn && pathname === "/login") return NextResponse.redirect(new URL("/", req.url));
  return NextResponse.next();
}

export const config = { matcher: ["/((?!api|_next|favicon.ico|.*\\..*).*)"] };
