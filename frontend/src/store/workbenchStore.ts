import { create } from "zustand"
import { persist } from "zustand/middleware"

import { getChatHistory, resetChat, runPrediction as requestPrediction, runPredictionSweep, sendChat } from "@/services/api"
import type { PredictionResponse, PredictionSweepResponse } from "@/services/api"
import type { ChatMessage } from "@/types/chat"
import type { PredictionRequest, TaskDefinition } from "@/types/task"
import type { TaskRunDetail } from "@/types/task-run"

function message(role: ChatMessage["role"], content: string, kind: ChatMessage["kind"] = "message"): ChatMessage {
  return { id: crypto.randomUUID(), role, content, kind, createdAt: new Date().toISOString() }
}

const welcomeContent = "欢迎来到 **Cleer Property**。你可以先运行一个预测任务，也可以直接开始提问。"

interface WorkbenchStore {
  messages: ChatMessage[]
  conversations: Record<string, ChatMessage[]>
  taskScopes: Record<string, string>
  assistantScope: string
  assistantContext: string
  assistantOpen: boolean
  latestAnalysis: string
  lastPrediction: PredictionResponse | null
  providerOnline: boolean | null
  isResponding: boolean
  respondingScope: string | null
  isPredicting: boolean
  predictionStartedAt: number | null
  activeTask: TaskDefinition | null
  predictionSweep: PredictionSweepResponse | null
  isSweeping: boolean
  sweepError: string
  draftTaskRun: TaskRunDetail | null
  setActiveTask: (task: TaskDefinition) => void
  loadTaskRunDraft: (taskRun: TaskRunDetail) => void
  clearTaskRunDraft: () => void
  setAssistantContext: (scope: string, context: string, reset?: boolean) => void
  loadAssistantContext: (scope: string, context: string) => Promise<void>
  setAssistantOpen: (open: boolean) => void
  runPrediction: (request: PredictionRequest) => Promise<void>
  sendMessage: (content: string) => Promise<void>
  resetConversation: () => Promise<void>
}

export const useWorkbenchStore = create<WorkbenchStore>()(
  persist(
    (set, get) => ({
      messages: [message("assistant", welcomeContent)],
      conversations: { global: [message("assistant", welcomeContent)] },
      taskScopes: {},
      assistantScope: "global",
      assistantContext: "通用对话",
      assistantOpen: false,
      latestAnalysis: "",
      lastPrediction: null,
      providerOnline: null,
      isResponding: false,
      respondingScope: null,
      isPredicting: false,
      predictionStartedAt: null,
      activeTask: null,
      predictionSweep: null,
      isSweeping: false,
      sweepError: "",
      draftTaskRun: null,
      setActiveTask: (task) => set({ activeTask: task }),
      loadTaskRunDraft: (taskRun) => set((state) => {
        const scope = `task:${taskRun.public_id}`
        const nextMessages = state.conversations[scope] || [
          message("assistant", welcomeContent),
          ...(taskRun.result ? [
            message("user", `[历史任务] **${taskRun.task_label}**\n\n${taskRun.request.analysis_goal || "查看历史预测结果与机理分析。"}`, "prediction"),
            message("assistant", taskRun.result.analysis, "prediction"),
          ] : []),
        ]
        return {
          draftTaskRun: taskRun,
          lastPrediction: taskRun.result,
          latestAnalysis: taskRun.result?.analysis || "",
          predictionSweep: taskRun.sweep,
          sweepError: "",
          providerOnline: taskRun.result?.online ?? null,
          assistantScope: scope,
          assistantContext: `历史任务 · ${taskRun.task_label}`,
          messages: nextMessages,
          conversations: { ...state.conversations, [scope]: nextMessages },
        }
      }),
      clearTaskRunDraft: () => set({ draftTaskRun: null }),
      setAssistantContext: (scope, context, reset = false) => set((state) => {
        const nextMessages = reset ? [message("assistant", welcomeContent)] : state.conversations[scope] || [message("assistant", welcomeContent)]
        return { assistantScope: scope, assistantContext: context, messages: nextMessages, conversations: { ...state.conversations, [scope]: nextMessages } }
      }),
      loadAssistantContext: async (scope, context) => {
        get().setAssistantContext(scope, context)
        try {
          const response = await getChatHistory(scope, context)
          let predictionPending = false
          const history = response.messages.map((item) => {
            const isPredictionUser = item.role === "user" && (
              item.content.startsWith("[预测任务]")
              || item.content.startsWith("[历史任务]")
              || item.content.startsWith("已完成预测任务")
            )
            if (isPredictionUser) predictionPending = true
            const kind = isPredictionUser || (item.role === "assistant" && predictionPending) ? "prediction" : "message"
            if (item.role === "assistant") predictionPending = false
            return message(item.role, item.content, kind)
          })
          if (!history.length || get().assistantScope !== scope) return
          set((state) => ({ messages: history, conversations: { ...state.conversations, [scope]: history } }))
        } catch {
          // Keep the locally persisted conversation when the database is unavailable.
        }
      },
      setAssistantOpen: (assistantOpen) => set({ assistantOpen }),
      runPrediction: async (request) => {
        const scope = `workbench:${request.task.key}:${Date.now()}`
        const userMessage = message("user", `[预测任务] **${request.task.label}**\n\n${request.analysisText || `请预测 ${request.task.property}，并解释该体系的结构–性质关系。`}`, "prediction")
        set((state) => ({
          isResponding: true,
          respondingScope: scope,
          isPredicting: true,
          predictionStartedAt: Date.now(),
          activeTask: request.task,
          taskScopes: { ...state.taskScopes, [request.task.key]: scope },
          assistantScope: scope,
          assistantContext: `工作台 · ${request.task.label}`,
          messages: [userMessage],
          conversations: { ...state.conversations, [scope]: [userMessage] },
          predictionSweep: null,
          isSweeping: false,
          sweepError: "",
        }))
        try {
          const result = await requestPrediction(request, scope)
          const assistantMessage = message("assistant", result.analysis, "prediction")
          set((state) => ({
            isResponding: false,
            respondingScope: null,
            isPredicting: false,
            predictionStartedAt: null,
            latestAnalysis: result.analysis,
            lastPrediction: result,
            providerOnline: result.online,
            messages: state.assistantScope === scope ? [...state.messages, assistantMessage] : state.messages,
            conversations: { ...state.conversations, [scope]: [...(state.conversations[scope] || []), assistantMessage] },
          }))
          set({ isSweeping: true })
          try {
            const sweep = await runPredictionSweep(request, result.task_run_id)
            set({ predictionSweep: sweep, isSweeping: false, sweepError: "" })
          } catch (error) {
            set({ predictionSweep: null, isSweeping: false, sweepError: error instanceof Error ? error.message : "趋势扫描失败" })
          }
        } catch (error) {
          const errorMessage = message("assistant", `预测失败：${error instanceof Error ? error.message : "未知错误"}`)
          set((state) => ({
            isResponding: false,
            respondingScope: null,
            isPredicting: false,
            predictionStartedAt: null,
            isSweeping: false,
            providerOnline: false,
            messages: state.assistantScope === scope ? [...state.messages, errorMessage] : state.messages,
            conversations: { ...state.conversations, [scope]: [...(state.conversations[scope] || []), errorMessage] },
          }))
        }
      },
      sendMessage: async (content) => {
        const scope = get().assistantScope
        const context = get().assistantContext
        const userMessage = message("user", content)
        set((state) => ({
          isResponding: true,
          respondingScope: scope,
          messages: [...state.messages, userMessage],
          conversations: { ...state.conversations, [scope]: [...(state.conversations[scope] || []), userMessage] },
        }))
        try {
          const result = await sendChat(content, scope, context)
          const assistantMessage = message("assistant", result.assistant)
          set((state) => ({
            isResponding: false,
            respondingScope: null,
            providerOnline: result.online,
            messages: state.assistantScope === scope ? [...state.messages, assistantMessage] : state.messages,
            conversations: { ...state.conversations, [scope]: [...(state.conversations[scope] || []), assistantMessage] },
          }))
        } catch (error) {
          const errorMessage = message("assistant", `对话请求失败：${error instanceof Error ? error.message : "未知错误"}`)
          set((state) => ({
            isResponding: false,
            respondingScope: null,
            providerOnline: false,
            messages: state.assistantScope === scope ? [...state.messages, errorMessage] : state.messages,
            conversations: { ...state.conversations, [scope]: [...(state.conversations[scope] || []), errorMessage] },
          }))
        }
      },
      resetConversation: async () => {
        const scope = get().assistantScope
        try { await resetChat(scope) } finally {
          const welcome = message("assistant", welcomeContent)
          set((state) => ({ messages: [welcome], conversations: { ...state.conversations, [scope]: [welcome] }, latestAnalysis: "", providerOnline: null, isResponding: false, respondingScope: null }))
        }
      },
    }),
    {
      name: "cleer-property-workbench-real-v3",
      partialize: (state) => ({
        messages: state.messages,
        conversations: state.conversations,
        taskScopes: state.taskScopes,
        assistantScope: state.assistantScope,
        assistantContext: state.assistantContext,
        latestAnalysis: state.latestAnalysis,
        lastPrediction: state.lastPrediction,
        predictionSweep: state.predictionSweep,
        activeTask: state.activeTask,
      }),
    },
  ),
)
