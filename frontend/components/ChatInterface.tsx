"use client";

import { useChat } from "ai/react";

export function ChatInterface() {
  const { messages, input, handleInputChange, handleSubmit, isLoading } = useChat({ api: "/api/chat" });

  return (
    <div className="flex flex-col gap-4">
      <div className="space-y-3">
        {messages.map((m) => (
          <div
            key={m.id}
            className={
              m.role === "user"
                ? "ml-auto max-w-xl rounded bg-accent-blue/20 p-3 text-sm"
                : "max-w-xl rounded border border-white/10 bg-bg-card p-3 text-sm"
            }
          >
            {m.content}
          </div>
        ))}
      </div>
      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          value={input}
          onChange={handleInputChange}
          placeholder="Ask about your portfolio, update profile, etc."
          className="flex-1 rounded border border-white/10 bg-bg-card p-2 text-sm"
        />
        <button disabled={isLoading} className="rounded bg-accent-blue/80 px-4 text-sm font-medium text-bg disabled:opacity-50">
          {isLoading ? "…" : "Send"}
        </button>
      </form>
    </div>
  );
}
