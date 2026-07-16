import { Flame, Snowflake } from "lucide-react"

import type { PropertyRendererProps } from "./types"

export function EnthalpyResult({ result }: PropertyRendererProps) {
  const value = result.prediction_raw
  const direction = typeof value !== "number" ? "方向未知" : value < 0 ? "偏放热" : value > 0 ? "偏吸热" : "接近零"
  const isExothermic = typeof value === "number" && value < 0

  return (
    <section className="property-result-card" data-category="enthalpy">
      <header><div>{isExothermic ? <Snowflake size={16} /> : <Flame size={16} />}<span>混合焓结果解读</span></div><small>{direction}</small></header>
      <div className="enthalpy-direction" data-direction={isExothermic ? "exo" : "endo"}>
        <strong>{direction}</strong>
        <span>{typeof value === "number" && value < 0 ? "模型预测混合过程释放热量" : typeof value === "number" && value > 0 ? "模型预测混合过程吸收热量" : "需要结合预测值判断热效应"}</span>
      </div>
      <p>热效应方向直接由预测值符号解释；强度仍以数据集单位 {result.unit || result.unit_hint} 为准。</p>
    </section>
  )
}
