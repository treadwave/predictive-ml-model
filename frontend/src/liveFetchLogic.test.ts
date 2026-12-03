import { describe, expect, it } from "vitest";
import { isSame, nextDelay } from "./liveFetchLogic";

describe("retry delay", () => {
  it("starts at the base delay and doubles after failures", () => {
    expect([0, 1, 2, 3].map(n => nextDelay(5_000, n))).toEqual([5_000, 10_000, 20_000, 40_000]);
  });
  it("caps repeated failures and returns to base after the counter resets", () => {
    expect(nextDelay(5_000, 20)).toBe(60_000);
    expect(nextDelay(5_000, 0)).toBe(5_000);
  });
  it("supports a custom cap without reducing a longer base interval", () => {
    expect(nextDelay(1_000, 10, 8_000)).toBe(8_000);
    expect(nextDelay(90_000, 1)).toBe(90_000);
  });
});

describe("comparison of refreshed API data", () => {
  it("recognizes unchanged nested data from a new response", () => {
    expect(isSame([{ id: 1, sensors: { s2: 12 } }], [{ id: 1, sensors: { s2: 12 } }])).toBe(true);
  });
  it("detects changed readings and removed records", () => {
    expect(isSame([{ s2: 12 }], [{ s2: 13 }])).toBe(false);
    expect(isSame([{ id: 1 }], [])).toBe(false);
  });
});
