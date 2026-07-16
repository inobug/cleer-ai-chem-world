from __future__ import annotations

import os
from typing import Any

from .runtime import DEFAULT_MODEL, SYSTEM_PROMPT, load_agent


def build_theory_prompt(task_key: str, analysis_goal: str, task_catalog: dict[str, dict[str, Any]]) -> str:
    task = task_catalog[task_key]
    return (
        f"当前任务是 {task['label']}，数据集为 {task['dataset']}，预测性质为 {task['property']}。"
        f"分析重点：{task['analysis_focus']}"
        f"用户目标：{analysis_goal or '请预测该混合物性质，并给出结构-性质机理分析。'}"
    )


def build_local_theory_analysis(
    task: dict[str, Any],
    prediction_result: dict[str, Any],
    resolved_meta: list[list[dict[str, Any]]],
) -> str:
    prediction = prediction_result.get("prediction")
    external_count = sum(1 for group in resolved_meta for item in group if item.get("source") != "dataset_name")
    external_note = ""
    if external_count:
        external_note = (
            f"\n\n注意：本次输入中有 {external_count} 个组分来自数据集名称表之外，"
            "因此更适合把结果理解为外推趋势参考，最好结合实验或更接近目标体系的数据再做判断。"
        )
    return (
        f"预测结果：{prediction:.6g}。\n\n"
        f"任务：{task['dataset']} / {task['property']}。{task['unit_hint']}\n\n"
        f"机理解释：{task['analysis_focus']} "
        "从结构-性质关系看，混合物性质通常不是各纯组分的线性平均，而是由局部溶剂化、"
        "分子间作用力、空间堆积和温度激活过程共同决定。若体系中存在更强的氢键或离子缔合，"
        "可能提高局部有序度或迁移阻力；若组分极性和尺寸互补，则可能带来更稳定的混合环境。"
        f"{external_note}"
    )


def build_local_chat_response(message: str, error: str | None = None) -> str:
    lowered = message.casefold()
    if any(token in lowered for token in ["预测", "密度", "黏度", "溶解", "电导", "熔点", "property"]):
        return (
            "我可以把你的混合物输入转成 Chem World 的预测任务，并从结构-性质关系解释结果。"
            "你可以在左侧选择目标性质，然后输入组分、摩尔分数和温度等上下文。"
        )
    suffix = f"\n\n当前在线模型连接失败：{error}" if error else ""
    return (
        "可以，我们先从化学直觉出发：混合物性质通常由组分结构、比例、分子间作用力和环境条件共同塑造。"
        "如果你给出具体组分和目标性质，我可以进一步转成预测任务并做机理分析。"
        f"{suffix}"
    )


def run_chat(message: str, message_state: list[dict[str, Any]] | None) -> dict[str, Any]:
    message_state = list(message_state or [{"role": "system", "content": SYSTEM_PROMPT}])
    text = (message or "").strip()
    if not text:
        return {"assistant": "", "messages": message_state, "online": False, "skipped": True}
    message_state.append({"role": "user", "content": text})
    online = False
    try:
        agent = load_agent()
        result = agent["run_agent_conversation"](
            client=agent["create_client"](), model=os.environ.get("CHEMIXHUB_CHAT_MODEL", DEFAULT_MODEL), messages=message_state
        )
        assistant_text = result["assistant_text"]
        online = True
    except Exception as exc:
        assistant_text = build_local_chat_response(text, str(exc))
        message_state.append({"role": "assistant", "content": assistant_text})
    return {"assistant": assistant_text, "messages": message_state, "online": online}
