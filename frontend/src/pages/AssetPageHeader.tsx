import { RefreshCw } from "lucide-react"

import { Button } from "@/components/ui/button"

interface AssetPageHeaderProps {
  eyebrow: string
  title: string
  description: string
  count?: number
  onRefresh?: () => void
}

export function AssetPageHeader({ eyebrow, title, description, count, onRefresh }: AssetPageHeaderProps) {
  return (
    <header className="asset-page-header">
      <div><span>{eyebrow}</span><h1>{title}{typeof count === "number" && <em>{count}</em>}</h1><p>{description}</p></div>
      {onRefresh && <Button variant="secondary" size="sm" onClick={onRefresh}><RefreshCw size={14} />刷新资产</Button>}
    </header>
  )
}
