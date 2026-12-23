import { anthropic } from "@ai-sdk/anthropic";
import { streamText } from "ai";
import { requireOwner } from "@/lib/require-owner";

export const runtime = "edge";
export const dynamic = "force-dynamic";

const SYSTEM = `You are the user's personal portfolio assistant for the portfolio-intel platform.
Answer briefly. Ground claims in the data provided. Do not give investment advice.
When the user asks to update profile (themes, risk tolerance, constraints, conviction),
summarize the proposed change so they can confirm in the dashboard.`;

export async function POST(req: Request) {
  const denied = await requireOwner();
  if (denied) return denied;
  const { messages } = await req.json();
  const result = streamText({
    model: anthropic(process.env.ANTHROPIC_MODEL || "claude-sonnet-4-6"),
    system: SYSTEM,
    messages,
    maxTokens: 2048,
    providerOptions: {
      anthropic: {
        cacheControl: { type: "ephemeral" },
      },
    },
  });
  return result.toDataStreamResponse();
}
