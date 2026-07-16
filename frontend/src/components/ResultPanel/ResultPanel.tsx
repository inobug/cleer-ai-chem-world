import { motion } from "framer-motion"
import { Cpu, Download, MonitorCog, Microscope, SlidersHorizontal, Sparkles } from "lucide-react"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { useWorkbenchStore } from "@/store/workbenchStore"

import { CompositionOverview } from "./CompositionOverview"
import { ModelBenchmarkChart } from "./ModelBenchmarkChart"
import { PredictionSummary } from "./PredictionSummary"
import { PropertyResultPreview } from "./PropertyResultPreview"
import { PropertyResultRenderer } from "./renderers/registry"
import { TrendAnalysis } from "./TrendAnalysis"

function deviceLabel(device: string | null) {
  if (!device) return "未返回"
  return device.toUpperCase()
}

function AnalysisLoader({ compact = false }: { compact?: boolean }) {
  return (
    <span className="analysis-loader" data-compact={compact} aria-hidden="true">
      <i className="analysis-loader__core"><Sparkles size={compact ? 10 : 15} /></i>
      <i className="analysis-loader__orbit"><b /><b /><b /></i>
    </span>
  )
}

export function ResultPanel() {
  const result = useWorkbenchStore((state) => state.lastPrediction)
  const isPredicting = useWorkbenchStore((state) => state.isPredicting)
  const predictionStartedAt = useWorkbenchStore((state) => state.predictionStartedAt)
  const activeTask = useWorkbenchStore((state) => state.activeTask)
  const [elapsedSeconds, setElapsedSeconds] = useState(0)

  useEffect(() => {
    if (!isPredicting || !predictionStartedAt) {
      setElapsedSeconds(0)
      return
    }
    const updateElapsed = () => setElapsedSeconds(Math.floor((Date.now() - predictionStartedAt) / 1000))
    updateElapsed()
    const timer = window.setInterval(updateElapsed, 1000)
    return () => window.clearInterval(timer)
  }, [isPredicting, predictionStartedAt])

  const resultMatchesTask = Boolean(result && (!activeTask || result.task_key === activeTask.key))

  if (!resultMatchesTask) {
    if (activeTask && !isPredicting) {
      return <PropertyResultPreview task={activeTask} previousTaskLabel={result?.label} />
    }
    return (
      <div className="result-empty" data-loading={isPredicting}>
        <div className="result-empty__visual">
          {isPredicting ? <AnalysisLoader /> : <Microscope size={30} />}
        </div>
        <strong>{isPredicting ? "Cleer AI 正在分析" : "等待预测结果"}</strong>
        <p>{isPredicting ? `正在调用本地预测模型并组织专业结果 · ${elapsedSeconds}s` : "在左侧选择任务并启动预测，结果会在这里自动组织展示。"}</p>
        <div className="result-empty__steps">
          <span>解析配方</span><i />
          <span>本地推理</span><i />
          <span>AI 分析</span>
        </div>
      </div>
    )
  }

  if (!result) return null

  const contextColumns = result.context_columns || []
  const contextValues = result.context_values || []

  return (
    <motion.div className="result-panel" data-updating={isPredicting} initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      {isPredicting && (
        <div className="result-running-banner" role="status" aria-live="polite">
          <AnalysisLoader compact />
          <div><strong>Cleer AI 正在分析新结果</strong><span>上一结果暂时保留，本地预测与结果组织正在进行</span></div>
          <time>{elapsedSeconds}s</time>
          <i />
        </div>
      )}
      <div className="result-actions">
        <div><span>{result.dataset}</span><small>{result.featurization || "未标注特征化方法"}</small></div>
        <Button variant="ghost" size="sm" onClick={() => window.print()}><Download size={14} />导出</Button>
      </div>

      <PredictionSummary result={result} />
      <PropertyResultRenderer result={result} />
      <TrendAnalysis result={result} />
      <ModelBenchmarkChart metrics={result.metrics} />
      <CompositionOverview result={result} />

      <section className="result-section result-environment">
        <div className="result-section__heading"><div><MonitorCog size={15} /><span>运行信息</span></div></div>
        <dl>
          <div><dt><Cpu size={11} />计算设备</dt><dd>{deviceLabel(result.device)}</dd></div>
          {contextColumns.map((column, index) => (
            <div key={column}><dt><SlidersHorizontal size={11} />{column}</dt><dd>{contextValues[index] ?? "—"}</dd></div>
          ))}
        </dl>
      </section>

    </motion.div>
  )
}
