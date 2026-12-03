import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";
import { setSession } from "../session";

beforeEach(() => {
  // Every network response must be specified by the test. No real API or DB.
  vi.stubGlobal("fetch", vi.fn(() => {
    throw new Error("Unexpected fetch: mock the API response in this test");
  }));
});

afterEach(() => {
  cleanup();
  setSession(null);
  localStorage.clear();
});
