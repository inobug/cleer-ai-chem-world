import { Activity, Cpu, Database, Gauge } from "lucide-react"

import type { TaskDefinition } from "@/types/task"

interface TaskTypeSelectProps {
  tasks: TaskDefinition[]
  value: string
  onChange: (taskKey: string) => void
}

export function TaskTypeSelect({ tasks, value, onChange }: TaskTypeSelectProps) {
  const selectedTask = tasks.find((task) => task.key === value)

  return (
    <div className="task-type-card">
      <label>
        <span>任务类型</span>
        <select value={value} onChange={(event) => onChange(event.target.value)}>
          {tasks.map((task) => <option key={task.key} value={task.key}>{task.label}</option>)}
        </select>
      </label>

      {selectedTask && (
        <div className="task-type-meta">
          <p>{selectedTask.description}</p>
          <div>
            <span><Database size={12} />{selectedTask.dataset}</span>
            <span><Cpu size={12} />{selectedTask.featurization.replaceAll("_", " ")}</span>
            <span><Gauge size={12} />{selectedTask.unit || "单位待数据集提供"}</span>
            {selectedTask.metrics?.r2 !== undefined && (
              <span><Activity size={12} />模型 R² {selectedTask.metrics.r2.toFixed(3)}</span>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
