import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api, ApiError, type ManagedUser } from "../api";
import { deferred } from "../test/helpers";
import { Users } from "./Users";

const employee: ManagedUser = { id: 2, login: "operator", role: "employee", is_active: true, created_at: "2026-01-01" };
const admin: ManagedUser = { ...employee, id: 1, login: "administrator", role: "admin" };

beforeEach(() => {
  vi.spyOn(api, "listUsers").mockResolvedValue([admin, employee]);
  vi.spyOn(api, "createUser").mockResolvedValue(employee);
  vi.spyOn(api, "resetPassword").mockResolvedValue(undefined);
  vi.spyOn(api, "setUserActive").mockResolvedValue({ ...employee, is_active: false });
});

async function openCreate() {
  const user = userEvent.setup();
  render(<Users />);
  await screen.findByText("operator");
  await user.click(screen.getByRole("button", { name: "Создать пользователя" }));
  await user.type(screen.getByLabelText(/^Логин/), "operator");
  return user;
}

async function fillPasswords(user: ReturnType<typeof userEvent.setup>, password: string, confirm = password) {
  await user.type(screen.getByLabelText("Пароль", { exact: true }), password);
  await user.type(screen.getByLabelText("Повторите пароль"), confirm);
  await user.click(screen.getByRole("button", { name: "Сохранить" }));
}

it("rejects mismatched passwords without sending a request", async () => {
  const user = await openCreate();
  await fillPasswords(user, "Correct-pass 123!", "Different-pass 123!");
  expect(screen.getByRole("alert")).toHaveTextContent("Пароли не совпадают");
  expect(api.createUser).not.toHaveBeenCalled();
});

it.each(["a".repeat(73), "я".repeat(37)])("rejects a password exceeding the encoded byte limit", async password => {
  const user = await openCreate();
  await fillPasswords(user, password);
  expect(screen.getByRole("alert")).toHaveTextContent("Пароль слишком длинный");
  expect(api.createUser).not.toHaveBeenCalled();
});

it("creates an account, prevents duplicate submission and clears the password form", async () => {
  const pending = deferred<ManagedUser>();
  vi.mocked(api.createUser).mockReturnValue(pending.promise);
  const user = await openCreate();
  const password = " Exact Password! 123 ";
  await fillPasswords(user, password);
  expect(api.createUser).toHaveBeenCalledExactlyOnceWith("operator", password);
  expect(screen.getByRole("button", { name: "Сохраняем…" })).toBeDisabled();
  pending.resolve(employee);
  expect(await screen.findByText("Пользователь operator создан.")).toBeInTheDocument();
  expect(screen.queryByLabelText("Пароль", { exact: true })).not.toBeInTheDocument();
  expect(api.listUsers).toHaveBeenCalledTimes(2);
});

it("shows a duplicate-login error and keeps the form available for correction", async () => {
  vi.mocked(api.createUser).mockRejectedValue(new ApiError(409, "Этот логин уже занят"));
  const user = await openCreate();
  await fillPasswords(user, "Correct-pass 123!");
  expect(await screen.findByRole("alert")).toHaveTextContent("Этот логин уже занят");
  expect(screen.getByRole("button", { name: "Сохранить" })).toBeEnabled();
});

it("cancels account creation without sending credentials", async () => {
  const user = await openCreate();
  await user.type(screen.getByLabelText("Пароль", { exact: true }), "Correct-pass 123!");
  await user.click(screen.getByRole("button", { name: "Отмена" }));
  expect(api.createUser).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "Создать пользователя" }));
  expect(screen.getByLabelText("Пароль", { exact: true })).toHaveValue("");
});

it("resets the selected user's password without creating an account", async () => {
  const user = userEvent.setup();
  render(<Users />);
  await user.click(await screen.findByRole("button", { name: "Сбросить пароль" }));
  await fillPasswords(user, "Replacement-pass 123!");
  expect(api.resetPassword).toHaveBeenCalledExactlyOnceWith(2, "Replacement-pass 123!");
  expect(api.createUser).not.toHaveBeenCalled();
  expect(await screen.findByText("Пароль пользователя operator изменён.")).toBeInTheDocument();
});

it.each([true, false])("requires confirmation before changing active=%s", async active => {
  vi.mocked(api.listUsers).mockResolvedValue([{ ...employee, is_active: active }]);
  vi.mocked(api.setUserActive).mockResolvedValue({ ...employee, is_active: !active });
  const user = userEvent.setup();
  render(<Users />);
  const label = active ? "Заблокировать" : "Разблокировать";
  await user.click(await screen.findByRole("button", { name: label }));
  expect(api.setUserActive).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "Отмена" }));
  expect(api.setUserActive).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: label }));
  await user.click(screen.getByRole("button", { name: "Подтвердить" }));
  expect(api.setUserActive).toHaveBeenCalledExactlyOnceWith(2, !active);
});

it("offers no reset or block controls for administrators", async () => {
  render(<Users />);
  const row = (await screen.findByText("administrator")).closest("tr")!;
  expect(within(row).queryByRole("button")).not.toBeInTheDocument();
  expect(within(row).getByText("Управление через сервер")).toBeInTheDocument();
});

it("shows a user-list failure and supports retry", async () => {
  vi.mocked(api.listUsers).mockRejectedValueOnce(new TypeError("Offline"));
  const user = userEvent.setup();
  render(<Users />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Нет связи с сервером");
  await user.click(screen.getByRole("button", { name: "Обновить" }));
  expect(await screen.findByText("operator")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
