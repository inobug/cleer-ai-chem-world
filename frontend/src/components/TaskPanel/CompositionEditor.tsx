import { GripVertical, Plus, Trash2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import type { ComponentGroupSchema } from "@/types/task"

export interface MixtureComponent {
  id: number
  name: string
  english: string
  formula: string
  fraction?: number
}

export interface ComponentGroupValue {
  key: string
  components: MixtureComponent[]
}

interface CompositionEditorProps {
  schemas: ComponentGroupSchema[]
  groups: ComponentGroupValue[]
  onChange: (groups: ComponentGroupValue[]) => void
}

export function CompositionEditor({ schemas, groups, onChange }: CompositionEditorProps) {
  function updateGroup(groupKey: string, components: MixtureComponent[]) {
    onChange(groups.map((group) => group.key === groupKey ? { ...group, components } : group))
  }

  return (
    <div className="composition-groups">
      {schemas.map((schema) => {
        const group = groups.find((item) => item.key === schema.key) ?? { key: schema.key, components: [] }
        return (
          <ComponentGroupEditor
            key={schema.key}
            schema={schema}
            components={group.components}
            showLabel={schemas.length > 1}
            onChange={(components) => updateGroup(schema.key, components)}
          />
        )
      })}
    </div>
  )
}

interface ComponentGroupEditorProps {
  schema: ComponentGroupSchema
  components: MixtureComponent[]
  showLabel: boolean
  onChange: (components: MixtureComponent[]) => void
}

function ComponentGroupEditor({ schema, components, showLabel, onChange }: ComponentGroupEditorProps) {
  const total = components.reduce((sum, component) => sum + (component.fraction ?? 0), 0)
  const fixedSingleComponent = schema.fractionRequired && schema.fixedSize && schema.maxComponents === 1
  const outsideRecommendedRange = components.length < schema.minComponents
    || components.length > schema.maxComponents
  const canAdd = !schema.fixedSize && components.length < 12
  const canRemove = !schema.fixedSize && components.length > 1

  function updateComponent(id: number, update: Partial<MixtureComponent>) {
    onChange(components.map((component) => component.id === id ? { ...component, ...update } : component))
  }

  function removeComponent(id: number) {
    if (!canRemove) return
    onChange(components.filter((component) => component.id !== id))
  }

  function addComponent() {
    if (!canAdd) return
    onChange([
      ...components,
      {
        id: Date.now() + components.length,
        name: "",
        english: "名称 / 分子式 / SMILES",
        formula: "",
        fraction: schema.fractionRequired ? 0 : undefined,
      },
    ])
  }

  function normalizeFractions() {
    if (total <= 0) return
    let assigned = 0
    onChange(components.map((component, index) => {
      const fraction = index === components.length - 1
        ? 100 - assigned
        : Math.round(((component.fraction ?? 0) / total) * 100)
      assigned += fraction
      return { ...component, fraction }
    }))
  }

  return (
    <div className="composition-editor">
      {showLabel && (
        <div className="component-group-label">
          <strong>{schema.label}</strong>
          <span>{schema.fixedSize ? `固定 ${schema.maxComponents} 个组分` : `训练数据常见 ${schema.minComponents}–${schema.maxComponents} 个`}</span>
        </div>
      )}
      <div className="component-list">
        {components.map((component) => (
          <article className="component-row" data-has-fraction={schema.fractionRequired} key={component.id}>
            <GripVertical className="component-row__grip" size={15} />
            <div className="component-row__meta">
              <input
                value={component.name}
                aria-label="组分名称、分子式或 SMILES"
                placeholder={component.english || "名称 / 分子式 / SMILES"}
                onChange={(event) => updateComponent(component.id, { name: event.target.value })}
              />
              {(component.formula || component.english) && (
                <small>{component.formula || component.english}</small>
              )}
            </div>
            {schema.fractionRequired && (
              <label className="component-row__fraction">
                <span>摩尔分数</span>
                <div>
                  <input
                    className="fraction-number"
                    type="number"
                    min="0"
                    max="100"
                    step="1"
                    value={component.fraction ?? 0}
                    disabled={fixedSingleComponent}
                    aria-label={`${component.name || "组分"}摩尔分数百分比`}
                    onChange={(event) => updateComponent(component.id, { fraction: Number(event.target.value) })}
                  />
                  <b>%</b>
                </div>
              </label>
            )}
            <button
              className="component-row__remove"
              type="button"
              aria-label={`删除${component.name || "组分"}`}
              disabled={!canRemove}
              onClick={() => removeComponent(component.id)}
            >
              <Trash2 size={14} />
            </button>
          </article>
        ))}
      </div>

      <div className="composition-footer">
        <div>
          <Button
            variant="ghost"
            size="sm"
          disabled={!canAdd}
            onClick={addComponent}
          >
            <Plus size={14} />添加组分
          </Button>
          {schema.fractionRequired && total > 0 && total !== 100 && (
            <Button variant="ghost" size="sm" onClick={normalizeFractions}>归一化</Button>
          )}
        </div>
        {schema.fractionRequired ? (
          <span className={total === 100 ? (outsideRecommendedRange ? "is-warning" : "is-valid") : "is-invalid"}>
            {outsideRecommendedRange && total === 100 ? "超出常见组分数 · " : ""}合计 {total}%
          </span>
        ) : (
          <span className="is-neutral">无需比例</span>
        )}
      </div>
    </div>
  )
}
