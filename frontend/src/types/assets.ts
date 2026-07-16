import type { ContextFieldSchema, PropertyCategory } from "@/types/task"

export interface DatasetAsset {
  key: string
  name: string
  row_count: number
  compound_count: number | null
  properties: string[]
  tasks: string[]
  id_columns: string[]
  fraction_columns: string[]
  context_columns: string[]
  context_schema: ContextFieldSchema[]
  featurizations: string[]
}

export interface ModelAsset {
  key: string
  name: string
  task_key: string | null
  category: PropertyCategory | "unknown"
  dataset: string | null
  property: string | null
  unit: string | null
  featurization: string | null
  metrics: { r2?: number; mae?: number; pearson?: number; kendall?: number }
  checkpoint: string
  size_bytes: number
  modified_at: string
  device: string
  status: string
}

export interface AnalysisProvider {
  key: string
  provider: string
  model: string
  base_url: string
  role: string
  configured: boolean
  status: string
  online: boolean
}
