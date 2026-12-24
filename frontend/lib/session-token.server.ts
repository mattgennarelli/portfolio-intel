import { serverSupabase } from "./supabase-server";

/** The same token for Server Components and route handlers, read from cookies. */
export async function sessionToken(): Promise<string | undefined> {
  return (await (await serverSupabase())?.auth.getSession())?.data.session?.access_token;
}
