import { Archive, ArchiveRestore, ArrowUpRight, Bot, CalendarClock, ChartSpline, Database, FlaskConical, X } from "lucide-react"
import ReactMarkdown from "react-markdown"

import { Button } from "@/components/ui/button"
import type { TaskRunDetail } from "@/types/task-run"

interface TaskRunDetailDrawerProps {
  taskRun: TaskRunDetail
  onClose: () => void
  onLoad: (taskRun: TaskRunDetail) => void
  onArchive: (publicId: string) => void
}

const statusLabels = { running: "运行中", completed: "已完成", failed: "失败" }

export function TaskRunDetailDrawer({ taskRun, onClose, onLoad, onArchive }: TaskRunDetailDrawerProps) {
  return (
    <div className="task-detail-backdrop" role="presentation" onMouseDown={onClose}>
      <aside className="task-detail-drawer" role="dialog" aria-modal="true" aria-label="任务详情" onMouseDown={(event) => event.stopPropagation()}>
        <header>
          <div><span className="category-chip" data-category={taskRun.category}>{taskRun.category}</span><h2>{taskRun.name}</h2><p>{taskRun.task_label}</p></div>
          <button type="button" aria-label="关闭详情" onClick={onClose}><X size={18} /></button>
        </header>

        <div className="task-detail-content">
          <section className="task-detail-result">
            <div><span>预测结果</span><strong>{taskRun.prediction_text || "—"}<small>{taskRun.unit_text}</small></strong></div>
            <span className="task-status" data-status={taskRun.status}><i />{statusLabels[taskRun.status]}</span>
          </section>

          <section className="task-detail-section">
            <h3><FlaskConical size={15} />输入快照</h3>
            <dl>
              <div><dt>组分</dt><dd>{taskRun.request.components || "—"}</dd></div>
              <div><dt>摩尔分数</dt><dd>{taskRun.request.fractions || "—"}</dd></div>
              <div><dt>上下文</dt><dd>{taskRun.request.context || "无"}</dd></div>
              <div><dt>分析目标</dt><dd>{taskRun.request.analysis_goal || "默认分析"}</dd></div>
            </dl>
          </section>

          <section className="task-detail-section task-detail-meta">
            <h3><Database size={15} />模型与数据</h3>
            <div><span>数据集<strong>{taskRun.dataset_name}</strong></span><span>特征化<strong>{taskRun.result?.featurization || "—"}</strong></span></div>
            <div><span>计算设备<strong>{taskRun.result?.device?.toUpperCase() || "—"}</strong></span><span>AI解释<strong>{taskRun.model_online ? "在线" : "本地"}</strong></span></div>
          </section>

          {taskRun.result?.analysis && (
            <section className="task-detail-section task-detail-analysis">
              <h3><Bot size={15} />完整机理分析</h3>
              <div className="markdown-content"><ReactMarkdown>{taskRun.result.analysis}</ReactMarkdown></div>
            </section>
          )}

          <section className="task-detail-section task-detail-meta">
            <h3><ChartSpline size={15} />趋势扫描</h3>
            {taskRun.sweep?.available ? (
              <div><span>扫描轴<strong>{taskRun.sweep.axis?.label}</strong></span><span>推理点<strong>{taskRun.sweep.points.length}</strong></span></div>
            ) : <p>该任务未保存趋势扫描数据。</p>}
          </section>

          <section className="task-detail-section task-detail-meta">
            <h3><CalendarClock size={15} />运行时间</h3>
            <div><span>创建<strong>{new Date(taskRun.created_at).toLocaleString("zh-CN")}</strong></span><span>完成<strong>{taskRun.completed_at ? new Date(taskRun.completed_at).toLocaleString("zh-CN") : "—"}</strong></span></div>
          </section>

          {taskRun.error_message && <div className="task-detail-error">{taskRun.error_message}</div>}
        </div>

        <footer>
          <Button variant="ghost" onClick={() => onArchive(taskRun.public_id)}>{taskRun.is_archived ? <ArchiveRestore size={14} /> : <Archive size={14} />}{taskRun.is_archived ? "恢复" : "归档"}</Button>
          <Button variant="primary" onClick={() => onLoad(taskRun)}><ArrowUpRight size={15} />载入工作台复跑</Button>
        </footer>
        <div className="task-detail-ai"><Bot size={14} />任务快照来自真实本地预测与在线分析结果</div>
      </aside>
    </div>
  )
}
