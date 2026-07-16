interface SectionHeadingProps {
  index: number
  title: string
  optional?: boolean
}

export function SectionHeading({ index, title, optional }: SectionHeadingProps) {
  return (
    <div className="task-section-heading">
      <span>{index}</span>
      <strong>{title}</strong>
      {optional && <small>可选</small>}
    </div>
  )
}
