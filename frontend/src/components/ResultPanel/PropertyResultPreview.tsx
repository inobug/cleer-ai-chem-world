import { Activity, BarChart3, Beaker, Layers3 } from "lucide-react"

import type { PropertyCategory, TaskDefinition } from "@/types/task"

interface PropertyResultPreviewProps {
  task: TaskDefinition
  previousTaskLabel?: string
}

const previewProfiles: Record<PropertyCategory, { title: string; points: string[] }> = {
  density: {
    title: "密度专属结果",
    points: ["密度值与数据集单位", "温度及组成条件", "体积与堆积机理解读"],
  },
  viscosity: {
    title: "黏度专属结果",
    points: ["线性或对数输出标识", "预测温度", "流动阻力机理解读"],
  },
  conductivity: {
    title: "电导率专属结果",
    points: ["电导率尺度与单位", "离子及中性组分角色", "离子传输机理解读"],
  },
  solubility: {
    title: "溶解度专属结果",
    points: ["线性或对数输出标识", "溶剂与溶质分组", "溶剂化机理解读"],
  },
  melting: {
    title: "熔点专属结果",
    points: ["相变温度与单位", "混合组成", "晶格与共熔机理解读"],
  },
  enthalpy: {
    title: "混合焓专属结果",
    points: ["混合焓值与单位", "吸热或放热方向", "组分相互作用解读"],
  },
}

export function PropertyResultPreview({ task, previousTaskLabel }: PropertyResultPreviewProps) {
  const profile = previewProfiles[task.category]

  return (
    <div className="property-preview" data-category={task.category}>
      <div className="property-preview__icon"><Layers3 size={25} /></div>
      <span className="property-preview__eyebrow">结果模板已联动</span>
      <h3>{profile.title}</h3>
      <p>当前任务：<strong>{task.label}</strong></p>
      <div className="property-preview__points">
        <div><Activity size={14} /><span>{profile.points[0]}</span></div>
        <div><Beaker size={14} /><span>{profile.points[1]}</span></div>
        <div><BarChart3 size={14} /><span>{profile.points[2]}</span></div>
      </div>
      <div className="property-preview__notice">
        {previousTaskLabel
          ? `已从“${previousTaskLabel}”切换到当前任务，旧结果不会作为当前结果展示。`
          : "启动预测后，这里将使用真实模型响应填充专属结果。"}
      </div>
    </div>
  )
}
