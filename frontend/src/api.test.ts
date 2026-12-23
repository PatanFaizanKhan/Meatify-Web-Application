import { describe, expect, it } from "vitest";
import { resolveApiBaseUrl } from "./api";

describe("API base URL resolution", () => {
  it("uses the deployed API when production configuration is missing", () => {
    expect(resolveApiBaseUrl(undefined, true)).toBe(
      "https://meatify-web-application.onrender.com",
    );
    expect(resolveApiBaseUrl("  ", true)).toBe(
      "https://meatify-web-application.onrender.com",
    );
  });

  it("keeps relative API requests for local development", () => {
    expect(resolveApiBaseUrl(undefined, false)).toBe("");
  });

  it("prefers an explicitly configured API URL", () => {
    expect(resolveApiBaseUrl(" https://api.example.test ", true)).toBe(
      "https://api.example.test",
    );
  });
});
