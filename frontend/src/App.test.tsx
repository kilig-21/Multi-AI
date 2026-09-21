import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "./App";

afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("shows the execution mode returned by the backend", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: () => ({ execution_mode: "mock" }),
      }),
    );
    render(<App />);

    await waitFor(() => expect(screen.getByText("online")).toBeTruthy());
    expect(screen.getByText("mock")).toBeTruthy();
  });
});
