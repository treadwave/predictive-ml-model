import { expect, it, vi } from "vitest";
import { api, ApiError } from "./api";
import { getToken, setSession } from "./session";
import { deferred } from "./test/helpers";

function login(token = "test-token") {
  setSession({ token, login: "operator", role: "employee" });
}

it("sends the session token and JSON credentials without altering the password", async () => {
  login();
  vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ id: 1 })));
  await api.createUser("operator", " Exact Password! 123 ");
  const [url, init] = vi.mocked(fetch).mock.calls[0];
  expect(url).toBe("/api/admin/users");
  expect(init?.method).toBe("POST");
  expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer test-token");
  expect(new Headers(init?.headers).get("Content-Type")).toBe("application/json");
  expect(JSON.parse(String(init?.body))).toEqual({ login: "operator", password: " Exact Password! 123 " });
});

it("does not send an Authorization header before login", async () => {
  vi.mocked(fetch).mockResolvedValue(new Response("{}"));
  await api.login("operator", "Password! 123");
  expect(new Headers(vi.mocked(fetch).mock.calls[0][1]?.headers).has("Authorization")).toBe(false);
});

it("clears the current session on a 401 response", async () => {
  login();
  vi.mocked(fetch).mockResolvedValue(new Response('{"detail":"Требуется вход"}', { status: 401 }));
  await expect(api.me()).rejects.toMatchObject({ status: 401, detail: "Требуется вход" });
  expect(getToken()).toBeNull();
  expect(localStorage.getItem("offtech.session")).toBeNull();
});

it("does not clear a newer session when an old request returns 401", async () => {
  login("old-token");
  const pending = deferred<Response>();
  vi.mocked(fetch).mockReturnValue(pending.promise);
  const result = api.me();
  const assertion = expect(result).rejects.toBeInstanceOf(ApiError);
  login("new-token");
  pending.resolve(new Response("{}", { status: 401 }));
  await assertion;
  expect(getToken()).toBe("new-token");
});

it("keeps the session after a 403 and reports the server's explanation", async () => {
  login();
  vi.mocked(fetch).mockResolvedValue(new Response('{"detail":"Недостаточно прав"}', { status: 403 }));
  await expect(api.listUsers()).rejects.toMatchObject({ status: 403, detail: "Недостаточно прав" });
  expect(getToken()).toBe("test-token");
});

it("supports password-reset responses without JSON content", async () => {
  vi.mocked(fetch).mockResolvedValue(new Response(null, { status: 204 }));
  await expect(api.resetPassword(2, "Password! 123")).resolves.toBeUndefined();
  expect(vi.mocked(fetch).mock.calls[0][1]?.method).toBe("PUT");
});

it("translates validation details into a readable error", async () => {
  vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ detail: [
    { msg: "Value error, Логин занят" }, { msg: "Пароль слишком короткий" },
  ] }), { status: 422 }));
  await expect(api.createUser("operator", "short")).rejects.toMatchObject({ detail: "Логин занят; Пароль слишком короткий" });
});

it("handles non-JSON server errors without hiding the HTTP status", async () => {
  vi.mocked(fetch).mockResolvedValue(new Response("<html>Unavailable</html>", { status: 503, statusText: "Service Unavailable" }));
  await expect(api.me()).rejects.toMatchObject({ status: 503, detail: "Service Unavailable" });
});
