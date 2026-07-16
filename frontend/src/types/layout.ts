export type WorkbenchPanel = "task" | "workspace" | "result"
export type AppView = "workbench" | "tasks" | "datasets" | "models" | "analysis-tools" | "recipes" | "knowledge" | "settings"

export interface PanelDescriptor {
  id: WorkbenchPanel
  label: string
}
