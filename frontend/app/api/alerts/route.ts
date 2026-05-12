import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";

export async function GET() {
  try {
    return NextResponse.json(await apiFetch("/alerts"));
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}
