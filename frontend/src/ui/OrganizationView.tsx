import { Building2, GitFork, Network, Plus, UserRound } from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import { FormEvent, useEffect, useMemo, useState } from "react";

import { organizationApi, type Agent, type Department, type Organization, type OrganizationTree, type Role, type Team } from "../services/organization";
import type { LLMModel } from "../services/llmSettings";

export function OrganizationView() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [models, setModels] = useState<LLMModel[]>([]);
  const [tree, setTree] = useState<OrganizationTree | null>(null);
  const [activeOrganizationId, setActiveOrganizationId] = useState("");
  const [error, setError] = useState<string | null>(null);

  const enabledModels = models.filter((model) => model.is_enabled && model.is_available);
  const activeDepartments = departments.filter((department) => department.organization_id === activeOrganizationId);
  const activeRoles = roles.filter((role) => role.organization_id === activeOrganizationId);
  const activeTeams = useMemo(() => {
    const departmentIds = new Set(activeDepartments.map((department) => department.id));
    return teams.filter((team) => departmentIds.has(team.department_id));
  }, [activeDepartments, teams]);

  async function refresh(nextOrganizationId = activeOrganizationId) {
    const [orgs, deps, nextTeams, nextRoles, nextAgents, nextModels] = await Promise.all([
      organizationApi.organizations(),
      organizationApi.departments(),
      organizationApi.teams(),
      organizationApi.roles(),
      organizationApi.agents(),
      organizationApi.models()
    ]);
    setOrganizations(orgs);
    setDepartments(deps);
    setTeams(nextTeams);
    setRoles(nextRoles);
    setAgents(nextAgents);
    setModels(nextModels);
    const selectedId = nextOrganizationId || orgs[0]?.id || "";
    setActiveOrganizationId(selectedId);
    if (selectedId) {
      setTree(await organizationApi.tree(selectedId));
    }
  }

  useEffect(() => {
    refresh().catch(() => setError("Could not load organization"));
  }, []);

  async function submitForm(event: FormEvent<HTMLFormElement>, action: () => Promise<{ refreshOrganizationId?: string } | unknown>) {
    event.preventDefault();
    const form = event.currentTarget;
    setError(null);
    try {
      const result = await action();
      form.reset();
      const refreshOrganizationId =
        result && typeof result === "object" && "refreshOrganizationId" in result
          ? String((result as { refreshOrganizationId?: string }).refreshOrganizationId)
          : activeOrganizationId;
      await refresh(refreshOrganizationId);
    } catch {
      setError("Organization action failed");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-lg font-semibold">Organization</h3>
        <p className="mt-1 text-sm text-slate-600">Build the company hierarchy used by agents and workflows.</p>
      </div>

      {error ? <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div> : null}

      <div className="grid grid-cols-2 gap-4">
        <FormCard title="Create Organization" icon={Building2}>
          <form
            aria-label="Create organization"
            className="grid gap-3"
            onSubmit={(event) =>
              submitForm(event, () => {
                const data = new FormData(event.currentTarget);
                return organizationApi.createOrganization({
                  name: String(data.get("name")),
                  mission: String(data.get("mission") ?? "")
                }).then((organization) => ({ refreshOrganizationId: organization.id }));
              })
            }
          >
            <Input name="name" label="Organization name" required />
            <Input name="mission" label="Mission" />
            <Submit label="Create Organization" />
          </form>
        </FormCard>

        <FormCard title="Create Department" icon={Network}>
          <form
            aria-label="Create department"
            className="grid gap-3"
            onSubmit={(event) =>
              submitForm(event, () => {
                const data = new FormData(event.currentTarget);
                const organizationId = String(data.get("organization_id") || activeOrganizationId);
                return organizationApi.createDepartment({
                  organization_id: organizationId,
                  name: String(data.get("name")),
                  mission: String(data.get("mission") ?? ""),
                  description: String(data.get("description") ?? "")
                }).then(() => ({ refreshOrganizationId: organizationId }));
              })
            }
          >
            <Select name="organization_id" label="Organization" value={activeOrganizationId} onChange={setActiveOrganizationId} options={organizations.map((org) => [org.id, org.name])} />
            <Input name="name" label="Department name" required />
            <Input name="mission" label="Mission" />
            <Input name="description" label="Description" />
            <Submit label="Create Department" />
          </form>
        </FormCard>

        <FormCard title="Create Team" icon={GitFork}>
          <form
            aria-label="Create team"
            className="grid gap-3"
            onSubmit={(event) =>
              submitForm(event, () => {
                const data = new FormData(event.currentTarget);
                return organizationApi.createTeam({
                  department_id: String(data.get("department_id")),
                  name: String(data.get("name")),
                  objective: String(data.get("objective") ?? ""),
                  team_type: String(data.get("team_type"))
                });
              })
            }
          >
            <Select name="department_id" label="Department" options={activeDepartments.map((dep) => [dep.id, dep.name])} />
            <Input name="name" label="Team name" required />
            <Input name="objective" label="Objective" />
            <Select name="team_type" label="Team type" options={[["architecture", "Architecture"], ["qa", "QA"], ["cyber", "Cyber"], ["devops", "DevOps"], ["product", "Product"], ["operations", "Operations"]]} />
            <Submit label="Create Team" />
          </form>
        </FormCard>

        <FormCard title="Create Role" icon={UserRound}>
          <form
            aria-label="Create role"
            className="grid gap-3"
            onSubmit={(event) =>
              submitForm(event, () => {
                const data = new FormData(event.currentTarget);
                return organizationApi.createRole({
                  organization_id: activeOrganizationId,
                  name: String(data.get("name")),
                  description: String(data.get("description") ?? "")
                });
              })
            }
          >
            <Input name="name" label="Role name" required />
            <Input name="description" label="Description" />
            <Submit label="Create Role" />
          </form>
        </FormCard>

        <FormCard title="Create Agent" icon={UserRound}>
          <form
            aria-label="Create agent"
            className="grid gap-3"
            onSubmit={(event) =>
              submitForm(event, () => {
                const data = new FormData(event.currentTarget);
                return organizationApi.createAgent({
                  team_id: String(data.get("team_id")),
                  role_id: String(data.get("role_id")),
                  model_id: String(data.get("model_id")),
                  name: String(data.get("name")),
                  initial_prompt: String(data.get("initial_prompt") ?? "")
                });
              })
            }
          >
            <Select name="team_id" label="Team" options={activeTeams.map((team) => [team.id, team.name])} />
            <Select name="role_id" label="Role" options={activeRoles.map((role) => [role.id, role.name])} />
            <Select name="model_id" label="Model" options={enabledModels.map((model) => [model.id, `${model.provider_name} / ${model.display_name}`])} />
            <Input name="name" label="Agent name" required />
            <Input name="initial_prompt" label="Initial prompt" />
            <Submit label="Create Agent" />
          </form>
        </FormCard>

        <FormCard title="Set Supervisor" icon={GitFork}>
          <form
            aria-label="Set supervisor"
            className="grid gap-3"
            onSubmit={(event) =>
              submitForm(event, () => {
                const data = new FormData(event.currentTarget);
                return organizationApi.createSupervisorEdge({
                  supervisor_agent_id: String(data.get("supervisor_agent_id")),
                  subordinate_agent_id: String(data.get("subordinate_agent_id"))
                });
              })
            }
          >
            <Select name="supervisor_agent_id" label="Supervisor" options={agents.map((agent) => [agent.id, agent.name])} />
            <Select name="subordinate_agent_id" label="Subordinate" options={agents.map((agent) => [agent.id, agent.name])} />
            <Submit label="Set Supervisor" />
          </form>
        </FormCard>
      </div>

      <section aria-label="Organization tree" className="rounded-md border border-line bg-white p-5">
        <h4 className="font-semibold">Organization Tree</h4>
        {!tree ? <p className="mt-3 text-sm text-slate-500">No organization yet.</p> : null}
        {tree ? (
          <div className="mt-4 space-y-4">
            <h5 className="text-sm font-semibold">{tree.organization.name}</h5>
            <p className="text-xs font-medium text-slate-500">{tree.supervisor_edges.length} supervisor relations</p>
            {tree.departments.map((department) => (
              <div key={department.id} className="rounded-md border border-line p-3">
                <p className="font-semibold">{department.name}</p>
                <div className="mt-2 grid gap-2">
                  {department.teams.map((team) => (
                    <div key={team.id} className="rounded-md bg-panel p-3">
                      <p className="text-sm font-semibold">{team.name}</p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {team.agents.map((agent) => (
                          <span key={agent.id} className="rounded border border-line bg-white px-2 py-1 text-xs font-semibold">
                            {agent.name} / {agent.role}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        ) : null}
      </section>

      <section aria-label="Agent model assignment" className="rounded-md border border-line bg-white p-5">
        <h4 className="font-semibold">Modelos por agente</h4>
        <p className="mt-1 text-sm text-slate-600">
          Ajuste manualmente aqui ou use a aba Platform AI para a IA gerente distribuir modelos por orçamento e desempenho.
        </p>
        <div className="mt-4 grid gap-2">
          {agents.length === 0 ? <p className="text-sm text-slate-500">Nenhum agente criado.</p> : null}
          {agents.map((agent) => (
            <div key={agent.id} className="grid grid-cols-[1fr_320px] items-center gap-3 rounded-md border border-line p-3">
              <div>
                <p className="text-sm font-semibold">{agent.name}</p>
                <p className="text-xs text-slate-500">{agent.role_name} / atual: {agent.model_name || "sem modelo"}</p>
              </div>
              <select
                value={agent.model_id ?? ""}
                onChange={async (event) => {
                  await organizationApi.updateAgentModel(agent.id, event.target.value || null);
                  await refresh(activeOrganizationId);
                }}
                className="h-10 rounded-md border border-line px-3 text-sm"
              >
                <option value="">Sem modelo</option>
                {enabledModels.map((model) => (
                  <option key={model.id} value={model.id}>
                    {model.provider_name} / {model.display_name}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function FormCard({ title, icon: Icon, children }: { title: string; icon: ComponentType<{ className?: string }>; children: ReactNode }) {
  return (
    <article className="rounded-md border border-line bg-white p-5">
      <div className="mb-4 flex items-center gap-2">
        <Icon className="h-4 w-4 text-signal" />
        <h4 className="font-semibold">{title}</h4>
      </div>
      {children}
    </article>
  );
}

function Input({ name, label, required = false }: { name: string; label: string; required?: boolean }) {
  return (
    <label className="grid gap-1 text-sm font-medium">
      {label}
      <input name={name} required={required} className="h-10 rounded-md border border-line px-3" />
    </label>
  );
}

function Select({ name, label, options, value, onChange }: { name: string; label: string; options: string[][]; value?: string; onChange?: (value: string) => void }) {
  const selectProps = value !== undefined ? { value } : { defaultValue: options[0]?.[0] ?? "" };
  const optionKey = options.map(([optionValue]) => optionValue).join("|");
  return (
    <label className="grid gap-1 text-sm font-medium">
      {label}
      <select key={optionKey} name={name} {...selectProps} onChange={(event) => onChange?.(event.target.value)} className="h-10 rounded-md border border-line px-3" required>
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
    <button type="submit" className="flex h-10 items-center justify-center gap-2 rounded-md bg-ink px-3 text-sm font-semibold text-white">
      <Plus className="h-4 w-4" />
      {label}
    </button>
  );
}
