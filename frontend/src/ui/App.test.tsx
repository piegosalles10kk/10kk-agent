import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { App } from "./App";

afterEach(() => {
  cleanup();
});

describe("Command Center shell", () => {
  it("test_user_can_open_command_center", () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: "Command Center" })).toBeInTheDocument();
    expect(screen.getByText("Service Status")).toBeInTheDocument();
  });

  it("test_sidebar_has_all_main_modules", () => {
    render(<App />);

    [
      "Command Center",
      "Organization",
      "Canvas",
      "Teams & Chats",
      "ITIL",
      "Scheduler",
      "Budget",
      "Observability",
      "Settings"
    ].forEach((label) => {
      const navigation = screen.getByRole("navigation", { name: "Main modules" });
      expect(within(navigation).getByRole("button", { name: label })).toBeInTheDocument();
    });
  });

  it("navigates between base modules", async () => {
    const user = userEvent.setup();
    render(<App />);

    const navigation = screen.getByRole("navigation", { name: "Main modules" });
    await user.click(within(navigation).getByRole("button", { name: "Organization" }));

    expect(screen.getByRole("heading", { name: "Organization", level: 2 })).toBeInTheDocument();
  });
});
