import { Thermometer } from "lucide-react"

import type { ContextFieldSchema } from "@/types/task"

interface ProcessConditionsProps {
  fields: ContextFieldSchema[]
  value: Record<string, number>
  onChange: (value: Record<string, number>) => void
}

export function ProcessConditions({ fields, value, onChange }: ProcessConditionsProps) {
  if (!fields.length) {
    return <div className="empty-conditions">该任务没有额外上下文条件，模型仅使用组分与配比。</div>
  }

  return (
    <div className="process-conditions">
      {fields.map((field) => (
        <label key={field.key}>
          <span>
            <Thermometer size={14} />
            <i>{field.label}</i>
            <b>{field.key}</b>
          </span>
          <input
            type="number"
            step="0.01"
            min={field.min}
            max={field.max}
            value={value[field.key] ?? field.defaultValue}
            onChange={(event) => onChange({ ...value, [field.key]: Number(event.target.value) })}
          />
          <small>{field.unit}</small>
          {(field.min !== undefined || field.max !== undefined) && (
            <em>{field.min ?? "—"}–{field.max ?? "—"} {field.unit}</em>
          )}
        </label>
      ))}
    </div>
  )
}
