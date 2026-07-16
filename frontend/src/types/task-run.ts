import type { PredictionResponse, PredictionSweepResponse } from "@/services/api"
import type { PropertyCategory } from "@/types/task"

export type TaskRunStatus = "running" | "completed" | "failed"

export interface TaskRunRequestSnapshot {
  task_key: string
  components: string
  fractions: string
  context: string
  analysis_goal?: string
}

export interface TaskRunSummary {
  public_id: string
  name: string
  task_key: string
  category: PropertyCategory
  task_label: string
  dataset_name: string
  property_name: string
  status: TaskRunStatus
  prediction_value: number | null
  prediction_text: string | null
  unit_text: string | null
  model_online: boolean | null
  error_message: string | null
  is_archived: boolean
  started_at: string | null
  completed_at: string | null
  created_at: string
  updated_at: string
}

export interface TaskRunDetail extends TaskRunSummary {
  request: TaskRunRequestSnapshot
  result: PredictionResponse | null
  sweep: PredictionSweepResponse | null
}

export interface TaskRunStats {
  total: number
  completed: number
  running: number
  failed: number
  today: number
}
