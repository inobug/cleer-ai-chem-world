import { BadgeCheck, ChartNoAxesCombined, Crosshair, GitCompareArrows, ListOrdered, Sigma } from "lucide-react"
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import type { PredictionResponse } from "@/services/api"

interface ModelBenchmarkChartProps {
  metrics?: PredictionResponse["metrics"]
}

const metricLabels = {
  r2: "R²",
  pearson: "Pearson",
  kendall: "Kendall",
} as const

export function ModelBenchmarkChart({ metrics }: ModelBenchmarkChartProps) {
  const availableMetrics = metrics || {}
  const chartData = (Object.keys(metricLabels) as Array<keyof typeof metricLabels>)
    .filter((key) => typeof availableMetrics[key] === "number")
    .map((key) => ({ key, name: metricLabels[key], value: availableMetrics[key] as number }))
  const domainMinimum = chartData.length > 0
    ? Math.min(-1, Math.floor(Math.min(...chartData.map((metric) => metric.value))))
    : -1

  return (
    <section className="result-section benchmark-card">
      <div className="result-section__heading">
        <div><ChartNoAxesCombined size={15} /><span>模型基准</span></div>
        <small>测试集指标</small>
      </div>

      {chartData.length > 0 ? (
        <div className="benchmark-chart" aria-label="模型测试集相关性指标图">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} layout="vertical" margin={{ top: 4, right: 16, bottom: 2, left: 4 }}>
              <CartesianGrid stroke="#edf2f8" horizontal={false} />
              <XAxis type="number" domain={[domainMinimum, 1]} tick={{ fontSize: 10, fill: "#8592a6" }} tickLine={false} axisLine={false} />
              <YAxis type="category" dataKey="name" width={58} tick={{ fontSize: 11, fill: "#536178" }} tickLine={false} axisLine={false} />
              <Tooltip cursor={{ fill: "#f5f8fc" }} formatter={(value) => [Number(value).toFixed(4), "指标值"]} />
              <Bar dataKey="value" radius={[0, 6, 6, 0]} barSize={13}>
                {chartData.map((entry, index) => <Cell key={entry.name} fill={index === 0 ? "#1565ff" : index === 1 ? "#00a7c8" : "#7c83ff"} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="benchmark-empty">该任务暂未提供测试集相关性指标。</p>
      )}

      <div className="benchmark-stat-row">
        {typeof availableMetrics.mae === "number" && <div><Crosshair size={12} /><span>MAE</span><strong>{availableMetrics.mae.toFixed(4)}</strong></div>}
        {typeof availableMetrics.mse === "number" && <div><Sigma size={12} /><span>MSE</span><strong>{availableMetrics.mse.toFixed(4)}</strong></div>}
        {chartData.map((metric) => (
          <div key={metric.name}>
            {metric.key === "r2" ? <BadgeCheck size={12} /> : metric.key === "pearson" ? <GitCompareArrows size={12} /> : <ListOrdered size={12} />}
            <span>{metric.name}</span><strong>{metric.value.toFixed(4)}</strong>
          </div>
        ))}
      </div>
    </section>
  )
}
