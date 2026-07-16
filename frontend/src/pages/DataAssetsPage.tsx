import { Braces, Database, FlaskConical, Layers3, Table2 } from "lucide-react"
import { useEffect, useState } from "react"

import { getDatasetAssets } from "@/services/api"
import type { DatasetAsset } from "@/types/assets"

import { AssetPageHeader } from "./AssetPageHeader"

function formatCount(value: number | null) {
  return value === null ? "—" : value.toLocaleString("zh-CN")
}

export function DataAssetsPage() {
  const [items, setItems] = useState<DatasetAsset[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  async function load() {
    setLoading(true)
    setError("")
    try { setItems(await getDatasetAssets()) } catch (requestError) { setError(requestError instanceof Error ? requestError.message : "数据资产加载失败") } finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  return (
    <div className="asset-page">
      <AssetPageHeader eyebrow="DATA ASSETS" title="数据资产" description="当前 CheMixHub 真实数据集、字段结构与性质任务。" count={items.length} onRefresh={() => void load()} />
      {error && <div className="asset-error">{error}</div>}
      {loading ? <div className="asset-empty">正在读取真实数据集…</div> : (
        <div className="dataset-asset-grid">
          {items.map((asset) => (
            <article className="dataset-asset-card" key={asset.key}>
              <header><span className="asset-icon"><Database size={18} /></span><div><h2>{asset.name}</h2><small>{asset.tasks.length} 个模型任务</small></div><span className="asset-live"><i />已接入</span></header>
              <div className="asset-number-grid"><div><strong>{formatCount(asset.row_count)}</strong><span>记录</span></div><div><strong>{formatCount(asset.compound_count)}</strong><span>分子</span></div><div><strong>{asset.properties.length}</strong><span>性质</span></div></div>
              <div className="asset-tags">{asset.properties.map((property) => <span key={property}><FlaskConical size={11} />{property}</span>)}</div>
              <dl className="asset-schema-list">
                <div><dt><Table2 size={12} />组分字段</dt><dd>{asset.id_columns.join(" · ") || "—"}</dd></div>
                <div><dt><Layers3 size={12} />比例字段</dt><dd>{asset.fraction_columns.join(" · ") || "无"}</dd></div>
                <div><dt><Braces size={12} />上下文</dt><dd>{asset.context_columns.join(" · ") || "无"}</dd></div>
              </dl>
              <footer><span>特征化</span><strong>{asset.featurizations.join(" / ") || "—"}</strong></footer>
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
