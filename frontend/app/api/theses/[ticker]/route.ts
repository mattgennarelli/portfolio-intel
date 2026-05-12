import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";

export async function GET(_req: Request, { params }: { params: Promise<{ ticker: string }> }) {
  const { ticker } = await params;
  try {
    const data = await apiFetch(`/theses/${ticker}`);
    return NextResponse.json(data);
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}
