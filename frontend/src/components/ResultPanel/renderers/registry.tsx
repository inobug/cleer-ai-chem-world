import type { ComponentType } from "react"

import type { PredictionResponse } from "@/services/api"
import type { PropertyCategory } from "@/types/task"

import { ConductivityResult } from "./ConductivityResult"
import { DensityResult } from "./DensityResult"
import { EnthalpyResult } from "./EnthalpyResult"
import { MeltingResult } from "./MeltingResult"
import { SolubilityResult } from "./SolubilityResult"
import type { PropertyRendererProps } from "./types"
import { ViscosityResult } from "./ViscosityResult"

const resultRenderers: Record<PropertyCategory, ComponentType<PropertyRendererProps>> = {
  density: DensityResult,
  viscosity: ViscosityResult,
  conductivity: ConductivityResult,
  solubility: SolubilityResult,
  melting: MeltingResult,
  enthalpy: EnthalpyResult,
}

function inferCategory(result: PredictionResponse): PropertyCategory {
  if (result.category && resultRenderers[result.category]) return result.category
  const property = `${result.property} ${result.label}`.toLowerCase()
  if (property.includes("viscos")) return "viscosity"
  if (property.includes("conduct")) return "conductivity"
  if (property.includes("solub")) return "solubility"
  if (property.includes("melt")) return "melting"
  if (property.includes("enthalpy")) return "enthalpy"
  return "density"
}

export function PropertyResultRenderer({ result }: PropertyRendererProps) {
  const Renderer = resultRenderers[inferCategory(result)]
  return <Renderer result={result} />
}
