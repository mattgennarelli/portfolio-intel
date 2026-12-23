// Who may do what outside demo mode. Kept free of imports so it can be tested with node.

export type Decision = "allow" | "unauthorized" | "forbidden" | "login";

export function isOwner(userId: string | undefined, ownerId: string | undefined): boolean {
  return !!userId && !!ownerId && userId.toLowerCase() === ownerId.toLowerCase();
}

export function decide(req: {
  pathname: string;
  userId?: string;
  ownerId?: string;
  nodeEnv?: string;
}): Decision {
  const isApi = req.pathname === "/api" || req.pathname.startsWith("/api/");
  if (req.pathname === "/auth" || req.pathname.startsWith("/auth/")) return "allow";
  if (isOwner(req.userId, req.ownerId)) return "allow";
  if (isApi) return req.userId ? "forbidden" : "unauthorized";
  // Local development may browse pages with the backend's dev token. API routes
  // never can: /api/chat spends money without going through the backend.
  if (req.nodeEnv === "development" && !req.userId) return "allow";
  return "login";
}

/** The bearer token to send to the backend. "dev" never leaves a production build. */
export function bearerToken(accessToken: string | undefined, nodeEnv: string | undefined): string | undefined {
  return accessToken ?? (nodeEnv === "development" ? "dev" : undefined);
}
