import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { PasswordField } from "./PasswordField";

it("toggles visibility without submitting or changing the password", async () => {
  const user = userEvent.setup();
  const submit = vi.fn(event => event.preventDefault());
  render(<form onSubmit={submit}><PasswordField label="Пароль" name="password" /></form>);
  const input = screen.getByLabelText("Пароль");
  await user.type(input, "Secret pass! 123");
  expect(input).toHaveAttribute("type", "password");
  await user.click(screen.getByRole("button", { name: "Показать: пароль" }));
  expect(input).toHaveAttribute("type", "text");
  expect(screen.getByRole("button")).toHaveAttribute("aria-pressed", "true");
  await user.click(screen.getByRole("button", { name: "Скрыть: пароль" }));
  expect(input).toHaveAttribute("type", "password");
  expect(input).toHaveValue("Secret pass! 123");
  expect(submit).not.toHaveBeenCalled();
});

it("keeps password and confirmation visibility independent", async () => {
  const user = userEvent.setup();
  render(<><PasswordField label="Пароль" /><PasswordField label="Повторите пароль" /></>);
  await user.click(screen.getByRole("button", { name: "Показать: пароль" }));
  expect(screen.getByLabelText("Пароль")).toHaveAttribute("type", "text");
  expect(screen.getByLabelText("Повторите пароль")).toHaveAttribute("type", "password");
});

it("disables both entry and visibility control when disabled", () => {
  render(<PasswordField label="Пароль" disabled />);
  expect(screen.getByLabelText("Пароль")).toBeDisabled();
  expect(screen.getByRole("button")).toBeDisabled();
});
