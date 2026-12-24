import { type CookieOptions, createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { decide } from "@/lib/access";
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

export async function middleware(request: NextRequest) {
  return DEMO_MODE ? demo(request) : ownerOnly(request);
}

function demo(request: NextRequest) {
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

async function ownerOnly(request: NextRequest) {
  let response = NextResponse.next({ request });
  let userId: string | undefined;

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (url && key) {
    const supabase = createServerClient(url, key, {
      cookies: {
        getAll: () => request.cookies.getAll(),
        // Refreshed tokens go to both the current request and the browser.
        setAll: (list: { name: string; value: string; options: CookieOptions }[]) => {
          list.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          list.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
        },
      },
    });
    userId = (await supabase.auth.getUser()).data.user?.id;
  }

  const decision = decide({
    pathname: request.nextUrl.pathname,
    userId,
    ownerId: process.env.APP_USER_ID,
    nodeEnv: process.env.NODE_ENV,
  });
  if (decision === "allow") return response;
  if (decision === "login") return NextResponse.redirect(new URL("/auth/login", request.url));
  const status = decision === "unauthorized" ? 401 : 403;
  return NextResponse.json({ error: status === 401 ? "Sign in required" : "Not allowed" }, { status });
}

export const config = {
  matcher: ["/((?!_next/|favicon.ico).*)"],
};
