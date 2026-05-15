import { ReactNode } from "react";

export function Tooltip({
  content,
  children,
  side = "top",
}: {
  content: ReactNode;
  children: ReactNode;
  side?: "top" | "bottom";
}) {
  if (!content) return <>{children}</>;
  const sidePos =
    side === "top"
      ? "bottom-full left-1/2 -translate-x-1/2 mb-1"
      : "top-full left-1/2 -translate-x-1/2 mt-1";
  return (
    <span className="group relative inline-block">
      {children}
      <span
        role="tooltip"
        className={`pointer-events-none absolute z-50 ${sidePos} hidden whitespace-nowrap rounded border border-white/10 bg-bg-card px-2 py-1 text-xs text-text shadow-lg group-hover:block`}
      >
        {content}
      </span>
    </span>
  );
}
