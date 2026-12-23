import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { requireOwner } from "@/lib/require-owner";

export async function GET() {
  const denied = await requireOwner();
  if (denied) return denied;
  try {
    return NextResponse.json(await apiFetch("/alerts"));
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}
