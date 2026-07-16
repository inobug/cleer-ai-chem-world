import {
  BarChart3,
  Bot,
  Box,
  BriefcaseBusiness,
  ChevronLeft,
  ChevronRight,
  Database,
  FolderKanban,
  Home,
  LibraryBig,
  Settings,
  Sparkles,
} from "lucide-react"

import { cn } from "@/lib/utils"
import type { AppView } from "@/types/layout"

const navigation: Array<{ id?: AppView; label: string; icon: typeof Home }> = [
  { id: "workbench", label: "工作台", icon: Home },
  { id: "tasks", label: "任务管理", icon: FolderKanban },
  { id: "recipes", label: "配方库", icon: BriefcaseBusiness },
  { id: "knowledge", label: "知识库", icon: LibraryBig },
  { id: "datasets", label: "数据资产", icon: Database },
  { id: "models", label: "模型中心", icon: Box },
  { id: "analysis-tools", label: "分析工具", icon: BarChart3 },
  { id: "settings", label: "系统设置", icon: Settings },
]

interface AppSidebarProps {
  collapsed: boolean
  onToggle: () => void
  activeView: AppView
  onNavigate: (view: AppView) => void
  assistantOpen: boolean
  onAssistantToggle: () => void
}

export function AppSidebar({ collapsed, onToggle, activeView, onNavigate, assistantOpen, onAssistantToggle }: AppSidebarProps) {
  return (
    <aside className="sidebar">
      <button
        className="sidebar-toggle"
        type="button"
        aria-label={collapsed ? "展开导航" : "收起导航"}
        title={collapsed ? "展开导航" : "收起导航"}
        onClick={onToggle}
      >
        {collapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}
      </button>
      <div className="sidebar-main">
        <nav aria-label="主导航">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              className={cn("nav-item", id && activeView === id && "is-active")}
              type="button"
              key={label}
              title={collapsed ? label : undefined}
              aria-disabled={!id}
              onClick={() => { if (id) onNavigate(id) }}
            >
              <Icon size={19} />
              <span>{label}</span>
            </button>
          ))}
        </nav>
      </div>

      <button className="assistant-card" type="button" aria-expanded={assistantOpen} onClick={onAssistantToggle}>
        <div className="assistant-card__icon"><Sparkles size={18} /></div>
        <strong>AI 助手</strong>
        <p>随时为您提供帮助</p>
        <Bot className="assistant-card__bot" size={38} />
      </button>
    </aside>
  )
}
