import assert from "node:assert/strict";
import { test } from "node:test";
import { bearerToken, decide } from "../lib/access.ts";

const ownerId = "11111111-1111-1111-1111-111111111111";
const stranger = "22222222-2222-2222-2222-222222222222";
const API_ROUTES = ["/api/chat", "/api/profile", "/api/theses/regenerate", "/api/alerts"];

test("API routes need the owner's session, in every environment", () => {
  for (const pathname of API_ROUTES) {
    for (const nodeEnv of ["production", "development"]) {
      assert.equal(decide({ pathname, ownerId, nodeEnv }), "unauthorized");
      assert.equal(decide({ pathname, ownerId, nodeEnv, userId: stranger }), "forbidden");
      assert.equal(decide({ pathname, ownerId, nodeEnv, userId: ownerId }), "allow");
    }
  }
});

test("nobody is the owner when APP_USER_ID is unset", () => {
  assert.equal(decide({ pathname: "/api/chat", userId: stranger, nodeEnv: "production" }), "forbidden");
});

test("pages send everyone else to sign in", () => {
  assert.equal(decide({ pathname: "/advisor", ownerId, nodeEnv: "production" }), "login");
  assert.equal(decide({ pathname: "/advisor", ownerId, nodeEnv: "production", userId: stranger }), "login");
  assert.equal(decide({ pathname: "/auth/login", ownerId, nodeEnv: "production" }), "allow");
});

test("the dev token never comes out of a production build", () => {
  assert.equal(bearerToken(undefined, "production"), undefined);
  assert.equal(bearerToken(undefined, "development"), "dev");
  assert.equal(bearerToken("session-token", "production"), "session-token");
});
