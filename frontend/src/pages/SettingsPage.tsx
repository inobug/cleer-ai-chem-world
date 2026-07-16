import { CheckCircle2, Database, LayoutDashboard, PanelLeft, Save, Server, SlidersHorizontal, UserRound } from "lucide-react"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { getAnalysisProviders, getDatasetAssets, getModelAssets, getTaskRuns } from "@/services/api"
import { useSettingsStore } from "@/store/settingsStore"
import type { AppView } from "@/types/layout"

interface SettingsPageProps {
  onNavigate: (view: AppView) => void
}

const viewOptions: Array<{ value: AppView; label: string }> = [
  { value: "workbench", label: "工作台" },
  { value: "tasks", label: "任务管理" },
  { value: "datasets", label: "数据资产" },
  { value: "models", label: "模型中心" },
]

export function SettingsPage({ onNavigate }: SettingsPageProps) {
  const settings = useSettingsStore()
  const [displayName, setDisplayName] = useState(settings.displayName)
  const [roleTitle, setRoleTitle] = useState(settings.roleTitle)
  const [defaultView, setDefaultView] = useState(settings.defaultView)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(settings.sidebarCollapsed)
  const [saved, setSaved] = useState(false)
  const [overview, setOverview] = useState({ datasets: 0, models: 0, tasks: 0, qwen: false })

  useEffect(() => {
    let active = true
    Promise.all([getDatasetAssets(), getModelAssets(), getTaskRuns(), getAnalysisProviders()])
      .then(([datasets, models, tasks, providers]) => {
        if (active) setOverview({ datasets: datasets.length, models: models.length, tasks: tasks.stats.total, qwen: providers.some((provider) => provider.online) })
      })
      .catch(() => undefined)
    return () => { active = false }
  }, [])

  function save() {
    settings.setProfile(displayName.trim() || "未命名用户", roleTitle.trim() || "研发团队")
    settings.setDefaultView(defaultView)
    settings.setSidebarCollapsed(sidebarCollapsed)
    setSaved(true)
    window.setTimeout(() => setSaved(false), 1800)
  }

  return (
    <div className="settings-page asset-page">
      <header className="asset-page-header"><div><span>SYSTEM SETTINGS</span><h1>系统设置</h1><p>管理当前浏览器的工作台偏好和服务状态。</p></div><Button variant="primary" onClick={save}><Save size={15} />{saved ? "已保存" : "保存设置"}</Button></header>

      <div className="settings-layout">
        <div className="settings-main">
          <section className="settings-card">
            <header><span className="settings-icon"><UserRound size={17} /></span><div><h2>当前用户</h2><p>仅用于界面显示，不代表登录权限。</p></div></header>
            <div className="settings-form-grid"><label><span>显示名称</span><input value={displayName} onChange={(event) => setDisplayName(event.target.value)} placeholder="例如：张工程师" /></label><label><span>岗位 / 团队</span><input value={roleTitle} onChange={(event) => setRoleTitle(event.target.value)} placeholder="例如：研发团队" /></label></div>
          </section>

          <section className="settings-card">
            <header><span className="settings-icon"><LayoutDashboard size={17} /></span><div><h2>工作台偏好</h2><p>设置当前设备打开平台时的默认行为。</p></div></header>
            <div className="settings-form-grid"><label><span>默认首页</span><select value={defaultView} onChange={(event) => setDefaultView(event.target.value as AppView)}>{viewOptions.map((option) => <option value={option.value} key={option.value}>{option.label}</option>)}</select></label><label className="settings-checkbox"><input type="checkbox" checked={sidebarCollapsed} onChange={(event) => setSidebarCollapsed(event.target.checked)} /><span><strong>默认收起导航</strong><small>下次打开工作台时使用窄栏布局</small></span></label></div>
          </section>

          <section className="settings-card">
            <header><span className="settings-icon"><SlidersHorizontal size={17} /></span><div><h2>分析服务</h2><p>当前只读显示环境变量中的 Qwen 配置。</p></div></header>
            <div className="settings-service"><div><strong>Qwen 3.7 Plus</strong><span>机理分析与连续对话</span></div><span className="settings-status" data-online={overview.qwen}><i />{overview.qwen ? "在线已配置" : "未配置"}</span><Button variant="secondary" size="sm" onClick={() => onNavigate("analysis-tools")}>查看服务</Button></div>
          </section>
        </div>

        <aside className="settings-side">
          <section className="settings-card settings-overview"><header><span className="settings-icon"><Server size={17} /></span><div><h2>系统概览</h2><p>实时资产和任务统计</p></div></header><div className="settings-overview-list"><div><Database size={14} /><span>数据集<strong>{overview.datasets}</strong></span></div><div><PanelLeft size={14} /><span>模型权重<strong>{overview.models}</strong></span></div><div><CheckCircle2 size={14} /><span>历史任务<strong>{overview.tasks}</strong></span></div></div></section>
          <section className="settings-note"><h3>基础版设置</h3><p>当前设置保存于浏览器本地。人员权限、登录和审计日志将在平台需要多人协作时再启用。</p></section>
        </aside>
      </div>
    </div>
  )
}
