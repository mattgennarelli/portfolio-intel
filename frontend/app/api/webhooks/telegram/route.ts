import { NextResponse } from "next/server";

// Phase 1.5: inbound Telegram commands (e.g., "/regenerate PLTR"). Stubbed here.
export async function POST(req: Request) {
  const payload = await req.json();
  console.log("telegram inbound:", payload);
  return NextResponse.json({ ok: true });
}
