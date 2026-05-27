import { CircleDollarSign, Pause, Plus } from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";

import { budgetApi, type BudgetAllocation, type BudgetDashboard, type BudgetPeriod, type CompanyBudget } from "../services/budget";
import type { Agent, Department, Organization, Team } from "../services/organization";

export function BudgetView() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [budgets, setBudgets] = useState<CompanyBudget[]>([]);
  const [periods, setPeriods] = useState<BudgetPeriod[]>([]);
  const [allocations, setAllocations] = useState<BudgetAllocation[]>([]);
  const [dashboard, setDashboard] = useState<BudgetDashboard | null>(null);
  const [activeOrganizationId, setActiveOrganizationId] = useState("");
  const [error, setError] = useState<string | null>(null);

  const activeBudget = budgets.find((budget) => budget.organization_id === activeOrganizationId);
  const activePeriod = activeBudget ? periods.find((period) => period.company_budget_id === activeBudget.id && period.status === "active") : undefined;
  const activeAgents = useMemo(() => agents, [agents]);

  async function refresh(nextOrganizationId = activeOrganizationId) {
    const [nextOrganizations, nextDepartments, nextTeams, nextAgents, nextBudgets, nextPeriods, nextAllocations] = await Promise.all([
      budgetApi.organizations(),
      budgetApi.departments(),
      budgetApi.teams(),
      budgetApi.agents(),
      budgetApi.budgets(),
      budgetApi.periods(),
      budgetApi.allocations()
    ]);
    setOrganizations(nextOrganizations);
    setDepartments(nextDepartments);
    setTeams(nextTeams);
    setAgents(nextAgents);
    setBudgets(nextBudgets);
    setPeriods(nextPeriods);
    setAllocations(nextAllocations);
    const organizationId = nextOrganizationId || nextOrganizations[0]?.id || "";
    setActiveOrganizationId(organizationId);
    const hasBudget = nextBudgets.some((budget) => budget.organization_id === organizationId);
    setDashboard(hasBudget ? await budgetApi.dashboard(organizationId) : null);
  }

  useEffect(() => {
    refresh().catch(() => setError("Could not load budget"));
  }, []);

  async function createBudget(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const organizationId = String(data.get("organization_id") || activeOrganizationId);
    await budgetApi.createBudget({
      organization_id: organizationId,
      weekly_token_limit: Number(data.get("weekly_token_limit")),
      emergency_reserve_tokens: Number(data.get("emergency_reserve_tokens") || 0)
    });
    form.reset();
    await refresh(organizationId);
  }

  async function createAllocation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activePeriod) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    await budgetApi.createAllocation({
      budget_period_id: activePeriod.id,
      scope_type: String(data.get("scope_type")),
      scope_id: String(data.get("scope_id")),
      token_limit: Number(data.get("token_limit"))
    });
    form.reset();
    await refresh(activeOrganizationId);
  }

  async function registerUsage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    await budgetApi.createUsage({
      organization_id: activeOrganizationId,
      agent_id: String(data.get("agent_id")),
      input_tokens: Number(data.get("input_tokens")),
      output_tokens: Number(data.get("output_tokens")),
      reason: String(data.get("reason") || "manual usage")
    });
    form.reset();
    await refresh(activeOrganizationId);
  }

  async function pauseAllocation(allocation: BudgetAllocation) {
    await budgetApi.createDecision({
      organization_id: activeOrganizationId,
      action: `pause:${allocation.id}`,
      reason: "Pause non-critical work after budget warning",
      expected_savings_tokens: Math.max(allocation.token_limit - allocation.used_tokens, 0)
    });
    await refresh(activeOrganizationId);
  }

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold">Budget</h3>
        <p className="mt-1 text-sm text-slate-600">Weekly token limits, allocations and usage events.</p>
      </div>
      {error ? <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div> : null}

      <div className="grid grid-cols-3 gap-4">
        <Metric label="Weekly Tokens" value={dashboard?.weekly_token_limit ?? 0} />
        <Metric label="Used Tokens" value={dashboard?.used_tokens ?? 0} />
        <Metric label="Usage Percent" value={`${dashboard?.usage_percent ?? 0}%`} />
      </div>

      <div className="grid grid-cols-3 gap-4">
        <Panel title="Company Budget">
          <form aria-label="Create budget" className="grid gap-3" onSubmit={createBudget}>
            <Select name="organization_id" label="Organization" options={organizations.map((organization) => [organization.id, organization.name])} value={activeOrganizationId} onChange={setActiveOrganizationId} />
            <Input name="weekly_token_limit" label="Weekly token limit" defaultValue="5000000" />
            <Input name="emergency_reserve_tokens" label="Emergency reserve" defaultValue="250000" />
            <Submit label="Set Weekly Budget" />
          </form>
        </Panel>

        <Panel title="Allocation">
          <form aria-label="Create allocation" className="grid gap-3" onSubmit={createAllocation}>
            <Select name="scope_type" label="Scope" options={[["department", "Department"], ["team", "Team"], ["agent", "Agent"]]} />
            <Select name="scope_id" label="Target" options={[...departments.map((item) => [item.id, item.name]), ...teams.map((item) => [item.id, item.name]), ...agents.map((item) => [item.id, item.name])]} />
            <Input name="token_limit" label="Token limit" defaultValue="1000000" />
            <Submit label="Allocate Budget" />
          </form>
        </Panel>

        <Panel title="Token Usage">
          <form aria-label="Register token usage" className="grid gap-3" onSubmit={registerUsage}>
            <Select name="agent_id" label="Agent" options={activeAgents.map((agent) => [agent.id, agent.name])} />
            <Input name="input_tokens" label="Input tokens" defaultValue="100" />
            <Input name="output_tokens" label="Output tokens" defaultValue="50" />
            <Input name="reason" label="Reason" defaultValue="mock llm call" />
            <Submit label="Register Usage" />
          </form>
        </Panel>
      </div>

      <section className="rounded-md border border-line bg-white p-5" aria-label="Budget allocations">
        <h4 className="font-semibold">Allocations</h4>
        <div className="mt-4 grid gap-2">
          {allocations.map((allocation) => (
            <article key={allocation.id} className="flex items-center justify-between rounded-md border border-line p-3 text-sm">
              <span>{allocation.scope_type} / {allocation.used_tokens} of {allocation.token_limit}</span>
              <button type="button" onClick={() => pauseAllocation(allocation)} className="flex h-9 items-center gap-2 rounded-md border border-line px-3 font-semibold">
                <Pause className="h-4 w-4" />
                {allocation.is_paused ? "Paused" : "Pause"}
              </button>
            </article>
          ))}
        </div>
      </section>

      <section className="rounded-md border border-line bg-white p-5" aria-label="Budget dashboard">
        <h4 className="font-semibold">Usage By Agent</h4>
        <div className="mt-4 grid gap-2">
          {Object.entries(dashboard?.usage_by_agent ?? {}).map(([agentId, tokens]) => (
            <div key={agentId} className="rounded-md bg-panel p-3 text-sm">
              {agents.find((agent) => agent.id === agentId)?.name ?? agentId}: {tokens}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  const displayValue = typeof value === "number" ? value.toLocaleString("en-US") : value;
  return (
    <article className="rounded-md border border-line bg-white p-5">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-2xl font-semibold">{displayValue}</p>
    </article>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <article className="rounded-md border border-line bg-white p-5">
      <div className="mb-4 flex items-center gap-2">
        <CircleDollarSign className="h-4 w-4 text-signal" />
        <h4 className="font-semibold">{title}</h4>
      </div>
      {children}
    </article>
  );
}

function Input({ name, label, defaultValue }: { name: string; label: string; defaultValue?: string }) {
  return (
    <label className="grid gap-1 text-sm font-medium">
      {label}
      <input name={name} defaultValue={defaultValue} required className="h-10 rounded-md border border-line px-3" />
    </label>
  );
}

function Select({ name, label, options, value, onChange }: { name: string; label: string; options: string[][]; value?: string; onChange?: (value: string) => void }) {
  const props = value !== undefined ? { value } : { defaultValue: options[0]?.[0] ?? "" };
  return (
    <label className="grid gap-1 text-sm font-medium">
      {label}
      <select key={options.map(([optionValue]) => optionValue).join("|")} name={name} {...props} onChange={(event) => onChange?.(event.target.value)} required className="h-10 rounded-md border border-line px-3">
        <option value="" disabled>Select</option>
        {options.map(([optionValue, optionLabel]) => (
          <option key={optionValue} value={optionValue}>
            {optionLabel}
          </option>
        ))}
      </select>
    </label>
  );
}

function Submit({ label }: { label: string }) {
  return (
    <button className="flex h-10 items-center justify-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white">
      <Plus className="h-4 w-4" />
      {label}
    </button>
  );
}
