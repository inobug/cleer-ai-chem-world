import { Boxes } from "lucide-react"

import type { PropertyRendererProps } from "./types"
import { allComponents, findTemperature } from "./types"

export function DensityResult({ result }: PropertyRendererProps) {
  const temperature = findTemperature(result)
  const componentCount = allComponents(result).length

  return (
    <section className="property-result-card" data-category="density">
      <header><div><Boxes size={16} /><span>密度结果解读</span></div><small>体积与堆积</small></header>
      <div className="property-fact-grid">
        <div><span>体系规模</span><strong>{componentCount} 组分</strong></div>
        <div><span>预测条件</span><strong>{temperature || "无温度输入"}</strong></div>
      </div>
      <p>该数值是当前组成与条件下的单点密度预测。组分比例、分子体积和混合堆积共同决定结果。</p>
    </section>
  )
}
