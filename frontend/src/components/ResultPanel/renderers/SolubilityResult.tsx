import { Droplets } from "lucide-react"

import type { PropertyRendererProps } from "./types"
import { formatFraction } from "./types"

export function SolubilityResult({ result }: PropertyRendererProps) {
  const groups = result.resolved_groups || []
  const isLog = result.value_scale === "log" || result.property.toLowerCase().includes("log")

  return (
    <section className="property-result-card" data-category="solubility">
      <header><div><Droplets size={16} /><span>溶解度体系拆分</span></div><small>{isLog ? "对数输出" : "线性输出"}</small></header>
      {groups.length > 0 ? (
        <div className="solubility-groups">
          {groups.map((group) => (
            <div key={group.key}>
              <span>{group.label}</span>
              <strong>{group.components.map((component) => component.input).join(" + ")}</strong>
              <small>{group.components.map((component) => formatFraction(component.fraction)).filter(Boolean).join(" / ") || "未提供比例"}</small>
            </div>
          ))}
        </div>
      ) : <p>当前结果来自旧响应；重新运行后可查看溶剂组与溶质组拆分。</p>}
      <p>结果按数据集定义的 {result.unit || result.unit_hint} 展示，不对对数值进行未经标定的反算。</p>
    </section>
  )
}
