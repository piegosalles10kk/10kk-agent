import { cleanup, render, screen, fireEvent, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import OnboardingView from "./OnboardingView";

describe("OnboardingView", () => {
  afterEach(() => {
    cleanup();
  });

  const mockApi = {
    getStatus: async () => ({
      needs_onboarding: true,
      has_llm: true,
      org_count: 0,
      agent_count: 0
    }),
    generateBlueprint: async (desc: string) => ({
      org_name: "Test AI Corp",
      departments: [
        {
          name: "Operations",
          teams: [
            { name: "Core", agents: ["Manager"] }
          ]
        }
      ]
    })
  };

  it("renders the onboarding welcome screen", () => {
    render(<OnboardingView api={mockApi as any} />);
    expect(screen.getByText(/O que sua empresa faz/i)).toBeInTheDocument();
  });

  it("generates blueprint after description input", async () => {
    render(<OnboardingView api={mockApi as any} />);
    
    const textarea = screen.getByPlaceholderText(/Ex: Uma agência/i);
    fireEvent.change(textarea, { target: { value: "Software Company" } });
    
    const nextBtn = screen.getByRole("button");
    fireEvent.click(nextBtn);
    
    expect(await screen.findByText("Test AI Corp")).toBeInTheDocument();
    expect(screen.getByText(/OPERATIONS/i)).toBeInTheDocument();
  });
});
