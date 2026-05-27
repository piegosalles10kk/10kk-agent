import {
  Activity,
  BookOpen,
  Brain,
  BrainCircuit,
  CalendarClock,
  ChartNoAxesCombined,
  CircleDollarSign,
  Code2,
  Compass,
  GitFork,
  Layout,
  MessageSquare,
  Monitor,
  PieChart,
  Settings,
  Server,
  Shield,
  ShieldAlert,
  ShieldCheck,
  StickyNote,
  Terminal,
  User,
  Users
} from "lucide-react";
import { useState, useEffect, type ComponentType } from "react";

import { useNavigationStore, type ModuleId } from "../stores/navigation";
import { BudgetView } from "./BudgetView";
import { CanvasView } from "./CanvasView";
import { ChatsView } from "./ChatsView";
import { LLMSettings } from "./LLMSettings";
import { OrganizationView } from "./OrganizationView";
import HumanApprovalView from "./HumanApprovalView";
import ITILView from "./ITILView";
import SchedulerView from "./SchedulerView";
import RAGView from "./RAGView";
import MCPView from "./MCPView";
import QABrowserView from "./QABrowserView";
import RemoteOpsView from "./RemoteOpsView";
import CyberView from "./CyberView";
import HiringView from "./HiringView";
import GovernanceView from "./GovernanceView";
import CommandCenterView from "./CommandCenterView";
import BIPanelView from "./BIPanelView";
import CodingView from "./CodingView";
import OnboardingView from "./OnboardingView";
import PlatformAIView from "./PlatformAIView";
import PipelineView from "./PipelineView";
import TaskBoardView from "./TaskBoardView";
import ProjectsView from "./ProjectsView";
import { TicketCenterView } from "./TicketCenterView";
import { ServersView } from "./ServersView";
import { GuideView } from "./GuideView";
import { bootstrapApi } from "../services/bootstrap";

type Module = {
  id: ModuleId;
  label: string;
  icon: ComponentType<{ className?: string }>;
};

const modules: Module[] = [
  { id: "command-center", label: "Command Center", icon: Activity },
  { id: "guide", label: "Guide & Docs", icon: Compass },
  { id: "platform-ai", label: "Platform AI", icon: BrainCircuit },
  { id: "tickets", label: "Tickets", icon: StickyNote },
  { id: "servers", label: "Servidores", icon: Server },
  { id: "projects", label: "Projects", icon: BookOpen },
  { id: "organization", label: "Organization", icon: GitFork },
  { id: "canvas", label: "Agent Canvas", icon: Layout },
  { id: "coding", label: "Coding & AI Dev", icon: Code2 },
  { id: "rag", label: "Knowledge Base", icon: Brain },
  { id: "mcp", label: "MCP & Patches", icon: Shield },
  { id: "qa-browser", label: "QA Browser", icon: Monitor },
  { id: "remote-ops", label: "RemoteOps", icon: Terminal },
  { id: "cyber", label: "Cyber Security", icon: ShieldAlert },
  { id: "hiring", label: "Hiring & Talents", icon: Users },
  { id: "governance", label: "Governance & Audit", icon: ShieldCheck },
  { id: "bi", label: "Business Intelligence", icon: PieChart },
  { id: "teams-chats", label: "Teams & Chats", icon: MessageSquare },
  { id: "scheduler", label: "Scheduler", icon: CalendarClock },
  { id: "budget", label: "Budget", icon: CircleDollarSign },
  { id: "human-approval", label: "Human Approval", icon: User },
  { id: "settings", label: "Settings", icon: Settings }
];

export function App() {
  const [showOnboarding, setShowOnboarding] = useState(false);
  const activeModule = useNavigationStore((state) => state.activeModule);
  const setActiveModule = useNavigationStore((state) => state.setActiveModule);

  useEffect(() => {
    checkOnboarding();
    const handleLocationChange = () => {
      const path = window.location.pathname.replace('/', '');
      if (path && modules.some(m => m.id === path)) {
        setActiveModule(path as ModuleId, true);
      }
    };
    handleLocationChange();
    window.addEventListener('popstate', handleLocationChange);
    return () => window.removeEventListener('popstate', handleLocationChange);
  }, [setActiveModule]);

  const checkOnboarding = async () => {
    try {
      const status = await bootstrapApi.getStatus();
      if (status.needs_onboarding) {
        setShowOnboarding(true);
      }
    } catch (error) {
      console.error("Error checking onboarding status:", error);
    }
  };

  const active = modules.find((module) => module.id === activeModule) ?? modules[0];

  return (
    <main className="min-h-screen bg-[#eef2f3] text-ink">
      <div className="grid min-h-screen grid-cols-[260px_1fr]">
        <aside className="border-r border-line bg-white">
          <div className="border-b border-line px-5 py-5">
            <p className="text-sm font-semibold uppercase tracking-[0.16em] text-signal">10 KK</p>
            <h1 className="mt-1 text-xl font-semibold">AI Company OS</h1>
          </div>
          <nav aria-label="Main modules" className="p-3">
            {modules.map((module) => {
              const Icon = module.icon;
              const selected = module.id === activeModule;
              return (
                <button
                  key={module.id}
                  type="button"
                  data-module={module.id}
                  onClick={() => setActiveModule(module.id)}
                  className={[
                    "mb-1 flex h-11 w-full items-center gap-3 rounded-md px-3 text-left text-sm font-medium transition",
                    selected
                      ? "bg-ink text-white"
                      : "text-slate-700 hover:bg-panel hover:text-ink"
                  ].join(" ")}
                >
                  <Icon className="h-4 w-4" />
                  <span>{module.label}</span>
                </button>
              );
            })}
          </nav>
        </aside>

        <section className="flex min-w-0 flex-col">
          <header className="border-b border-line bg-white px-8 py-5">
            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-sm font-medium text-slate-500">Workspace</p>
                <h2 className="text-2xl font-semibold">{active.label}</h2>
              </div>
              <div className="flex items-center gap-2 rounded-md border border-line px-3 py-2 text-sm">
                <ChartNoAxesCombined className="h-4 w-4 text-signal" />
                <span>Foundation Sprint</span>
              </div>
            </div>
          </header>

          <div className="flex-1 overflow-hidden p-8">
            <section aria-label={active.label} className="min-w-0">
              {activeModule === "guide" ? (
                <GuideView />
              ) : activeModule === "settings" ? (
                <LLMSettings />
              ) : activeModule === "platform-ai" ? (
                <PlatformAIView />
              ) : activeModule === "tickets" ? (
                <TicketCenterView />
              ) : activeModule === "servers" ? (
                <ServersView />
              ) : activeModule === "projects" ? (
                <ProjectsView />
              ) : activeModule === "organization" ? (
                <OrganizationView />
              ) : activeModule === "teams-chats" ? (
                <ChatsView />
              ) : activeModule === "scheduler" ? (
                <SchedulerView />
              ) : activeModule === "rag" ? (
                <RAGView />
              ) : activeModule === "mcp" ? (
                <MCPView />
              ) : activeModule === "qa-browser" ? (
                <QABrowserView />
              ) : activeModule === "remote-ops" ? (
                <RemoteOpsView />
              ) : activeModule === "cyber" ? (
                <CyberView />
              ) : activeModule === "hiring" ? (
                <HiringView />
              ) : activeModule === "governance" ? (
                <GovernanceView />
              ) : activeModule === "bi" ? (
                <BIPanelView />
              ) : activeModule === "budget" ? (
                <BudgetView />
              ) : activeModule === "command-center" ? (
                <CommandCenterView />
              ) : activeModule === "canvas" ? (
                <CanvasView />
              ) : activeModule === "coding" ? (
                <CodingView />
              ) : activeModule === "human-approval" ? (
                <HumanApprovalView />
              ) : (
                <>
                  <div className="mb-5">
                    <h3 className="text-lg font-semibold">System Overview</h3>
                    <p className="mt-1 max-w-3xl text-sm leading-6 text-slate-600">
                      Empty operational dashboard prepared for departments, teams, agents,
                      workflows, ITIL records, scheduler jobs, and budget telemetry.
                    </p>
                  </div>

                  <div className="grid grid-cols-3 gap-4">
                    {[
                      ["Departments", "0"],
                      ["Agents", "0"],
                      ["Workflow Runs", "0"],
                      ["Incidents", "0"],
                      ["Waiting Human", "0"],
                      ["Weekly Tokens", "0"]
                    ].map(([label, value]) => (
                      <article key={label} className="rounded-md border border-line bg-white p-5">
                        <p className="text-sm font-medium text-slate-500">{label}</p>
                        <p className="mt-3 text-3xl font-semibold">{value}</p>
                      </article>
                    ))}
                  </div>
                </>
              )}
            </section>
          </div>
        </section>
      </div>
      {showOnboarding && (
        <OnboardingView onComplete={() => setShowOnboarding(false)} />
      )}
    </main>
  );
}
