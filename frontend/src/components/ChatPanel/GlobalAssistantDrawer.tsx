import { Bot, ChevronRight, Globe2, X } from "lucide-react"

import { ChatPanel } from "@/components/ChatPanel/ChatPanel"
import { useWorkbenchStore } from "@/store/workbenchStore"

export function GlobalAssistantDrawer() {
  const open = useWorkbenchStore((state) => state.assistantOpen)
  const activeTask = useWorkbenchStore((state) => state.activeTask)
  const scope = useWorkbenchStore((state) => state.assistantScope)
  const taskScopes = useWorkbenchStore((state) => state.taskScopes)
  const conversations = useWorkbenchStore((state) => state.conversations)
  const lastPrediction = useWorkbenchStore((state) => state.lastPrediction)
  const context = useWorkbenchStore((state) => state.assistantContext)
  const loadContext = useWorkbenchStore((state) => state.loadAssistantContext)
  const setOpen = useWorkbenchStore((state) => state.setAssistantOpen)
  if (!open) return null

  const persistedTaskScope = activeTask
    ? Object.keys(conversations)
      .filter((key) => key.startsWith(`workbench:${activeTask.key}:`))
      .sort()
      .at(-1)
    : undefined
  const completedTaskScope = activeTask && lastPrediction?.task_key === activeTask.key
    ? lastPrediction.assistant_scope || taskScopes[activeTask.key]
    : activeTask
      ? taskScopes[activeTask.key] || persistedTaskScope
    : undefined
  const workbenchScope = activeTask
    ? (scope.startsWith("workbench:") || scope.startsWith("task:")
      ? scope
      : completedTaskScope || `workbench:${activeTask.key}:draft`)
    : "global"

  return (
    <aside className="global-assistant-drawer" aria-label="Cleer AI 全局助手">
      <header className="global-assistant-drawer__header">
        <div><span className="global-assistant-drawer__icon"><Bot size={17} /></span><div><strong>Cleer AI</strong><small>{context}</small></div></div>
        <button type="button" aria-label="收起 Cleer AI" onClick={() => setOpen(false)}><X size={17} /></button>
      </header>
      <div className="assistant-context-switcher" role="tablist" aria-label="AI 上下文">
        <button type="button" role="tab" aria-selected={scope === "global"} onClick={() => void loadContext("global", "通用对话")}><Globe2 size={13} />通用对话</button>
        {activeTask && <button type="button" role="tab" aria-selected={scope.startsWith("workbench:") || scope.startsWith("task:")} onClick={() => void loadContext(workbenchScope, `工作台 · ${activeTask.label}`)}><ChevronRight size={13} />当前任务</button>}
      </div>
      <ChatPanel />
    </aside>
  )
}
