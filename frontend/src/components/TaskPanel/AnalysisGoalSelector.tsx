import { analysisGoals } from "@/components/TaskPanel/task-options"
import { cn } from "@/lib/utils"

interface AnalysisGoalSelectorProps {
  value: string[]
  text: string
  onChange: (value: string[]) => void
  onTextChange: (value: string) => void
}

export function AnalysisGoalSelector({ value, text, onChange, onTextChange }: AnalysisGoalSelectorProps) {
  function toggle(goal: string) {
    onChange(value.includes(goal) ? value.filter((item) => item !== goal) : [...value, goal])
  }

  return (
    <div className="analysis-goal-editor">
      <div className="analysis-goals">
        {analysisGoals.map((goal) => (
          <button
            className={cn(value.includes(goal) && "is-active")}
            type="button"
            aria-pressed={value.includes(goal)}
            key={goal}
            onClick={() => toggle(goal)}
          >
            {goal}
          </button>
        ))}
      </div>
      <textarea
        rows={2}
        value={text}
        placeholder="例如：解释为什么该体系的密度偏高。"
        onChange={(event) => onTextChange(event.target.value)}
      />
    </div>
  )
}
