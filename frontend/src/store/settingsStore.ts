import { create } from "zustand"
import { persist } from "zustand/middleware"

import type { AppView } from "@/types/layout"

interface SettingsState {
  displayName: string
  roleTitle: string
  defaultView: AppView
  sidebarCollapsed: boolean
  setProfile: (displayName: string, roleTitle: string) => void
  setDefaultView: (view: AppView) => void
  setSidebarCollapsed: (collapsed: boolean) => void
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      displayName: "张工程师",
      roleTitle: "研发团队",
      defaultView: "workbench",
      sidebarCollapsed: false,
      setProfile: (displayName, roleTitle) => set({ displayName, roleTitle }),
      setDefaultView: (defaultView) => set({ defaultView }),
      setSidebarCollapsed: (sidebarCollapsed) => set({ sidebarCollapsed }),
    }),
    { name: "cleer-property-settings-v1" },
  ),
)
