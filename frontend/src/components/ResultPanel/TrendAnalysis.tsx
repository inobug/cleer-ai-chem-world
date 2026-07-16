import { ChartSpline, LoaderCircle, Timer } from "lucide-react"
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import type { PredictionResponse } from "@/services/api"
import { useWorkbenchStore } from "@/store/workbenchStore"

interface TrendAnalysisProps {
  result: PredictionResponse
}

function formatNumber(value: number) {
  if (Math.abs(value) >= 1000 || (Math.abs(value) > 0 && Math.abs(value) < 0.001)) return value.toExponential(3)
  return Number(value.toPrecision(5)).toString()
}

export function TrendAnalysis({ result }: TrendAnalysisProps) {
  const sweep = useWorkbenchStore((state) => state.predictionSweep)
  const isSweeping = useWorkbenchStore((state) => state.isSweeping)
  const sweepError = useWorkbenchStore((state) => state.sweepError)
  const sourceUnit = sweep?.unit || result.unit || result.unit_hint
  const resultUnit = sweep?.value_scale === "log" && sourceUnit && !sourceUnit.toLowerCase().includes("log")
    ? `log(${sourceUnit})`
    : sourceUnit

  return (
    <section className="result-section trend-card">
      <div className="result-section__heading">
        <div><ChartSpline size={15} /><span>模型响应趋势</span></div>
        <small>{sweep?.available ? `${sweep.points.length} 个真实推理点` : "本地批量推理"}</small>
      </div>

      {isSweeping ? (
        <div className="trend-loading">
          <LoaderCircle className="is-spinning" size={18} />
          <div><strong>正在计算响应曲线</strong><span>主预测已完成，正在扫描其余参数点</span></div>
        </div>
      ) : sweep?.available && sweep.axis && sweep.points.length > 1 ? (
        <>
          <div className="trend-chart" aria-label={`${sweep.axis.label}模型响应曲线`}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={sweep.points} margin={{ top: 8, right: 10, bottom: 4, left: -12 }}>
                <defs>
                  <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#1565ff" stopOpacity={0.24} />
                    <stop offset="100%" stopColor="#1565ff" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#edf2f8" strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="x"
                  tick={{ fontSize: 9, fill: "#8190a3" }}
                  tickFormatter={(value) => formatNumber(Number(value))}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis
                  domain={["auto", "auto"]}
                  tick={{ fontSize: 9, fill: "#8190a3" }}
                  tickFormatter={(value) => formatNumber(Number(value))}
                  tickLine={false}
                  axisLine={false}
                />
                <Tooltip
                  labelFormatter={(value) => `${sweep.axis?.label}: ${formatNumber(Number(value))} ${sweep.axis?.unit || ""}`}
                  formatter={(value) => [`${formatNumber(Number(value))} ${resultUnit || ""}`, result.property]}
                />
                <ReferenceLine x={sweep.axis.current_value} stroke="#00a9c8" strokeDasharray="4 3" />
                <Area type="monotone" dataKey="y" stroke="#1565ff" strokeWidth={2.2} fill="url(#trendFill)" activeDot={{ r: 4 }} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <div className="trend-meta">
            <span><ChartSpline size={12} />{sweep.axis.label}（{sweep.axis.unit || "无单位"}）</span>
            <span><Timer size={12} />{sweep.compute_time?.toFixed(2) || "—"} s</span>
          </div>
          <p className="trend-disclaimer">曲线由当前模型逐点推理生成，用于观察模型响应，不代表实验测量数据。</p>
        </>
      ) : (
        <div className="trend-unavailable">
          <ChartSpline size={18} />
          <div><strong>当前任务暂无可扫描轴</strong><span>{sweepError || sweep?.reason || "需要温度上下文或可变二元配比。"}</span></div>
        </div>
      )}
    </section>
  )
}
