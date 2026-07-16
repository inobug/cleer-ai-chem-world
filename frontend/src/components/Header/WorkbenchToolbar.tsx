import { Clock3, Plus } from "lucide-react"

import { Button } from "@/components/ui/button"
import type { AppView } from "@/types/layout"
import { useWorkbenchStore } from "@/store/workbenchStore"

interface WorkbenchToolbarProps {
  onNavigate: (view: AppView) => void
}

export function WorkbenchToolbar({ onNavigate }: WorkbenchToolbarProps) {
  const isPredicting = useWorkbenchStore((state) => state.isPredicting)
  const isSweeping = useWorkbenchStore((state) => state.isSweeping)
  const status = isPredicting ? "Cleer AI 正在分析" : isSweeping ? "正在计算响应曲线" : "工作区已就绪"
  return (
    <div className="workbench-toolbar">
      <Button variant="primary" size="sm" onClick={() => onNavigate("workbench")}><Plus size={15} />新建任务</Button>
      <Button variant="secondary" size="sm" onClick={() => onNavigate("tasks")}><Clock3 size={15} />历史任务</Button>
      <span className="workbench-toolbar__status" data-busy={isPredicting || isSweeping}><i />{status}</span>
    </div>
  )
}
