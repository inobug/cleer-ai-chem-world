import { motion } from "framer-motion"
import { BarChart3, FlaskConical } from "lucide-react"
import { useState, type ReactNode } from "react"

import { ProductHeader } from "@/components/Header/ProductHeader"
import { WorkbenchToolbar } from "@/components/Header/WorkbenchToolbar"
import { GlobalAssistantDrawer } from "@/components/ChatPanel/GlobalAssistantDrawer"
import { ResultPanel } from "@/components/ResultPanel/ResultPanel"
import { AppSidebar } from "@/components/Sidebar/AppSidebar"
import { TaskPanel } from "@/components/TaskPanel/TaskPanel"
import { cn } from "@/lib/utils"
import { TaskManagement } from "@/pages/TaskManagement"
import { AnalysisToolsPage } from "@/pages/AnalysisToolsPage"
import { DataAssetsPage } from "@/pages/DataAssetsPage"
import { EmptyAssetPage } from "@/pages/EmptyAssetPage"
import { ModelCenterPage } from "@/pages/ModelCenterPage"
import { SettingsPage } from "@/pages/SettingsPage"
import type { AppView, PanelDescriptor, WorkbenchPanel } from "@/types/layout"
import { useWorkbenchStore } from "@/store/workbenchStore"
import { useSettingsStore } from "@/store/settingsStore"

const panels: PanelDescriptor[] = [
  { id: "task", label: "任务配置" },
  { id: "result", label: "预测结果" },
]

interface ShellPanelProps {
  panel: WorkbenchPanel
  activePanel: WorkbenchPanel
  title: string
  icon: ReactNode
  className?: string
  children: ReactNode
}

function ShellPanel({ panel, activePanel, title, icon, className, children }: ShellPanelProps) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
      data-panel={panel}
      data-active={activePanel === panel}
      className={cn("shell-panel", className)}
    >
      <header className="panel-heading">
        <span className="panel-heading__icon">{icon}</span>
        <h2>{title}</h2>
      </header>
      <div className="panel-content">{children}</div>
    </motion.section>
  )
}

interface MainLayoutProps {
  activeView: AppView
  onNavigate: (view: AppView) => void
}

export function MainLayout({ activeView, onNavigate }: MainLayoutProps) {
  const [activePanel, setActivePanel] = useState<WorkbenchPanel>("task")
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => useSettingsStore.getState().sidebarCollapsed)
  const runPrediction = useWorkbenchStore((state) => state.runPrediction)
  const assistantOpen = useWorkbenchStore((state) => state.assistantOpen)
  const setAssistantOpen = useWorkbenchStore((state) => state.setAssistantOpen)

  return (
    <div className={cn("app-frame", sidebarCollapsed && "sidebar-collapsed")}>
      <ProductHeader />
      <AppSidebar collapsed={sidebarCollapsed} onToggle={() => setSidebarCollapsed((value) => { const next = !value; useSettingsStore.getState().setSidebarCollapsed(next); return next })} activeView={activeView} onNavigate={onNavigate} assistantOpen={assistantOpen} onAssistantToggle={() => setAssistantOpen(!assistantOpen)} />

      {activeView === "tasks" ? (
        <main className="main-stage task-management-stage">
          <TaskManagement onNavigate={onNavigate} />
        </main>
      ) : activeView !== "workbench" ? (
        <main className="main-stage asset-management-stage">
          {activeView === "datasets" && <DataAssetsPage />}
          {activeView === "models" && <ModelCenterPage />}
          {activeView === "analysis-tools" && <AnalysisToolsPage />}
          {activeView === "settings" && <SettingsPage onNavigate={onNavigate} />}
          {(activeView === "recipes" || activeView === "knowledge") && <EmptyAssetPage kind={activeView} />}
        </main>
      ) : (
        <main className="main-stage">
        <WorkbenchToolbar onNavigate={onNavigate} />

        <div className="mobile-panel-switcher" role="tablist" aria-label="工作区面板">
          {panels.map((panel) => (
            <button
              key={panel.id}
              type="button"
              role="tab"
              aria-selected={activePanel === panel.id}
              onClick={() => setActivePanel(panel.id)}
            >
              {panel.label}
            </button>
          ))}
        </div>

        <div className="workbench-grid">
          <ShellPanel panel="task" activePanel={activePanel} title="任务配置" icon={<FlaskConical size={17} />}>
            <TaskPanel onPredict={(request) => void runPrediction(request)} />
          </ShellPanel>

          <ShellPanel panel="result" activePanel={activePanel} title="预测结果" icon={<BarChart3 size={17} />}>
            <ResultPanel />
          </ShellPanel>

        </div>
      </main>
      )}
      <GlobalAssistantDrawer />
    </div>
  )
}
