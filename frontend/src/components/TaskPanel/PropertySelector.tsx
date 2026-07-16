import { propertyOptions } from "@/components/TaskPanel/task-options"
import type { PropertyCategory } from "@/types/task"

interface PropertySelectorProps {
  value: PropertyCategory
  onChange: (value: PropertyCategory) => void
}

export function PropertySelector({ value, onChange }: PropertySelectorProps) {
  return (
    <div className="property-selector" role="radiogroup" aria-label="预测目标">
      {propertyOptions.map(({ id, label, english, icon: Icon }) => (
        <button
          key={id}
          type="button"
          role="radio"
          aria-checked={value === id}
          title={english}
          onClick={() => onChange(id)}
        >
          <Icon size={15} />
          <span>{label}</span>
        </button>
      ))}
    </div>
  )
}
