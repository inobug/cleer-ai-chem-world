import { Archive, ArchiveRestore, ChevronRight, LoaderCircle } from "lucide-react"

import type { TaskRunStatus, TaskRunSummary } from "@/types/task-run"

interface TaskRunTableProps {
  items: TaskRunSummary[]
  loading: boolean
  onSelect: (publicId: string) => void
  onArchive: (publicId: string) => void
}

const statusLabels: Record<TaskRunStatus, string> = {
  running: "运行中",
  completed: "已完成",
  failed: "失败",
}

const categoryLabels: Record<string, string> = {
  density: "密度",
  viscosity: "黏度",
  conductivity: "电导率",
  solubility: "溶解度",
  melting: "熔点",
  enthalpy: "混合焓",
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value))
}

export function TaskRunTable({ items, loading, onSelect, onArchive }: TaskRunTableProps) {
  if (loading) {
    return <div className="task-table-state"><LoaderCircle className="is-spinning" size={20} />正在读取任务记录…</div>
  }

  if (items.length === 0) {
    return <div className="task-table-state"><strong>暂无符合条件的任务</strong><span>从工作台运行一次真实预测后，记录会自动出现在这里。</span></div>
  }

  return (
    <div className="task-run-table-wrap">
      <table className="task-run-table">
        <thead><tr><th>任务</th><th>类型 / 数据集</th><th>状态</th><th>预测结果</th><th>创建时间</th><th aria-label="操作" /></tr></thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.public_id} onClick={() => onSelect(item.public_id)}>
              <td><strong>{item.name}</strong><small>{item.property_name}</small></td>
              <td><span className="category-chip" data-category={item.category}>{categoryLabels[item.category] || item.category}</span><small>{item.dataset_name}</small></td>
              <td><span className="task-status" data-status={item.status}><i />{statusLabels[item.status]}</span></td>
              <td>{item.prediction_text ? <strong className="task-prediction">{item.prediction_text} <small>{item.unit_text}</small></strong> : <span className="task-muted">—</span>}</td>
              <td><time>{formatDate(item.created_at)}</time></td>
              <td>
                <button type="button" aria-label={item.is_archived ? "恢复任务" : "归档任务"} title={item.is_archived ? "恢复" : "归档"} onClick={(event) => { event.stopPropagation(); onArchive(item.public_id) }}>{item.is_archived ? <ArchiveRestore size={14} /> : <Archive size={14} />}</button>
                <ChevronRight size={15} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
