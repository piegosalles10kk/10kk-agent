import { expect, test } from "@playwright/test";

async function createValidatedModel(page) {
  const providerResponse = await page.request.post("http://localhost:8000/api/settings/llm/providers", {
    data: {
      name: `Org E2E Provider ${Date.now()}`,
      provider_type: "custom_openai",
      api_key: "sk-test-e2e-123456",
      base_url: "http://mock-openai"
    }
  });
  const provider = await providerResponse.json();
  await page.request.post(`http://localhost:8000/api/settings/llm/providers/${provider.id}/validate`);
}

async function createOrganizationStack(page, suffix: string) {
  await createValidatedModel(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Organization" }).click();

  const organizationName = `10 KK E2E ${suffix}`;
  const departmentName = `QA ${suffix}`;
  const teamName = `Browser QA ${suffix}`;
  const roleName = `QA Manager ${suffix}`;
  const agentName = `QA Manager ${suffix}`;

  await page.getByLabel("Organization name").fill(organizationName);
  await page.getByRole("button", { name: "Create Organization" }).click();
  await expect(page.locator('select[name="organization_id"]')).toContainText(organizationName);
  await page.locator('select[name="organization_id"]').selectOption({ label: organizationName });
  await page.getByLabel("Department name").fill(departmentName);
  await page.getByRole("button", { name: "Create Department" }).click();
  const tree = page.getByLabel("Organization tree");
  await expect(tree.getByText(departmentName, { exact: true })).toBeVisible();

  await page.getByLabel("Team name").fill(teamName);
  await page.getByRole("button", { name: "Create Team" }).click();
  await expect(tree.getByText(teamName)).toBeVisible();

  await page.getByLabel("Role name").fill(roleName);
  await page.getByRole("button", { name: "Create Role" }).click();
  await expect(page.locator('select[name="role_id"]')).toContainText(roleName);

  await page.getByLabel("Agent name").fill(agentName);
  await page.getByRole("button", { name: "Create Agent" }).click();
  await expect(tree.getByText(`${agentName} / ${roleName}`)).toBeVisible();

  return { organizationName, departmentName, teamName, roleName, agentName };
}

async function findStackIds(page, stack: { organizationName: string; departmentName: string; teamName: string; agentName: string }) {
  const organizations = await (await page.request.get("http://localhost:8000/api/organizations")).json();
  const departments = await (await page.request.get("http://localhost:8000/api/departments")).json();
  const teams = await (await page.request.get("http://localhost:8000/api/teams")).json();
  const agents = await (await page.request.get("http://localhost:8000/api/agents")).json();
  return {
    organization: organizations.find((item) => item.name === stack.organizationName),
    department: departments.find((item) => item.name === stack.departmentName),
    team: teams.find((item) => item.name === stack.teamName),
    agent: agents.find((item) => item.name === stack.agentName)
  };
}

test("test_user_can_open_command_center", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Command Center" })).toBeVisible();
  await expect(page.getByText("Service Status")).toBeVisible();
});

test("test_sidebar_has_all_main_modules", async ({ page }) => {
  await page.goto("/");

  for (const label of [
    "Command Center",
    "Organization",
    "Canvas",
    "Teams & Chats",
    "ITIL",
    "Scheduler",
    "Budget",
    "Observability",
    "Settings"
  ]) {
    await expect(page.getByRole("button", { name: label })).toBeVisible();
  }
});

test("test_user_opens_llm_settings", async ({ page }) => {
  await page.goto("/");

  await page.getByRole("button", { name: "Settings" }).click();

  await expect(page.getByRole("heading", { name: "LLM Providers" })).toBeVisible();
});

test("test_user_configures_mock_provider", async ({ page }) => {
  await page.goto("/");

  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("button", { name: "Add Provider" }).click();
  await page.getByLabel("Provider type").selectOption("custom_openai");
  await page.getByLabel("Name").fill(`Mock Provider ${Date.now()}`);
  await page.getByLabel("API key").fill("sk-test-e2e-123456");
  await page.getByLabel("Base URL").fill("http://mock-openai");
  await page.getByRole("button", { name: "Save Provider" }).click();

  await expect(page.getByText("sk-t...3456").first()).toBeVisible();
});

test("test_user_validates_provider_and_sees_models", async ({ page }) => {
  await page.goto("/");

  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("button", { name: "Add Provider" }).click();
  const providerName = `Mock Provider ${Date.now()}`;
  await page.getByLabel("Provider type").selectOption("custom_openai");
  await page.getByLabel("Name").fill(providerName);
  await page.getByLabel("API key").fill("sk-test-e2e-123456");
  await page.getByLabel("Base URL").fill("http://mock-openai");
  await page.getByRole("button", { name: "Save Provider" }).click();
  const providerCard = page.locator("article").filter({ hasText: providerName });

  await providerCard.getByRole("button", { name: "Validate" }).click();
  await expect(providerCard.getByText("custom-default")).toBeVisible();
  await providerCard.getByRole("button", { name: /Default/ }).click();

  await expect(providerCard.getByRole("button", { name: /Default/ }).first()).toBeVisible();
});

test("test_user_creates_organization_department_team_role_agent", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await expect(page.locator('select[name="organization_id"]')).toContainText(stack.organizationName);
  const tree = page.getByLabel("Organization tree");
  await expect(tree.getByText(stack.departmentName, { exact: true })).toBeVisible();
  await expect(tree.getByText(stack.teamName, { exact: true })).toBeVisible();
  await expect(tree.getByText(`${stack.agentName} / ${stack.roleName}`)).toBeVisible();
});

test("test_organization_tree_updates_after_agent_creation", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  const tree = page.getByLabel("Organization tree");
  await expect(tree.getByRole("heading", { name: "Organization Tree" })).toBeVisible();
  await expect(tree.getByText(stack.departmentName, { exact: true })).toBeVisible();
  await expect(tree.getByText(stack.teamName, { exact: true })).toBeVisible();
  await expect(tree.getByText(`${stack.agentName} / ${stack.roleName}`)).toBeVisible();
});

test("test_user_sets_agent_supervisor", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);
  const subordinateName = `Browser Tester ${suffix}`;

  await page.getByLabel("Agent name").fill(subordinateName);
  await page.getByRole("button", { name: "Create Agent" }).click();
  await expect(page.getByLabel("Organization tree").getByText(`${subordinateName} / ${stack.roleName}`)).toBeVisible();

  await page.locator('select[name="supervisor_agent_id"]').selectOption({ label: stack.agentName });
  await page.locator('select[name="subordinate_agent_id"]').selectOption({ label: subordinateName });
  await page.getByRole("button", { name: "Set Supervisor" }).click();

  await expect(page.getByText("1 supervisor relations")).toBeVisible();
});

test("test_user_sends_message_to_agent", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Teams & Chats" }).click();
  await page.locator('select[name="agent_id"]').first().selectOption({ label: stack.agentName });
  await page.getByRole("button", { name: "Open Agent Chat" }).click();
  await page.getByPlaceholder("Message").fill("Run smoke tests");
  await page.getByRole("button", { name: "Send" }).click();

  const chat = page.getByLabel("Operational chat");
  await expect(chat.getByText("Run smoke tests").first()).toBeVisible();
  await expect(chat.getByText(/received your instruction/).first()).toBeVisible();
});

test("test_user_trains_agent", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Teams & Chats" }).click();
  await page.locator('select[name="agent_id"]').last().selectOption({ label: stack.agentName });
  await page.getByRole("button", { name: "Start Training" }).click();
  await page.getByPlaceholder("Training note").fill("Always ask for URL scope");
  await page.getByRole("button", { name: "Add Note" }).click();
  await page.getByRole("button", { name: "Summarize Training" }).click();

  const training = page.getByLabel("Training chat");
  await expect(training.getByText("Prompt v1", { exact: true }).first()).toBeVisible();
});

test("test_training_creates_prompt_version", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Teams & Chats" }).click();
  await page.locator('select[name="agent_id"]').last().selectOption({ label: stack.agentName });
  await page.getByRole("button", { name: "Start Training" }).click();
  await page.getByPlaceholder("Training note").fill("Report browser evidence clearly");
  await page.getByRole("button", { name: "Add Note" }).click();
  await page.getByRole("button", { name: "Summarize Training" }).click();

  await expect(page.getByLabel("Training chat").getByText("Training summary: Report browser evidence clearly").first()).toBeVisible();
});

test("test_user_sets_weekly_budget", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Budget" }).click();
  await page.locator('select[name="organization_id"]').selectOption({ label: stack.organizationName });
  await page.getByLabel("Weekly token limit").fill("5000000");
  await page.getByLabel("Emergency reserve").fill("250000");
  await page.getByRole("button", { name: "Set Weekly Budget" }).click();

  await expect(page.getByText("5,000,000").first()).toBeVisible();
});

test("test_llm_usage_updates_budget_dashboard", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Budget" }).click();
  await page.locator('select[name="organization_id"]').selectOption({ label: stack.organizationName });
  await page.getByRole("button", { name: "Set Weekly Budget" }).click();
  await page.locator('select[name="agent_id"]').selectOption({ label: stack.agentName });
  await page.getByLabel("Input tokens").fill("120");
  await page.getByLabel("Output tokens").fill("80");
  await page.getByRole("button", { name: "Register Usage" }).click();

  await expect(page.getByLabel("Budget dashboard").getByText(`${stack.agentName}: 200`)).toBeVisible();
});

test("test_budget_limit_blocks_non_critical_run", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);
  const ids = await findStackIds(page, stack);
  const budgetResponse = await page.request.post("http://localhost:8000/api/budget/company-budgets", {
    data: { organization_id: ids.organization.id, weekly_token_limit: 5000000, emergency_reserve_tokens: 250000 }
  });
  const budget = await budgetResponse.json();
  const periods = await (await page.request.get("http://localhost:8000/api/budget/periods")).json();
  const period = periods.find((item) => item.company_budget_id === budget.id);
  await page.request.post("http://localhost:8000/api/budget/allocations", {
    data: { budget_period_id: period.id, scope_type: "team", scope_id: ids.team.id, token_limit: 100 }
  });
  await page.request.post("http://localhost:8000/api/budget/token-usage-events", {
    data: { organization_id: ids.organization.id, team_id: ids.team.id, input_tokens: 100, output_tokens: 0 }
  });

  const check = await page.request.post("http://localhost:8000/api/budget/check-run", {
    data: { organization_id: ids.organization.id, scope_type: "team", scope_id: ids.team.id, requested_tokens: 1 }
  });

  expect((await check.json()).allowed).toBe(false);
});

test("test_user_creates_simple_workflow", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Canvas" }).click();
  await page.locator('select[name="organization_id"]').selectOption({ label: stack.organizationName });
  await page.getByLabel("Graph name").fill(`QA smoke workflow ${suffix}`);
  await page.getByRole("button", { name: "Save Graph" }).click();

  await expect(page.getByText(`Saved: QA smoke workflow ${suffix} v1`)).toBeVisible();
});

test("test_user_runs_workflow", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Canvas" }).click();
  await page.locator('select[name="organization_id"]').selectOption({ label: stack.organizationName });
  await page.getByLabel("Graph name").fill(`QA run workflow ${suffix}`);
  await page.getByRole("button", { name: "Save Graph" }).click();
  await page.getByRole("button", { name: "Run Workflow" }).click();

  await expect(page.getByText("Status: completed")).toBeVisible();
});

test("test_run_logs_visible", async ({ page }) => {
  const suffix = String(Date.now());
  const stack = await createOrganizationStack(page, suffix);

  await page.getByRole("button", { name: "Canvas" }).click();
  await page.locator('select[name="organization_id"]').selectOption({ label: stack.organizationName });
  await page.getByRole("button", { name: "Save Graph" }).click();
  await page.getByRole("button", { name: "Run Workflow" }).click();

  const logs = page.getByLabel("Run logs");
  await expect(logs.getByText("workflow_started: Workflow started")).toBeVisible();
  await expect(logs.getByText("workflow_completed: Workflow completed")).toBeVisible();
});
