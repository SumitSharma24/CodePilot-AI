import { afterEach, describe, expect, it, vi } from "vitest";

describe("API client base URL configuration", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  it("uses VITE_API_BASE_URL without trailing slash for API requests", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "https://codepilot-backend.example.com/");
    const mod = await import("./api");
    expect(mod.API_BASE_URL).toBe("https://codepilot-backend.example.com");
    expect(mod.apiClient.defaults.baseURL).toBe("https://codepilot-backend.example.com");
  });

  it("falls back to relative path when VITE_API_BASE_URL is empty", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    const mod = await import("./api");
    expect(mod.API_BASE_URL).toBe("");
    expect(mod.apiClient.defaults.baseURL).toBe("");
  });
});
