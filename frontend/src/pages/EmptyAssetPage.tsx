import { FlaskConical, LibraryBig, PackageOpen } from "lucide-react"

import type { AppView } from "@/types/layout"

interface EmptyAssetPageProps { kind: Extract<AppView, "recipes" | "knowledge"> }

export function EmptyAssetPage({ kind }: EmptyAssetPageProps) {
  const recipes = kind === "recipes"
  return (
    <div className="asset-page asset-empty-page">
      <div className="asset-empty-hero"><span className="asset-empty-hero__icon">{recipes ? <FlaskConical size={28} /> : <LibraryBig size={28} />}</span><span>{recipes ? "RECIPE LIBRARY" : "KNOWLEDGE BASE"}</span><h1>{recipes ? "配方库" : "知识库"}</h1><p>{recipes ? "配方优化完成后，这里将保存经过模型筛选的配方版本。" : "接入化学领域 RAG 后，这里将管理文献、SDS、实验记录与分析报告。"}</p><div><PackageOpen size={14} />当前尚未导入{recipes ? "优化配方" : "知识资产"}</div></div>
    </div>
  )
}
