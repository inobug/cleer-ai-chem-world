export type PropertyCategory =
  | "density"
  | "viscosity"
  | "conductivity"
  | "solubility"
  | "melting"
  | "enthalpy"

export interface ComponentGroupSchema {
  key: string
  label: string
  fractionRequired: boolean
  minComponents: number
  maxComponents: number
  fixedSize?: boolean
}

export interface ContextFieldSchema {
  key: string
  label: string
  unit: string
  min?: number
  max?: number
  defaultValue: number
}

export interface ExampleComponent {
  name: string
  english: string
  formula: string
  fraction?: number
}

export interface TaskExample {
  componentGroups: ExampleComponent[][]
  contextValues: Record<string, number>
  analysisGoal: string
}

export interface TaskDefinition {
  key: string
  category: PropertyCategory
  label: string
  dataset: string
  property: string
  unit: string | null
  description: string
  featurization: string
  configPath: string
  checkpointPath: string
  metrics?: {
    r2?: number
    mae?: number
    mse?: number
    pearson?: number
    kendall?: number
  }
  componentGroups: ComponentGroupSchema[]
  contexts: ContextFieldSchema[]
  example: TaskExample
}

export interface PredictionComponent {
  name: string
  fraction?: number
}

export interface PredictionRequest {
  task: TaskDefinition
  componentGroups: Array<{
    key: string
    components: PredictionComponent[]
  }>
  contextValues: Record<string, number>
  analysisGoals: string[]
  analysisText: string
}
