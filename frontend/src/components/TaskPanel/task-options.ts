import type { LucideIcon } from "lucide-react"
import { Beaker, Droplets, Flame, Gauge, GitCompareArrows, Zap } from "lucide-react"

import type { PropertyCategory } from "@/types/task"

export interface PropertyOption {
  id: PropertyCategory
  label: string
  english: string
  icon: LucideIcon
}

export const propertyOptions: PropertyOption[] = [
  { id: "density", label: "密度", english: "Density", icon: Gauge },
  { id: "viscosity", label: "黏度", english: "Viscosity", icon: Droplets },
  { id: "conductivity", label: "电导率", english: "Conductivity", icon: Zap },
  { id: "solubility", label: "溶解度", english: "Solubility", icon: Beaker },
  { id: "melting", label: "熔点", english: "Melting point", icon: Flame },
  { id: "enthalpy", label: "混合焓", english: "Mixing enthalpy", icon: GitCompareArrows },
]

export const analysisGoals = ["预测性质", "配方优化", "敏感性分析", "工艺窗口"]
