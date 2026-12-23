import { NextResponse, type NextRequest } from "next/server";
import { DEMO_MODE } from "@/lib/demo-mode";

// Pages that are stubs, or have nothing to show in the saved snapshot.
const HIDDEN_IN_DEMO = [
  "/watchlist",
  "/events",
  "/alerts",
  "/scenarios",
  "/settings",
  "/auth",
  "/holdings",
];

export function middleware(request: NextRequest) {
  if (!DEMO_MODE) return NextResponse.next();

  const { pathname } = request.nextUrl;
  // The demo has no server-side actions at all: no chat, no writes, no webhooks.
  if (pathname === "/api" || pathname.startsWith("/api/")) {
    return NextResponse.json({ error: "Disabled in the read-only demo" }, { status: 403 });
  }
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new NextResponse("The demo is read-only", { status: 405 });
  }
  if (pathname === "/" || HIDDEN_IN_DEMO.some((p) => pathname === p || pathname.startsWith(`${p}/`))) {
    return NextResponse.redirect(new URL("/advisor", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/|favicon.ico).*)"],
};
