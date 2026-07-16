import type { ContextFieldSchema, PredictionRequest, PropertyCategory, TaskDefinition } from "@/types/task"
import type { TaskRunDetail, TaskRunStats, TaskRunSummary } from "@/types/task-run"
import type { AnalysisProvider, DatasetAsset, ModelAsset } from "@/types/assets"

interface CatalogResponse {
  tasks: TaskDefinition[]
  default: string
}

export interface PredictionResponse {
  prediction: string
  prediction_raw: number | null
  task_key?: string
  category?: PropertyCategory
  value_scale?: "linear" | "log"
  property: string
  dataset: string
  label: string
  unit_hint: string
  unit?: string | null
  analysis: string
  status: string
  online: boolean
  compute_time: number
  total_time: number
  metrics: {
    r2?: number
    mae?: number
    mse?: number
    pearson?: number
    kendall?: number
  }
  featurization: string | null
  device: string | null
  fraction_groups: number[][]
  context_columns: string[]
  context_values: number[]
  component_sources: string[][]
  contains_out_of_dataset_molecules: boolean
  out_of_dataset_smiles: string[]
  resolved: Array<{
    input: string
    smiles: string
    source: string
  }>
  resolved_groups?: Array<{
    key: string
    label: string
    components: Array<{
      input: string
      smiles: string
      source: string
      fraction: number | null
    }>
  }>
  context_schema?: ContextFieldSchema[]
  task_run_id?: string | null
  assistant_scope?: string
}

export interface PredictionSweepResponse {
  available: boolean
  reason?: string
  axis?: {
    type: "context" | "composition"
    key: string
    label: string
    unit: string
    current_value: number
  }
  points: Array<{ x: number; y: number }>
  property?: string
  unit?: string | null
  value_scale?: "linear" | "log"
  compute_time?: number
  source?: "local_model_sweep"
}

interface ChatResponse {
  assistant: string
  online: boolean
}

export interface ChatHistoryResponse {
  scope: string
  messages: Array<{ role: "user" | "assistant"; content: string }>
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(data.error || `请求失败：${response.status}`)
  }
  return data as T
}

export async function getTaskCatalog(): Promise<CatalogResponse> {
  return request<CatalogResponse>("/api/catalog")
}

function serializePredictionRequest(requestData: PredictionRequest) {
  const components = requestData.componentGroups
    .map((group) => group.components.map((component) => component.name).join(" | "))
    .join("\n")
  const fractions = requestData.componentGroups
    .map((group) => group.components
      .map((component) => component.fraction)
      .filter((fraction) => fraction !== undefined)
      .join(" | "))
    .join("\n")
  const context = requestData.task.contexts
    .map((field) => requestData.contextValues[field.key] ?? field.defaultValue)
    .join(" | ")

  return {
    task_key: requestData.task.key,
    components,
    fractions,
    context,
    analysis_goal: requestData.analysisText,
  }
}

export async function runPrediction(requestData: PredictionRequest, assistantScope?: string): Promise<PredictionResponse> {
  return request<PredictionResponse>("/api/predict", {
    method: "POST",
    body: JSON.stringify({ ...serializePredictionRequest(requestData), assistant_scope: assistantScope }),
  })
}

export async function runPredictionSweep(requestData: PredictionRequest, taskRunId?: string | null): Promise<PredictionSweepResponse> {
  return request<PredictionSweepResponse>("/api/predict/sweep", {
    method: "POST",
    body: JSON.stringify({ ...serializePredictionRequest(requestData), task_run_id: taskRunId }),
  })
}

export async function getTaskRuns(filters: {
  status?: string
  category?: string
  search?: string
  archived?: boolean
} = {}): Promise<{ items: TaskRunSummary[]; stats: TaskRunStats }> {
  const query = new URLSearchParams()
  if (filters.status) query.set("status", filters.status)
  if (filters.category) query.set("category", filters.category)
  if (filters.search) query.set("search", filters.search)
  if (filters.archived) query.set("archived", "true")
  return request(`/api/task-runs${query.size ? `?${query}` : ""}`)
}

export async function getTaskRun(publicId: string): Promise<TaskRunDetail> {
  return request(`/api/task-runs/${publicId}`)
}

export async function archiveTaskRun(publicId: string, archived = true): Promise<void> {
  await request(`/api/task-runs/${publicId}/archive`, {
    method: "POST",
    body: JSON.stringify({ archived }),
  })
}

export async function getDatasetAssets(): Promise<DatasetAsset[]> {
  const response = await request<{ items: DatasetAsset[] }>("/api/assets/datasets")
  return response.items
}

export async function getModelAssets(): Promise<ModelAsset[]> {
  const response = await request<{ items: ModelAsset[] }>("/api/assets/models")
  return response.items
}

export async function getAnalysisProviders(): Promise<AnalysisProvider[]> {
  const response = await request<{ items: AnalysisProvider[] }>("/api/assets/providers")
  return response.items
}

export async function sendChat(message: string, scope = "global", context = ""): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message, scope, context }),
  })
}

export async function getChatHistory(scope = "global", context = ""): Promise<ChatHistoryResponse> {
  const query = new URLSearchParams({ scope })
  if (context) query.set("context", context)
  return request<ChatHistoryResponse>(`/api/chat/history?${query.toString()}`)
}

export async function resetChat(scope = "global"): Promise<void> {
  await request<{ ok: boolean }>("/api/chat/reset", {
    method: "POST",
    body: JSON.stringify({ scope }),
  })
}
