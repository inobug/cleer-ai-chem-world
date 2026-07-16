import { create } from "zustand"
import { persist } from "zustand/middleware"

import { resetChat, runPrediction as requestPrediction, runPredictionSweep, sendChat } from "@/services/api"
import type { PredictionResponse, PredictionSweepResponse } from "@/services/api"
import type { ChatMessage } from "@/types/chat"
import type { PredictionRequest, TaskDefinition } from "@/types/task"
import type { TaskRunDetail } from "@/types/task-run"

function message(role: ChatMessage["role"], content: string, kind: ChatMessage["kind"] = "message"): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role,
    content,
    kind,
    createdAt: new Date().toISOString(),
  }
}

const welcomeContent = "欢迎来到 **Cleer Property**。你可以先运行一个预测任务，也可以直接开始提问。"

interface WorkbenchStore {
  messages: ChatMessage[]
  latestAnalysis: string
  lastPrediction: PredictionResponse | null
  providerOnline: boolean | null
  isResponding: boolean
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
  runPrediction: (request: PredictionRequest) => Promise<void>
  sendMessage: (content: string) => Promise<void>
  resetConversation: () => Promise<void>
}

export const useWorkbenchStore = create<WorkbenchStore>()(
  persist(
    (set) => ({
      messages: [message("assistant", welcomeContent)],
      latestAnalysis: "",
      lastPrediction: null,
      providerOnline: null,
      isResponding: false,
      isPredicting: false,
      predictionStartedAt: null,
      activeTask: null,
      predictionSweep: null,
      isSweeping: false,
      sweepError: "",
      draftTaskRun: null,
      setActiveTask: (task) => set({ activeTask: task }),
      loadTaskRunDraft: (taskRun) => set({
        draftTaskRun: taskRun,
        lastPrediction: null,
        latestAnalysis: "",
        predictionSweep: null,
        sweepError: "",
        providerOnline: null,
      }),
      clearTaskRunDraft: () => set({ draftTaskRun: null }),
      runPrediction: async (request) => {
        const userContent = `[预测任务] **${request.task.label}**\n\n${request.analysisText || `请预测 ${request.task.property}，并解释该体系的结构–性质关系。`}`
        set((state) => ({
          isResponding: true,
          isPredicting: true,
          predictionStartedAt: Date.now(),
          activeTask: request.task,
          predictionSweep: null,
          isSweeping: false,
          sweepError: "",
          messages: [...state.messages, message("user", userContent, "prediction")],
        }))
        try {
          const result = await requestPrediction(request)
          set((state) => ({
            isResponding: false,
            isPredicting: false,
            predictionStartedAt: null,
            latestAnalysis: result.analysis,
            lastPrediction: result,
            providerOnline: result.online,
            messages: [...state.messages, message("assistant", result.analysis, "prediction")],
          }))
          set({ isSweeping: true })
          try {
            const sweep = await runPredictionSweep(request, result.task_run_id)
            set({ predictionSweep: sweep, isSweeping: false, sweepError: "" })
          } catch (error) {
            set({
              predictionSweep: null,
              isSweeping: false,
              sweepError: error instanceof Error ? error.message : "趋势扫描失败",
            })
          }
        } catch (error) {
          const content = `预测失败：${error instanceof Error ? error.message : "未知错误"}`
          set((state) => ({
            isResponding: false,
            isPredicting: false,
            predictionStartedAt: null,
            isSweeping: false,
            providerOnline: false,
            messages: [...state.messages, message("assistant", content)],
          }))
        }
      },
      sendMessage: async (content) => {
        set((state) => ({
          isResponding: true,
          messages: [...state.messages, message("user", content)],
        }))
        try {
          const result = await sendChat(content)
          set((state) => ({
            isResponding: false,
            providerOnline: result.online,
            messages: [...state.messages, message("assistant", result.assistant)],
          }))
        } catch (error) {
          const reply = `对话请求失败：${error instanceof Error ? error.message : "未知错误"}`
          set((state) => ({
            isResponding: false,
            providerOnline: false,
            messages: [...state.messages, message("assistant", reply)],
          }))
        }
      },
      resetConversation: async () => {
        try {
          await resetChat()
        } finally {
          set({
            messages: [message("assistant", welcomeContent)],
            latestAnalysis: "",
            lastPrediction: null,
            providerOnline: null,
            isResponding: false,
            isPredicting: false,
            predictionStartedAt: null,
            predictionSweep: null,
            isSweeping: false,
            sweepError: "",
          })
        }
      },
    }),
    {
      name: "cleer-property-workbench-real-v2",
      partialize: (state) => ({
        messages: state.messages,
        latestAnalysis: state.latestAnalysis,
        lastPrediction: state.lastPrediction,
        predictionSweep: state.predictionSweep,
      }),
    },
  ),
)
