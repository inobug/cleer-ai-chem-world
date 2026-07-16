import type { PredictionResponse } from "@/services/api"

export interface PropertyRendererProps {
  result: PredictionResponse
}

export function findTemperature(result: PredictionResponse) {
  const contextColumns = result.context_columns || []
  const contextSchema = result.context_schema || []
  const index = contextColumns.findIndex((column) => {
    const normalized = column.toLowerCase()
    return normalized === "t" || normalized.includes("temp") || normalized.includes("温度")
  })
  if (index < 0 || result.context_values?.[index] === undefined) return null
  const schema = contextSchema.find((field) => field.key === contextColumns[index])
  return `${result.context_values[index]}${schema?.unit ? ` ${schema.unit}` : ""}`
}

export function allComponents(result: PredictionResponse) {
  return result.resolved_groups?.flatMap((group) => group.components) || result.resolved || []
}

export function formatFraction(fraction: number | null | undefined) {
  if (typeof fraction !== "number" || !Number.isFinite(fraction)) return null
  const percentage = fraction * 100
  return `${percentage.toFixed(Number.isInteger(percentage) ? 0 : 1)}%`
}
