import { BrainCircuit, CheckCircle2, KeyRound, RefreshCw, Server, Settings2, WifiOff } from "lucide-react"
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { getAnalysisProviders } from "@/services/api"
import type { AnalysisProvider } from "@/types/assets"

import { AssetPageHeader } from "./AssetPageHeader"

export function AnalysisToolsPage() {
  const [items, setItems] = useState<AnalysisProvider[]>([])
  const [loading, setLoading] = useState(true)

  async function load() {
    setLoading(true)
    try { setItems(await getAnalysisProviders()) } finally { setLoading(false) }
  }

  useEffect(() => { void load() }, [])

  return (
    <div className="asset-page">
      <AssetPageHeader eyebrow="ANALYSIS TOOLS" title="分析工具" description="管理机理分析与连续对话模型。当前仅展示已配置的真实服务。" count={items.length} onRefresh={() => void load()} />
      {loading ? <div className="asset-empty">正在读取模型服务配置…</div> : <div className="provider-grid">
        {items.map((provider) => (
          <article className="provider-card" key={provider.key}>
            <header><span className="asset-icon"><BrainCircuit size={19} /></span><div><h2>{provider.model}</h2><small>{provider.provider}</small></div><span className="provider-status" data-online={provider.online}>{provider.online ? <CheckCircle2 size={13} /> : <WifiOff size={13} />}{provider.status}</span></header>
            <p>{provider.role}</p>
            <dl><div><dt><Server size={12} />Base URL</dt><dd>{provider.base_url}</dd></div><div><dt><KeyRound size={12} />API Key</dt><dd>{provider.configured ? "已通过环境变量配置" : "未配置"}</dd></div></dl>
            <footer><Button variant="secondary" size="sm" onClick={() => void load()}><RefreshCw size={13} />刷新状态</Button><span><Settings2 size={13} />默认解释服务</span></footer>
          </article>
        ))}
      </div>}
    </div>
  )
}
