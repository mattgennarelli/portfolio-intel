import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { requireOwner } from "@/lib/require-owner";

export async function GET() {
  const denied = await requireOwner();
  if (denied) return denied;
  try {
    return NextResponse.json(await apiFetch("/profile"));
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}

export async function PATCH(req: Request) {
  const denied = await requireOwner();
  if (denied) return denied;
  const body = await req.json();
  try {
    return NextResponse.json(await apiFetch("/profile", { method: "PATCH", body }));
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}
