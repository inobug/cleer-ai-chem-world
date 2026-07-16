import { LoaderCircle, Play, RefreshCw, RotateCcw, Sparkles } from "lucide-react"
import { useCallback, useEffect, useMemo, useState } from "react"

import { AnalysisGoalSelector } from "@/components/TaskPanel/AnalysisGoalSelector"
import {
  CompositionEditor,
  type ComponentGroupValue,
} from "@/components/TaskPanel/CompositionEditor"
import { ProcessConditions } from "@/components/TaskPanel/ProcessConditions"
import { PropertySelector } from "@/components/TaskPanel/PropertySelector"
import { SectionHeading } from "@/components/TaskPanel/SectionHeading"
import { TaskTypeSelect } from "@/components/TaskPanel/TaskTypeSelect"
import { Button } from "@/components/ui/button"
import { getTaskCatalog } from "@/services/api"
import { useWorkbenchStore } from "@/store/workbenchStore"
import type { PredictionRequest, PropertyCategory, TaskDefinition } from "@/types/task"

function groupsFromExample(task: TaskDefinition): ComponentGroupValue[] {
  return task.componentGroups.map((schema, groupIndex) => ({
    key: schema.key,
    components: (task.example.componentGroups[groupIndex] ?? []).map((component, componentIndex) => ({
      ...component,
      id: Date.now() + groupIndex * 100 + componentIndex,
    })),
  }))
}

interface TaskPanelProps {
  onPredict: (request: PredictionRequest) => void
}

export function TaskPanel({ onPredict }: TaskPanelProps) {
  const isResponding = useWorkbenchStore((state) => state.isResponding)
  const isPredicting = useWorkbenchStore((state) => state.isPredicting)
  const isSweeping = useWorkbenchStore((state) => state.isSweeping)
  const setActiveTask = useWorkbenchStore((state) => state.setActiveTask)
  const setAssistantContext = useWorkbenchStore((state) => state.setAssistantContext)
  const draftTaskRun = useWorkbenchStore((state) => state.draftTaskRun)
  const clearTaskRunDraft = useWorkbenchStore((state) => state.clearTaskRunDraft)
  const [catalog, setCatalog] = useState<TaskDefinition[]>([])
  const [catalogError, setCatalogError] = useState("")
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [category, setCategory] = useState<PropertyCategory>("density")
  const [taskKey, setTaskKey] = useState("")
  const [groups, setGroups] = useState<ComponentGroupValue[]>([])
  const [contextValues, setContextValues] = useState<Record<string, number>>({})
  const [goals, setGoals] = useState(["预测性质", "工艺窗口"])
  const [analysisText, setAnalysisText] = useState("")

  const availableTasks = useMemo(
    () => catalog.filter((task) => task.category === category),
    [catalog, category],
  )
  const selectedTask = availableTasks.find((task) => task.key === taskKey) ?? availableTasks[0]

  useEffect(() => {
    if (selectedTask) setActiveTask(selectedTask)
  }, [selectedTask, setActiveTask])

  useEffect(() => {
    if (!draftTaskRun || catalog.length === 0) return
    const task = catalog.find((item) => item.key === draftTaskRun.task_key)
    if (!task) return
    const componentLines = (draftTaskRun.request.components || "").split(/\r?\n/)
    const fractionLines = (draftTaskRun.request.fractions || "").split(/\r?\n/)
    const resolvedGroups = draftTaskRun.result?.resolved_groups || []
    const nextGroups = task.componentGroups.map((schema, groupIndex) => {
      const names = (componentLines[groupIndex] || "").split("|").map((value) => value.trim()).filter(Boolean)
      const fractions = (fractionLines[groupIndex] || "").split("|").map((value) => Number(value.trim()))
      return {
        key: schema.key,
        components: names.map((name, componentIndex) => ({
          id: Date.now() + groupIndex * 100 + componentIndex,
          name,
          english: name,
          formula: resolvedGroups[groupIndex]?.components[componentIndex]?.smiles || "",
          fraction: Number.isFinite(fractions[componentIndex]) ? fractions[componentIndex] * 100 : undefined,
        })),
      }
    })
    const contextNumbers = (draftTaskRun.request.context || "")
      .split("|")
      .map((value) => Number(value.trim()))
    const nextContexts = Object.fromEntries(
      task.contexts.map((field, index) => [field.key, Number.isFinite(contextNumbers[index]) ? contextNumbers[index] : field.defaultValue]),
    )
    setCategory(task.category)
    setTaskKey(task.key)
    setGroups(nextGroups)
    setContextValues(nextContexts)
    setAnalysisText(draftTaskRun.request.analysis_goal || task.example.analysisGoal)
    setAssistantContext(`task:${draftTaskRun.public_id}`, `历史任务 · ${draftTaskRun.task_label}`)
    clearTaskRunDraft()
  }, [catalog, clearTaskRunDraft, draftTaskRun, setAssistantContext])

  const applyExample = useCallback((task: TaskDefinition) => {
    setGroups(groupsFromExample(task))
    setContextValues(task.example.contextValues)
    setAnalysisText(task.example.analysisGoal)
  }, [])

  const loadCatalog = useCallback(async () => {
    setCatalogLoading(true)
    setCatalogError("")
    try {
      const response = await getTaskCatalog()
      setCatalog(response.tasks)
      const persistedTaskKey = useWorkbenchStore.getState().activeTask?.key
      const initialTask = response.tasks.find((task) => task.key === persistedTaskKey)
        ?? response.tasks.find((task) => task.key === "designsolvents_density__density")
        ?? response.tasks[0]
      if (initialTask) {
        setCategory(initialTask.category)
        setTaskKey(initialTask.key)
        applyExample(initialTask)
      }
    } catch (error) {
      setCatalogError(error instanceof Error ? error.message : "任务目录加载失败")
    } finally {
      setCatalogLoading(false)
    }
  }, [applyExample])

  useEffect(() => {
    void loadCatalog()
  }, [loadCatalog])

  const isValid = useMemo(() => Boolean(selectedTask) && selectedTask.componentGroups.every((schema) => {
    const components = groups.find((group) => group.key === schema.key)?.components ?? []
    const countValid = components.length > 0 && (!schema.fixedSize || components.length === schema.maxComponents)
    const namesValid = components.every((component) => component.name.trim())
    const fractionsValid = !schema.fractionRequired || (
      components.every((component) => (component.fraction ?? -1) >= 0 && (component.fraction ?? 101) <= 100)
      && components.reduce((sum, component) => sum + (component.fraction ?? 0), 0) === 100
    )
    return countValid && namesValid && fractionsValid
  }), [groups, selectedTask])

  function selectCategory(nextCategory: PropertyCategory) {
    const nextTask = catalog.find((task) => task.category === nextCategory)
    setCategory(nextCategory)
    if (nextTask) {
      setTaskKey(nextTask.key)
      applyExample(nextTask)
      setAssistantContext(`workbench:${nextTask.key}:draft`, `工作台 · ${nextTask.label}`)
    }
  }

  function selectTask(nextTaskKey: string) {
    const nextTask = catalog.find((task) => task.key === nextTaskKey)
    if (!nextTask) return
    setTaskKey(nextTaskKey)
    applyExample(nextTask)
    setAssistantContext(`workbench:${nextTask.key}:draft`, `工作台 · ${nextTask.label}`)
  }

  function reset() {
    const defaultTask = catalog.find((task) => task.key === "designsolvents_density__density") ?? catalog[0]
    if (!defaultTask) return
    setCategory(defaultTask.category)
    setTaskKey(defaultTask.key)
    setGoals(["预测性质", "工艺窗口"])
    applyExample(defaultTask)
    setAssistantContext(`workbench:${defaultTask.key}:draft`, `工作台 · ${defaultTask.label}`)
  }

  function runPrediction() {
    if (!selectedTask) return
    onPredict({
      task: selectedTask,
      componentGroups: groups.map((group) => ({
        key: group.key,
        components: group.components.map((component) => ({
          name: component.name,
          fraction: component.fraction === undefined ? undefined : component.fraction / 100,
        })),
      })),
      contextValues,
      analysisGoals: goals,
      analysisText,
    })
  }

  if (catalogLoading) {
    return <div className="task-panel-state"><LoaderCircle className="is-spinning" /><span>正在读取真实任务目录…</span></div>
  }

  if (catalogError || !selectedTask) {
    return (
      <div className="task-panel-state is-error">
        <strong>无法加载任务目录</strong>
        <span>{catalogError || "后端没有可用任务"}</span>
        <Button variant="secondary" size="sm" onClick={() => void loadCatalog()}><RefreshCw size={14} />重试</Button>
      </div>
    )
  }

  return (
    <div className="task-panel">
      <div className="task-panel__topline">
        <span>数据来自 CheMixHub 任务配置与数据集</span>
        <Button variant="ghost" size="sm" onClick={reset}><RotateCcw size={13} />重置</Button>
      </div>

      <div className="task-section">
        <SectionHeading index={1} title="选择预测目标" />
        <PropertySelector value={category} onChange={selectCategory} />
        <TaskTypeSelect tasks={availableTasks} value={selectedTask.key} onChange={selectTask} />
      </div>

      <div className="task-section">
        <SectionHeading index={2} title="输入组分与配比" />
        <CompositionEditor schemas={selectedTask.componentGroups} groups={groups} onChange={setGroups} />
      </div>

      <div className="task-section">
        <SectionHeading index={3} title="上下文条件" />
        <ProcessConditions fields={selectedTask.contexts} value={contextValues} onChange={setContextValues} />
      </div>

      <div className="task-section">
        <SectionHeading index={4} title="分析目标" optional />
        <AnalysisGoalSelector
          value={goals}
          text={analysisText}
          onChange={setGoals}
          onTextChange={setAnalysisText}
        />
      </div>

      <div className="task-readiness" data-valid={isValid}>
        <i />
        <span>{isValid ? `参数已校验 · 将运行 ${selectedTask.label}` : "请补全组分并确保每组比例合计为 100%"}</span>
        <small>{selectedTask.unit || "数据集未提供单位"}</small>
      </div>

      <div className="task-panel__actions">
        <Button variant="secondary" onClick={() => applyExample(selectedTask)}><Sparkles size={15} />填入示例</Button>
        <Button className="prediction-button" variant="primary" disabled={!isValid || isResponding || isSweeping} onClick={runPrediction}>
          {isPredicting || isSweeping ? <LoaderCircle className="is-spinning" size={16} /> : <Play size={16} fill="currentColor" />}
          {isPredicting ? "预测运行中" : isSweeping ? "趋势计算中" : "启动预测"}
        </Button>
      </div>
    </div>
  )
}
