import { useState } from "react"

import { MainLayout } from "@/layout/MainLayout"
import { useSettingsStore } from "@/store/settingsStore"
import type { AppView } from "@/types/layout"

const appViews = new Set<AppView>(["workbench", "tasks", "datasets", "models", "analysis-tools", "recipes", "knowledge", "settings"])

function initialView(): AppView {
  const value = new URLSearchParams(window.location.search).get("view") as AppView | null
  return value && appViews.has(value) ? value : useSettingsStore.getState().defaultView
}

export function Dashboard() {
  const [activeView, setActiveView] = useState<AppView>(initialView)

  function navigate(view: AppView) {
    setActiveView(view)
    const url = new URL(window.location.href)
    if (view !== "workbench") url.searchParams.set("view", view)
    else url.searchParams.delete("view")
    window.history.replaceState({}, "", url)
  }

  return <MainLayout activeView={activeView} onNavigate={navigate} />
}
