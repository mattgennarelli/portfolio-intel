import { redirect } from "next/navigation";

// Old per-ticker scoreboard view is folded into /advisor; redirect so old
// bookmarks land on the unified Portfolio surface.
export default function HoldingsRedirect() {
  redirect("/advisor");
}
