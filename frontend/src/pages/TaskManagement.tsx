import { Archive, Filter, Plus, RefreshCw, Search } from "lucide-react"
import { useCallback, useEffect, useState } from "react"

import { TaskRunDetailDrawer } from "@/components/TaskManagement/TaskRunDetailDrawer"
import { TaskRunTable } from "@/components/TaskManagement/TaskRunTable"
import { TaskStats } from "@/components/TaskManagement/TaskStats"
import { Button } from "@/components/ui/button"
import { archiveTaskRun, getTaskRun, getTaskRuns } from "@/services/api"
import { useWorkbenchStore } from "@/store/workbenchStore"
import type { AppView } from "@/types/layout"
import type { TaskRunDetail, TaskRunStats, TaskRunSummary } from "@/types/task-run"

interface TaskManagementProps {
  onNavigate: (view: AppView) => void
}

const emptyStats: TaskRunStats = { total: 0, completed: 0, running: 0, failed: 0, today: 0 }

export function TaskManagement({ onNavigate }: TaskManagementProps) {
  const [items, setItems] = useState<TaskRunSummary[]>([])
  const [stats, setStats] = useState<TaskRunStats>(emptyStats)
  const [status, setStatus] = useState("")
  const [category, setCategory] = useState("")
  const [search, setSearch] = useState("")
  const [archived, setArchived] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [detail, setDetail] = useState<TaskRunDetail | null>(null)
  const loadTaskRunDraft = useWorkbenchStore((state) => state.loadTaskRunDraft)

  const loadRuns = useCallback(async () => {
    setLoading(true)
    setError("")
    try {
      const response = await getTaskRuns({ status, category, search: search.trim(), archived })
      setItems(response.items)
      setStats(response.stats)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "任务列表加载失败")
    } finally {
      setLoading(false)
    }
  }, [archived, category, search, status])

  useEffect(() => {
    const timer = window.setTimeout(() => void loadRuns(), 220)
    return () => window.clearTimeout(timer)
  }, [loadRuns])

  useEffect(() => {
    if (stats.running === 0) return
    const timer = window.setInterval(() => void loadRuns(), 5000)
    return () => window.clearInterval(timer)
  }, [loadRuns, stats.running])

  async function openDetail(publicId: string) {
    try {
      setDetail(await getTaskRun(publicId))
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "任务详情加载失败")
    }
  }

  async function archive(publicId: string) {
    try {
      await archiveTaskRun(publicId, !archived)
      setDetail(null)
      await loadRuns()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "任务归档失败")
    }
  }

  return (
    <div className="task-management-page">
      <header className="task-management-header">
        <div><span>Prediction Operations</span><h1>任务管理</h1><p>查看真实模型任务、运行状态与完整输入输出快照。</p></div>
        <Button variant="primary" onClick={() => onNavigate("workbench")}><Plus size={16} />新建预测任务</Button>
      </header>

      <TaskStats stats={stats} />

      <section className="task-list-card">
        <div className="task-list-toolbar">
          <div className="task-search"><Search size={15} /><input value={search} placeholder="搜索任务、数据集或性质" onChange={(event) => setSearch(event.target.value)} /></div>
          <label><Filter size={14} /><select value={category} onChange={(event) => setCategory(event.target.value)}><option value="">全部类型</option><option value="density">密度</option><option value="viscosity">黏度</option><option value="conductivity">电导率</option><option value="solubility">溶解度</option><option value="melting">熔点</option><option value="enthalpy">混合焓</option></select></label>
          <label><select value={status} onChange={(event) => setStatus(event.target.value)}><option value="">全部状态</option><option value="running">运行中</option><option value="completed">已完成</option><option value="failed">失败</option></select></label>
          <Button variant={archived ? "primary" : "ghost"} size="sm" onClick={() => setArchived((value) => !value)}><Archive size={14} />归档</Button>
          <Button variant="ghost" size="icon" aria-label="刷新任务" onClick={() => void loadRuns()}><RefreshCw size={15} /></Button>
        </div>
        {error && <div className="task-list-error">{error}</div>}
        <TaskRunTable items={items} loading={loading} onSelect={(id) => void openDetail(id)} onArchive={(id) => void archive(id)} />
      </section>

      {detail && (
        <TaskRunDetailDrawer
          taskRun={detail}
          onClose={() => setDetail(null)}
          onArchive={(id) => void archive(id)}
          onLoad={(taskRun) => { loadTaskRunDraft(taskRun); onNavigate("workbench") }}
        />
      )}
    </div>
  )
}
