import { CheckCircle2, CircleGauge, Clock3, ListChecks, XCircle } from "lucide-react"

import type { TaskRunStats } from "@/types/task-run"

interface TaskStatsProps {
  stats: TaskRunStats
}

const cards = [
  { key: "total", label: "全部任务", icon: ListChecks, tone: "blue" },
  { key: "today", label: "今日运行", icon: Clock3, tone: "cyan" },
  { key: "completed", label: "已完成", icon: CheckCircle2, tone: "green" },
  { key: "running", label: "运行中", icon: CircleGauge, tone: "amber" },
  { key: "failed", label: "失败", icon: XCircle, tone: "red" },
] as const

export function TaskStats({ stats }: TaskStatsProps) {
  return (
    <div className="task-stats">
      {cards.map(({ key, label, icon: Icon, tone }) => (
        <article className="task-stat-card" data-tone={tone} key={key}>
          <span><Icon size={17} /></span>
          <div><strong>{stats[key]}</strong><small>{label}</small></div>
        </article>
      ))}
    </div>
  )
}
