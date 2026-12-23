import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { requireOwner } from "@/lib/require-owner";

export async function POST(req: Request) {
  const denied = await requireOwner();
  if (denied) return denied;
  const { ticker, account_id } = await req.json();
  if (!ticker || !account_id) {
    return NextResponse.json({ error: "ticker and account_id required" }, { status: 400 });
  }
  try {
    const data = await apiFetch(`/theses/${ticker}/regenerate?account_id=${account_id}`, {
      method: "POST",
    });
    return NextResponse.json(data);
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}
