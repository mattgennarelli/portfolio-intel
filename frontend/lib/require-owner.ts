import { isOwner } from "./access";
import { serverSupabase } from "./supabase-server";

/**
 * Call first in every API route handler. The middleware checks too; this keeps
 * a route safe if the middleware is ever skipped or its matcher changes.
 */
export async function requireOwner(): Promise<Response | null> {
  const supabase = await serverSupabase();
  const userId = supabase ? (await supabase.auth.getUser()).data.user?.id : undefined;
  if (!userId) return Response.json({ error: "Sign in required" }, { status: 401 });
  if (!isOwner(userId, process.env.APP_USER_ID)) {
    return Response.json({ error: "Not allowed" }, { status: 403 });
  }
  return null;
}
