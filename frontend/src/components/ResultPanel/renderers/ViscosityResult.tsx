import { Gauge, Thermometer } from "lucide-react"

import type { PropertyRendererProps } from "./types"
import { findTemperature } from "./types"

export function ViscosityResult({ result }: PropertyRendererProps) {
  const temperature = findTemperature(result)
  const isLog = result.value_scale === "log" || result.property.toLowerCase().includes("log")

  return (
    <section className="property-result-card" data-category="viscosity">
      <header><div><Gauge size={16} /><span>黏度结果解读</span></div><small>{isLog ? "对数尺度" : "线性尺度"}</small></header>
      <div className="property-fact-grid">
        <div><span>输出尺度</span><strong>{isLog ? "Log viscosity" : "Viscosity"}</strong></div>
        <div><span><Thermometer size={11} />预测温度</span><strong>{temperature || "未提供"}</strong></div>
      </div>
      <p>当前仅完成该温度点的真实推理；温度敏感性需要执行多温度扫描后才能生成。</p>
    </section>
  )
}
