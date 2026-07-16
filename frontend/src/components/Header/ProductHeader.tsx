import { Atom, Bell, ChevronDown, CircleHelp } from "lucide-react"

import { Button } from "@/components/ui/button"
import { useSettingsStore } from "@/store/settingsStore"

export function ProductHeader() {
  const displayName = useSettingsStore((state) => state.displayName)
  const roleTitle = useSettingsStore((state) => state.roleTitle)
  return (
    <header className="product-header">
      <div className="brand-lockup">
        <div className="brand-mark"><Atom size={24} strokeWidth={2.4} /></div>
        <span>Cleer Property</span>
      </div>

      <div className="product-heading">
        <p className="product-heading__eyebrow">AI formulation intelligence</p>
        <h1>AI 原生配方性质预测与优化平台</h1>
        <p>融合分子结构、组分配比与工艺条件，实现关键性质预测与配方筛选。</p>
      </div>

      <div className="molecule-glow" aria-hidden="true">
        <i /><i /><i /><span /><span />
      </div>

      <div className="header-actions">
        <Button variant="ghost" size="icon" aria-label="通知"><Bell size={18} /></Button>
        <Button variant="ghost" size="icon" aria-label="帮助"><CircleHelp size={18} /></Button>
        <button className="user-profile" type="button" aria-label="用户菜单">
          <span className="avatar">{displayName.slice(0, 1)}</span>
          <span className="user-profile__copy"><strong>{displayName}</strong><small>{roleTitle}</small></span>
          <ChevronDown size={15} />
        </button>
      </div>
    </header>
  )
}
