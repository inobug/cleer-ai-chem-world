import { Atom, Bolt } from "lucide-react"

import type { PropertyRendererProps } from "./types"
import { allComponents, findTemperature } from "./types"

function isIonicSmiles(smiles: string) {
  return /\[[^\]]*[+-][^\]]*\]/.test(smiles)
}

export function ConductivityResult({ result }: PropertyRendererProps) {
  const components = allComponents(result)
  const ionicComponents = components.filter((component) => isIonicSmiles(component.smiles))
  const molecularComponents = components.filter((component) => !isIonicSmiles(component.smiles))
  const isLog = result.value_scale === "log" || result.property.toLowerCase().includes("log")

  return (
    <section className="property-result-card" data-category="conductivity">
      <header><div><Bolt size={16} /><span>电导率结果解读</span></div><small>{isLog ? "对数电导率" : "电导率"}</small></header>
      <div className="conductivity-role-list">
        <div><Atom size={13} /><span>含电荷结构</span><strong>{ionicComponents.length}</strong><small>{ionicComponents.map((item) => item.input).join("、") || "未识别"}</small></div>
        <div><span className="molecule-dot" /><span>中性分子</span><strong>{molecularComponents.length}</strong><small>{molecularComponents.map((item) => item.input).join("、") || "未识别"}</small></div>
      </div>
      <p>结构角色依据解析后 SMILES 的显式电荷识别；预测条件为 {findTemperature(result) || "当前输入条件"}。</p>
    </section>
  )
}
