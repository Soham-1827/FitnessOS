import { afterEach, describe, expect, it, vi } from "vitest";
import { buildUrl, request } from "./client";
import { ApiError, isUnreachable } from "./errors";

const respond = (status: number, body: unknown) =>
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(typeof body === "string" ? body : JSON.stringify(body), { status })),
  );

const failure = async (run: Promise<unknown>) => {
  const error = await run.then(() => null, (reason: unknown) => reason);
  if (!(error instanceof ApiError)) throw new Error("expected an ApiError");
  return error;
};

afterEach(() => vi.unstubAllGlobals());

describe("request", () => {
  it("unwraps the envelope", async () => {
    respond(200, { success: true, data: [], error: null, meta: { total: 0, limit: 5, offset: 0 } });
    expect(await request("get", "/api/workouts", { query: { limit: 5 } })).toMatchObject({ data: [], meta: { total: 0 } });
  });

  it("carries the code, message and hints of a refusal", async () => {
    respond(422, {
      success: false,
      data: null,
      error: { code: "not_understood", message: "Could not read that.", hints: ["drank 500ml water"] },
    });
    const error = await failure(request("post", "/api/quick-add", { body: { text: "?" } }));
    expect(error).toMatchObject({ code: "not_understood", status: 422, hints: ["drank 500ml water"] });
  });

  it("tells a dead API from a failing one", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))));
    expect(isUnreachable(await failure(request("get", "/api/today")))).toBe(true);

    respond(500, { success: false, error: { code: "internal_error", message: "Something went wrong.", hints: [] } });
    expect(isUnreachable(await failure(request("get", "/api/today")))).toBe(false);
  });

  it("survives answers that are not ours", async () => {
    respond(502, "<html>Bad gateway</html>");
    expect((await failure(request("get", "/api/today"))).code).toBe("bad_response");
    respond(200, "not json");
    expect((await failure(request("get", "/api/today"))).code).toBe("bad_response");
  });
});

describe("buildUrl", () => {
  it("fills the path, encodes it and skips empty query values", () => {
    expect(buildUrl("/api/checkins/{day}", { day: "2026/12" }, {})).toMatch(/\/api\/checkins\/2026%2F12$/);
    expect(buildUrl("/api/trends", undefined, { days: 30, extra: null })).toMatch(/\/api\/trends\?days=30$/);
  });

  it("refuses a missing path value", () => {
    expect(() => buildUrl("/api/water/{log_id}", {}, {})).toThrow("log_id");
  });
});
