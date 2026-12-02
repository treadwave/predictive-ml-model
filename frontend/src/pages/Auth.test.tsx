import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { expect, it, vi } from "vitest";
import { api, ApiError, type AuthResponse } from "../api";
import { getToken } from "../session";
import { deferred } from "../test/helpers";
import { AuthPage } from "./Auth";

function renderAuth() {
  render(<MemoryRouter initialEntries={["/login"]}><Routes>
    <Route path="/login" element={<AuthPage />} />
    <Route path="/" element={<h1>Рабочий раздел</h1>} />
    <Route path="/admin/users" element={<h1>Админка</h1>} />
  </Routes></MemoryRouter>);
}

async function enterCredentials() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Логин"), "operator");
  await user.type(screen.getByLabelText("Пароль"), "Exact Password! 123");
  await user.click(screen.getByRole("button", { name: "Войти" }));
  return user;
}

it.each([ ["admin", "Админка"], ["employee", "Рабочий раздел"] ] as const)("logs in %s and routes to its home", async (role, heading) => {
  const pending = deferred<AuthResponse>();
  const login = vi.spyOn(api, "login").mockReturnValue(pending.promise);
  renderAuth();
  await enterCredentials();
  expect(login).toHaveBeenCalledExactlyOnceWith("operator", "Exact Password! 123");
  expect(screen.getByRole("button", { name: "Входим…" })).toBeDisabled();
  pending.resolve({ access_token: "test-token", token_type: "bearer", user: { id: 1, login: "operator", role, is_active: true } });
  expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
  expect(getToken()).toBe("test-token");
});

it.each([
  [new ApiError(401, "Неверный логин или пароль"), "Неверный логин или пароль"],
  [new TypeError("Failed to fetch"), "Нет связи с сервером"],
])("shows a login failure and allows retry: %s", async (error, message) => {
  vi.spyOn(api, "login").mockRejectedValue(error);
  renderAuth();
  await enterCredentials();
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(screen.getByRole("button", { name: "Войти" })).toBeEnabled();
  expect(getToken()).toBeNull();
});
