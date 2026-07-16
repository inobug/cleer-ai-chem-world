import { Snowflake } from "lucide-react"

import type { PropertyRendererProps } from "./types"
import { allComponents } from "./types"

export function MeltingResult({ result }: PropertyRendererProps) {
  return (
    <section className="property-result-card" data-category="melting">
      <header><div><Snowflake size={16} /><span>熔点结果解读</span></div><small>固液相变</small></header>
      <div className="property-fact-grid">
        <div><span>混合组分</span><strong>{allComponents(result).length}</strong></div>
        <div><span>外部条件</span><strong>{result.context_values?.length ? `${result.context_values.length} 项` : "无"}</strong></div>
      </div>
      <p>该结果对应当前配比的相变温度预测。晶格稳定性、形状匹配与共熔效应是机理分析重点。</p>
    </section>
  )
}
