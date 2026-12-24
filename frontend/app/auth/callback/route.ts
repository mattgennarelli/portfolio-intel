import { NextResponse } from "next/server";
import { serverSupabase } from "@/lib/supabase-server";

// The magic link lands here; trade its one-time code for session cookies.
export async function GET(req: Request) {
  const url = new URL(req.url);
  const code = url.searchParams.get("code");
  const supabase = await serverSupabase();
  if (code && supabase) {
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) return NextResponse.redirect(new URL("/advisor", url));
  }
  return NextResponse.redirect(new URL("/auth/login", url));
}
