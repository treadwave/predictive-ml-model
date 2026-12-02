import { describe, expect, it } from "vitest";
import { formatDate, formatPercent, formatResidual, formatRul } from "./format";

describe("display of prediction values", () => {
  it("shows a placeholder for a missing maintenance date", () => {
    expect(formatDate(null)).toBe("—");
  });
  it.each([[0, "0"], [12.49, "12"], [12.5, "13"]])("rounds RUL %s to %s", (value, expected) => {
    expect(formatRul(value)).toBe(expected);
  });
  it.each([[0, "0%"], [0.125, "13%"], [1, "100%"]])("formats probability %s as %s", (value, expected) => {
    expect(formatPercent(value)).toBe(expected);
  });
  it.each([[0, "0 п.п."], [0.126, "+13 п.п."], [-0.126, "-13 п.п."]])("preserves the residual sign for %s", (value, expected) => {
    expect(formatResidual(value)).toBe(expected);
  });
});
