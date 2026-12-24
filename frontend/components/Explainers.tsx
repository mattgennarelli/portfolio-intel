// One wording for the two ideas, so a HOLD rating next to a TRIM action reads correctly.
export const STOCK_RATING_HELP =
  "Stock rating: what the factor model thinks of the stock or fund. For stocks you hold, it also weighs how far you are from target.";
export const PORTFOLIO_ACTION_HELP =
  "Portfolio action: what would move your portfolio toward its target mix, so a stock rated HOLD can still be trimmed.";

export function Help({ text }: { text: string }) {
  return <p className="mt-1 text-xs text-text-muted">{text}</p>;
}

export function ThesisDisclaimer() {
  return (
    <p className="text-xs text-text-muted">
      AI-generated from filing metadata and factor scores. May include unsourced background knowledge.
    </p>
  );
}
