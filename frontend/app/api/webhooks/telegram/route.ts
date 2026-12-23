import { NextResponse } from "next/server";
import { requireOwner } from "@/lib/require-owner";

// Phase 1.5: inbound Telegram commands (e.g., "/regenerate DEMA"). Stubbed here.
export async function POST(req: Request) {
  const denied = await requireOwner();
  if (denied) return denied;
  const payload = await req.json();
  console.log("telegram inbound:", payload);
  return NextResponse.json({ ok: true });
}
