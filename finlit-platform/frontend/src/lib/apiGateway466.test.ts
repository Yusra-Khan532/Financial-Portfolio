// Task #466: an error that Cloudflare wrote (its JSON with a ray ID, or an empty / plain-text 502, 504 or 52x) is never shown to a member word for word; FinLit's
// own error bodies, whatever their status, are kept as the server sent them.
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, GATEWAY_DETAIL, apiGet, apiSend, errorBody, isGatewayBody } from "./api";

const cf = { type: "https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-5xx-errors/error-502/", title: "Error 502: Bad gateway", status: 502,
  detail: "The origin web server returned an invalid or incomplete response to Cloudflare.", ray_id: "a61a752dff71cc1a" };
const answer = (r: Response) => vi.stubGlobal("fetch", vi.fn(async () => r));
const caught = async (p: Promise<unknown>) => { try { await p; } catch (e) { return e as ApiError; } throw new Error("no error"); };
afterEach(() => vi.unstubAllGlobals());

describe("errors that are not FinLit's own (task #466)", () => {
  it("recognises Cloudflare's JSON and never FinLit's", () => {
    expect(isGatewayBody(cf)).toBe(true);
    expect(isGatewayBody({ detail: { status: "not_written", detail: "The summary could not be written just now." } })).toBe(false);
    expect(isGatewayBody(null)).toBe(false);
    expect(errorBody(cf)).toEqual({ status: "gateway", detail: GATEWAY_DETAIL });
  });

  it("apiSend and apiGet turn Cloudflare's answers into FinLit's sentence", async () => {
    answer(new Response(JSON.stringify(cf), { status: 502 }));
    expect((await caught(apiSend("POST", "/api/x", {}))).message).toBe(GATEWAY_DETAIL);
    answer(new Response("error code: 502", { status: 502, headers: { "Content-Type": "text/plain" } }));
    expect((await caught(apiSend("POST", "/api/x", {}))).body.status).toBe("gateway");
    answer(new Response("", { status: 524 }));
    const e = await caught(apiGet("/api/x"));
    expect([e.status, e.message]).toEqual([524, GATEWAY_DETAIL]);
  });

  it("keeps FinLit's own error, and an empty 500 or 503 as it was", async () => {
    answer(new Response(JSON.stringify({ detail: { status: "not_given", detail: "The exchange did not give the file to FinLit just now." } }), { status: 503, headers: { "Retry-After": "120" } }));
    const e = await caught(apiSend("POST", "/api/x", {}));
    expect([e.body.status, e.message, e.body.retryAfter]).toEqual(["not_given", "The exchange did not give the file to FinLit just now.", 120]);
    answer(new Response("", { status: 500 }));
    expect((await caught(apiGet("/api/x"))).message).toBe("HTTP 500");
  });
});
