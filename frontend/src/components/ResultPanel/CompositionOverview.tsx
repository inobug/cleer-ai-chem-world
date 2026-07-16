import { AlertTriangle, Blend, Database, FlaskConical } from "lucide-react"

import type { PredictionResponse } from "@/services/api"

interface CompositionOverviewProps {
  result: PredictionResponse
}

function flatten<T>(groups: T[][]) {
  return groups.reduce<T[]>((items, group) => items.concat(group), [])
}

function formatFraction(value: number | undefined) {
  if (value === undefined || !Number.isFinite(value)) return null
  return `${(value * 100).toFixed(value * 100 % 1 === 0 ? 0 : 1)}%`
}

export function CompositionOverview({ result }: CompositionOverviewProps) {
  const fractions = flatten(result.fraction_groups || [])
  const resolvedComponents = result.resolved || []

  return (
    <section className="result-section composition-overview">
      <div className="result-section__heading">
        <div><Blend size={15} /><span>配方解析</span></div>
        <small>{resolvedComponents.length} 个组分</small>
      </div>

      {result.contains_out_of_dataset_molecules && (
        <div className="result-warning">
          <AlertTriangle size={14} />
          <span>包含数据集外分子，本次结果属于外推预测。</span>
        </div>
      )}

      <div className="composition-list">
        {resolvedComponents.map((component, index) => {
          const fraction = formatFraction(fractions[index])
          const inDataset = component.source === "dataset_name"
          return (
            <article className="composition-item" key={`${component.smiles}-${index}`}>
              <div className="composition-item__icon"><FlaskConical size={15} /></div>
              <div className="composition-item__copy">
                <div><strong>{component.input}</strong>{fraction && <span>{fraction}</span>}</div>
                <code title={component.smiles}>{component.smiles}</code>
              </div>
              <span className="source-badge" data-dataset={inDataset} title={component.source}>
                <Database size={11} />{inDataset ? "库内" : "外部"}
              </span>
            </article>
          )
        })}
      </div>
    </section>
  )
}
