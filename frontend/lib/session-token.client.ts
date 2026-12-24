import { supabaseClient } from "./supabase";

/** The signed-in user's Supabase access token, read in the browser. */
export async function sessionToken(): Promise<string | undefined> {
  if (typeof window === "undefined" || !process.env.NEXT_PUBLIC_SUPABASE_URL) return undefined;
  return (await supabaseClient().auth.getSession()).data.session?.access_token;
}
