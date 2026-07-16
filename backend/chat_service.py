from __future__ import annotations

from typing import Any

import core
import db


def normalize_scope(value: Any) -> str:
    scope = str(value or "global").strip()
    return scope[:180] or "global"


def load_scope(session_id: str, scope: str, context: str = "") -> list[dict[str, Any]]:
    messages = db.load_chat_messages(session_id, scope)
    if messages:
        return messages
    messages = core.create_initial_messages()
    context = context.strip()
    if context:
        messages.append(
            {
                "role": "system",
                "content": (
                    f"当前对话上下文：{context}。只基于该上下文回答用户问题；"
                    "如果上下文没有提供足够信息，请明确说明，不要引用其他任务或会话。"
                ),
            }
        )
    db.append_chat_messages(session_id, scope, messages)
    return messages


def append_prediction(
    session_id: str,
    scope: str,
    result: dict[str, Any],
    analysis_goal: str,
) -> None:
    load_scope(session_id, scope)
    db.append_chat_messages(
        session_id,
        scope,
        [
            {
                "role": "user",
                "content": (
                    f"已完成预测任务：{result['label']}。\n"
                    f"数据集：{result['dataset']}，性质：{result['property']}。\n"
                    f"组分与输入解析：{result['resolved']}。\n"
                    f"预测结果：{result['prediction']} {result.get('unit_hint', '')}。\n"
                    f"用户分析目标：{analysis_goal}"
                ),
            },
            {"role": "assistant", "content": result["analysis"]},
        ],
    )


def run_turn(session_id: str, scope: str, message: str, context: str = "") -> dict[str, Any]:
    state = load_scope(session_id, scope, context)
    previous_length = len(state)
    output = core.run_chat(message, state)
    new_messages = output["messages"][previous_length:]
    db.append_chat_messages(session_id, scope, new_messages)
    return output


def reset_scope(session_id: str, scope: str) -> None:
    db.reset_chat_messages(session_id, scope)
