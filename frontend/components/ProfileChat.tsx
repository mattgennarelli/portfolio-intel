import { ChatInterface } from "./ChatInterface";

export function ProfileChat() {
  return (
    <div>
      <p className="mb-4 text-sm text-text-muted">
        Tell me about your themes, risk tolerance, time horizon, or specific tickers. I&apos;ll summarize
        proposed updates for you to confirm.
      </p>
      <ChatInterface />
    </div>
  );
}
