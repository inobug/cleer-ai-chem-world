import { Bot, LoaderCircle, Paperclip, Send, Sparkles, Trash2 } from "lucide-react"
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react"
import ReactMarkdown from "react-markdown"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { useWorkbenchStore } from "@/store/workbenchStore"

type ChatView = "conversation" | "analysis"

function formatTime(iso: string) {
  return new Intl.DateTimeFormat("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso))
}

export function ChatPanel() {
  const [view, setView] = useState<ChatView>("conversation")
  const [input, setInput] = useState("")
  const scrollRef = useRef<HTMLDivElement>(null)
  const messages = useWorkbenchStore((state) => state.messages)
  const latestAnalysis = [...messages].reverse().find((item) => item.role === "assistant" && item.kind === "prediction")?.content || ""
  const isResponding = useWorkbenchStore((state) => state.isResponding)
  const respondingScope = useWorkbenchStore((state) => state.respondingScope)
  const assistantScope = useWorkbenchStore((state) => state.assistantScope)
  const providerOnline = useWorkbenchStore((state) => state.providerOnline)
  const sendMessage = useWorkbenchStore((state) => state.sendMessage)
  const resetConversation = useWorkbenchStore((state) => state.resetConversation)
  const isScopeResponding = isResponding && respondingScope === assistantScope

  useEffect(() => {
    if (view === "conversation") {
      scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" })
    }
  }, [messages, view])

  async function submit(event?: FormEvent) {
    event?.preventDefault()
    const content = input.trim()
    if (!content || isResponding) return
    setInput("")
    setView("conversation")
    await sendMessage(content)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault()
      void submit()
    }
  }

  return (
    <div className="chat-panel">
      <div className="chat-toolbar">
        <div className="chat-tabs" role="tablist" aria-label="AI 工作区视图">
          <button
            type="button"
            role="tab"
            aria-selected={view === "conversation"}
            onClick={() => setView("conversation")}
          >
            对话记录 <span>{messages.length}</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={view === "analysis"}
            onClick={() => setView("analysis")}
          >
            最近分析 {latestAnalysis && <i />}
          </button>
        </div>
        <div className="chat-model" data-online={providerOnline === null ? "unknown" : providerOnline}>
          <i />Qwen 3.7 Plus
          <small>{providerOnline === null ? "待连接" : providerOnline ? "在线" : "本地降级"}</small>
        </div>
        <Button variant="ghost" size="icon" aria-label="清空对话" onClick={() => void resetConversation()}>
          <Trash2 size={15} />
        </Button>
      </div>

      {view === "conversation" ? (
        <div className="message-list" ref={scrollRef}>
          {messages.map((item) => (
            <article className={cn("chat-message", `chat-message--${item.role}`)} key={item.id}>
              {item.role === "assistant" && (
                <div className="chat-message__avatar"><Bot size={17} /></div>
              )}
              <div className="chat-message__body">
                {item.kind === "prediction" && item.role === "assistant" && (
                  <div className="prediction-message-label"><Sparkles size={13} />预测与机理分析</div>
                )}
                <div className="markdown-content"><ReactMarkdown>{item.content}</ReactMarkdown></div>
                <time>{formatTime(item.createdAt)}</time>
              </div>
            </article>
          ))}
          {isScopeResponding && (
            <div className="chat-thinking"><LoaderCircle size={15} />Cleer AI 正在分析…</div>
          )}
        </div>
      ) : (
        <div className="latest-analysis">
          {latestAnalysis ? (
            <div className="markdown-content"><ReactMarkdown>{latestAnalysis}</ReactMarkdown></div>
          ) : (
            <div className="latest-analysis__empty">
              <Sparkles size={24} />
              <strong>尚无机理分析</strong>
              <p>在左侧配置任务并启动预测后，最近一次完整分析会保留在这里。</p>
            </div>
          )}
        </div>
      )}

      <form className="chat-composer" onSubmit={submit}>
        <Button variant="ghost" size="icon" type="button" aria-label="添加附件"><Paperclip size={17} /></Button>
        <textarea
          rows={2}
          value={input}
          placeholder="继续追问当前预测，Enter 发送，Shift + Enter 换行"
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        <Button variant="primary" size="icon" type="submit" aria-label="发送" disabled={!input.trim() || isResponding}>
          <Send size={16} />
        </Button>
      </form>
    </div>
  )
}
