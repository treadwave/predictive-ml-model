import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { expect, it, vi } from "vitest";
import { App } from "./App";
import { api, type User } from "./api";
import { setSession } from "./session";
import { deferred } from "./test/helpers";

// Keep the real route guards and session store; unrelated pages are test doubles.
vi.mock("./pages/EquipmentList", () => ({ EquipmentList: () => <h1>Рабочий раздел</h1> }));
vi.mock("./pages/EquipmentCard", () => ({ EquipmentCard: () => <h1>Карточка</h1> }));
vi.mock("./pages/Alerts", () => ({ Alerts: () => <h1>Алерты</h1> }));
vi.mock("./pages/Users", () => ({ Users: () => <h1>Управление пользователями</h1> }));

function open(path = "/admin/users") {
  render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
}

it("redirects an anonymous visitor from a protected URL to login", async () => {
  open();
  expect(await screen.findByRole("heading", { name: "Вход" })).toBeInTheDocument();
  expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
});

it("checks the stored session before displaying protected content and trusts the server role", async () => {
  setSession({ token: "token", login: "operator", role: "admin" });
  const pending = deferred<User>();
  vi.spyOn(api, "me").mockReturnValue(pending.promise);
  open();
  expect(screen.getByRole("status")).toHaveTextContent("Проверяем сессию");
  expect(screen.queryByRole("heading", { name: "Управление пользователями" })).not.toBeInTheDocument();
  pending.resolve({ id: 2, login: "operator", role: "employee", is_active: true });
  expect(await screen.findByRole("heading", { name: "Рабочий раздел" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Пользователи" })).not.toBeInTheDocument();
});

it("lets a verified admin open user management and log out", async () => {
  setSession({ token: "token", login: "administrator", role: "admin" });
  vi.spyOn(api, "me").mockResolvedValue({ id: 1, login: "administrator", role: "admin", is_active: true });
  const user = userEvent.setup();
  open();
  expect(await screen.findByRole("heading", { name: "Управление пользователями" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Пользователи" })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Выйти" }));
  expect(await screen.findByRole("heading", { name: "Вход" })).toBeInTheDocument();
});

it("keeps protected pages hidden after a verification failure and allows retry", async () => {
  setSession({ token: "token", login: "operator", role: "employee" });
  vi.spyOn(api, "me").mockRejectedValueOnce(new TypeError("Offline"))
    .mockResolvedValue({ id: 2, login: "operator", role: "employee", is_active: true });
  const user = userEvent.setup();
  open("/");
  expect(await screen.findByRole("alert")).toHaveTextContent("Не удалось проверить сессию");
  expect(screen.queryByRole("heading", { name: "Рабочий раздел" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Повторить" }));
  expect(await screen.findByRole("heading", { name: "Рабочий раздел" })).toBeInTheDocument();
});
