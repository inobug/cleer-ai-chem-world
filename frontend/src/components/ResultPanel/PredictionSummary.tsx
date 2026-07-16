import { BrainCircuit, CheckCircle2, Clock3, Cpu, ScanLine } from "lucide-react"

import type { PredictionResponse } from "@/services/api"

interface PredictionSummaryProps {
  result: PredictionResponse
}

function formatDuration(seconds: number | undefined) {
  if (typeof seconds !== "number" || !Number.isFinite(seconds)) return "—"
  if (seconds < 1) return `${Math.round(seconds * 1000)} ms`
  return `${seconds.toFixed(2)} s`
}

export function PredictionSummary({ result }: PredictionSummaryProps) {
  const sourceUnit = result.unit || result.unit_hint
  const unit = result.value_scale === "log" && sourceUnit && !sourceUnit.toLowerCase().includes("log")
    ? `log(${sourceUnit})`
    : sourceUnit

  return (
    <section className="result-summary">
      <div className="result-summary__topline">
        <span className="result-kicker"><ScanLine size={13} />本地模型预测</span>
        <span className="result-status"><CheckCircle2 size={13} />已完成</span>
      </div>

      <div className="result-value-row">
        <div>
          <span className="result-value-label">{result.property}</span>
          <div className="result-value">
            <strong>{result.prediction}</strong>
            {unit && <span>{unit}</span>}
          </div>
        </div>
        <div className="result-provider" data-online={result.online}>
          <BrainCircuit size={16} />
          <span>分析已同步<small>{result.online ? "Cleer AI 在线" : "本地分析"}</small></span>
        </div>
      </div>

      <div className="result-timing-grid">
        <div><Cpu size={14} /><span>模型推理<strong>{formatDuration(result.compute_time)}</strong></span></div>
        <div><Clock3 size={14} /><span>完整流程<strong>{formatDuration(result.total_time)}</strong></span></div>
      </div>
    </section>
  )
}
