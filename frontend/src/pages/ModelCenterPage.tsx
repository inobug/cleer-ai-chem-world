import { Box, Cpu, Gauge, HardDrive, SlidersHorizontal } from "lucide-react"
import { useEffect, useState } from "react"

import { getModelAssets } from "@/services/api"
import type { ModelAsset } from "@/types/assets"

import { AssetPageHeader } from "./AssetPageHeader"

const categoryLabels: Record<string, string> = { density: "密度", viscosity: "黏度", conductivity: "电导率", solubility: "溶解度", melting: "熔点", enthalpy: "混合焓", unknown: "未映射" }

function formatSize(bytes: number) {
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export function ModelCenterPage() {
  const [items, setItems] = useState<ModelAsset[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  async function load() {
    setLoading(true)
    setError("")
    try { setItems(await getModelAssets()) } catch (requestError) { setError(requestError instanceof Error ? requestError.message : "模型资产加载失败") } finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  return (
    <div className="asset-page">
      <AssetPageHeader eyebrow="MODEL CENTER" title="模型中心" description="训练权重、任务映射和测试集指标均来自本地 outputs 与 config。" count={items.length} onRefresh={() => void load()} />
      {error && <div className="asset-error">{error}</div>}
      {loading ? <div className="asset-empty">正在扫描模型权重…</div> : (
        <div className="model-asset-grid">
          {items.map((model) => (
            <article className="model-asset-card" key={model.key}>
              <header><span className="asset-icon" data-tone={model.category}><Box size={18} /></span><div><span className="category-chip" data-category={model.category}>{categoryLabels[model.category] || model.category}</span><h2>{model.dataset}</h2></div><span className="asset-live"><i />{model.status}</span></header>
              <p className="model-property">{model.property || "尚未关联任务配置"}<span>{model.unit || "单位未标注"}</span></p>
              <div className="model-meta-grid"><div><Cpu size={13} /><span>设备<strong>{model.device}</strong></span></div><div><HardDrive size={13} /><span>权重<strong>{formatSize(model.size_bytes)}</strong></span></div><div><SlidersHorizontal size={13} /><span>特征化<strong>{model.featurization || "未映射"}</strong></span></div><div><Gauge size={13} /><span>R²<strong>{typeof model.metrics.r2 === "number" ? model.metrics.r2.toFixed(3) : "—"}</strong></span></div></div>
              <footer><code>{model.checkpoint}</code><small>更新于 {new Date(model.modified_at).toLocaleDateString("zh-CN")}</small></footer>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
