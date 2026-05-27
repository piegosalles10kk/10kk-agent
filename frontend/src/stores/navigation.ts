import { create } from "zustand";

export type ModuleId =
  | "command-center"
  | "platform-ai"
  | "tickets"
  | "servers"
  | "projects"
  | "organization"
  | "canvas"
  | "teams-chats"
  | "scheduler"
  | "rag"
  | "mcp"
  | "qa-browser"
  | "remote-ops"
  | "cyber"
  | "hiring"
  | "governance"
  | "bi"
  | "coding"
  | "budget"
  | "human-approval"
  | "settings"
  | "guide";

type NavigationState = {
  activeModule: ModuleId;
  setActiveModule: (moduleId: ModuleId, replace?: boolean) => void;
};

export const useNavigationStore = create<NavigationState>((set) => ({
  activeModule: "command-center",
  setActiveModule: (moduleId, replace = false) => {
    const url = `/${moduleId}`;
    if (replace) {
      window.history.replaceState({ module: moduleId }, "", url);
    } else {
      window.history.pushState({ module: moduleId }, "", url);
    }
    set({ activeModule: moduleId });
  }
}));
