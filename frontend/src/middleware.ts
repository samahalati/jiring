import { type NextRequest, NextResponse } from "next/server";

const PUBLIC = new Set(["/login", "/welcome"]);

/** Cheap gate: no session cookie → /welcome for the front door, /login (with `next`) for anything
 * deeper such as an invite link. (The API re-checks the token on every call.) */
export function middleware(req: NextRequest) {
  const loggedIn = req.cookies.has("refresh") || req.cookies.has("access");
  const { pathname, search } = req.nextUrl;
  if (!loggedIn && pathname === "/") return NextResponse.redirect(new URL("/welcome", req.url));
  if (!loggedIn && !PUBLIC.has(pathname)) {
    const url = new URL("/login", req.url);
    url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  }
  if (loggedIn && PUBLIC.has(pathname)) return NextResponse.redirect(new URL("/", req.url));
  return NextResponse.next();
}

export const config = { matcher: ["/((?!api|_next|favicon.ico|.*\\..*).*)"] };
