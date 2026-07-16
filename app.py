from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import gradio as gr
from omegaconf import OmegaConf

from agents.chemical_resolver import (
    build_dataset_alias_map,
    resolve_component_groups,
    split_component_groups,
    split_context_values,
    split_numeric_groups,
)
from agents.qwen_chemixhub_agent import (
    create_client,
    create_initial_messages,
    predict_custom_mixture,
    run_agent_conversation,
)


ROOT_DIR = Path(__file__).resolve().parent
CONFIG_DIR = ROOT_DIR / "config"
OUTPUTS_DIR = ROOT_DIR / "outputs"
DEFAULT_MODEL = os.environ.get("CHEMIXHUB_CHAT_MODEL", "qwen-plus")

SYSTEM_PROMPT = (
    "你是 Chem World 的化学混合物性质预测与机理分析助手。"
    "用户可以自由提问，也可以要求预测密度、黏度、溶解度、电导率、熔点等混合物性质。"
    "当需要模型预测时，应使用本地 CheMixHub 工具结果。"
    "分析时优先从分子结构、极性、氢键、离子缔合、分子尺寸、链长或支化、"
    "堆积效率、温度效应和溶剂化机制解释。"
    "回答使用中文，重点讲清楚结构与性质之间的关系。"
)

PROPERTY_PROFILES = {
    "density": {
        "match": ["density"],
        "label": "密度",
        "summary": "关注分子体积、极性匹配、氢键网络和混合致密化。",
        "focus": "请重点解释分子体积、极性、氢键、形状互补性和堆积效率如何影响密度。",
        "unit_hint": "单位与数据集标签保持一致。",
        "examples": {"components": "乙醇 | 水", "fractions": "0.35 | 0.65", "context": "298.15"},
    },
    "viscosity": {
        "match": ["viscosity", "log_viscosity"],
        "label": "黏度",
        "summary": "关注链长、构象摩擦、氢键或缔合网络和温度激活流动。",
        "focus": "请重点解释分子尺寸、链长、支化、氢键网络和温度如何改变流动阻力。",
        "unit_hint": "可能为原始黏度或对数黏度，取决于所选任务。",
        "examples": {"components": "乙醇 | 水", "fractions": "0.5 | 0.5", "context": "298.15"},
    },
    "conductivity": {
        "match": ["conductivity"],
        "label": "电导率",
        "summary": "关注载流子浓度、离子缔合、溶剂化、介电环境和黏度耦合。",
        "focus": "请重点解释离子解离、溶剂化壳层、黏度、温度和迁移阻力如何影响电导率。",
        "unit_hint": "可能为电导率或对数电导率，取决于所选任务。",
        "examples": {"components": "CCOC(=O)OC | COC(=O)OC", "fractions": "0.4 | 0.6", "context": "298.15"},
    },
    "solubility": {
        "match": ["solubility"],
        "label": "溶解度",
        "summary": "关注溶剂化补偿、极性匹配、氢键供受体和疏水或亲水平衡。",
        "focus": "请重点解释溶剂化、极性匹配、氢键供受体、疏水效应和温度如何影响溶解度。",
        "unit_hint": "可能为溶解度或对数溶解度，取决于所选任务。",
        "examples": {
            "components": "水 | 乙醇\nCC(=O)Nc1ccc(O)cc1",
            "fractions": "0.7 | 0.3\n1.0",
            "context": "298.15",
        },
    },
    "melting": {
        "match": ["melting"],
        "label": "熔点",
        "summary": "关注晶格稳定性、共熔效应、氢键网络和组分相互作用。",
        "focus": "请重点解释晶格破坏、氢键竞争、分子形状和共熔相互作用如何影响熔点。",
        "unit_hint": "通常为温度，单位随数据集标注。",
        "examples": {"components": "CCO | O", "fractions": "0.5 | 0.5", "context": ""},
    },
}


def humanize_stem(stem: str) -> str:
    return stem.replace("best_model_dict_", "").replace("_", " ").replace("-", " ").strip().title()


def discover_checkpoint_options() -> list[dict[str, str]]:
    options = []
    for path in sorted(OUTPUTS_DIR.glob("best_model_dict_*.pt")):
        options.append(
            {
                "key": path.stem.replace("best_model_dict_", ""),
                "label": humanize_stem(path.stem),
                "path": str(path.relative_to(ROOT_DIR)).replace("\\", "/"),
                "filename": path.name,
            }
        )
    return options


def choose_checkpoint_for_config(config_stem: str, checkpoint_options: list[dict[str, str]]) -> str:
    normalized = config_stem.casefold()
    for checkpoint in checkpoint_options:
        if checkpoint["key"].casefold() == normalized:
            return checkpoint["path"]
    for checkpoint in checkpoint_options:
        key = checkpoint["key"].casefold()
        if normalized in key or key in normalized:
            return checkpoint["path"]
    return checkpoint_options[0]["path"] if checkpoint_options else ""


def profile_for_task(task_key: str, dataset_name: str, property_name: str) -> dict[str, Any]:
    haystack = f"{task_key} {dataset_name} {property_name}".casefold()
    for profile in PROPERTY_PROFILES.values():
        if any(token in haystack for token in profile["match"]):
            return profile
    return {
        "label": property_name,
        "summary": "围绕结构、组成、相互作用和上下文条件理解该混合物性质。",
        "focus": f"请从分子结构、极性、氢键、构象和分子间作用力解释 {property_name}。",
        "unit_hint": "单位与数据集标签保持一致。",
        "examples": {"components": "乙醇 | 水", "fractions": "0.5 | 0.5", "context": ""},
    }


def build_task_catalog() -> dict[str, dict[str, Any]]:
    checkpoint_options = discover_checkpoint_options()
    catalog: dict[str, dict[str, Any]] = {}
    for config_path in sorted(CONFIG_DIR.glob("*.yaml")):
        if config_path.name in {"config_template.yaml", "example.yaml"}:
            continue
        try:
            config = OmegaConf.load(config_path)
        except Exception:
            continue
        dataset_name = OmegaConf.select(config, "dataset.name")
        property_name = OmegaConf.select(config, "dataset.property")
        featurization = OmegaConf.select(config, "dataset.featurization")
        if not dataset_name or not property_name:
            continue
        profile = profile_for_task(config_path.stem, str(dataset_name), str(property_name))
        checkpoint_path = choose_checkpoint_for_config(config_path.stem, checkpoint_options)
        catalog[config_path.stem] = {
            "key": config_path.stem,
            "label": f"{profile['label']} · {dataset_name}",
            "dataset": str(dataset_name),
            "property": str(property_name),
            "summary": profile["summary"],
            "analysis_focus": profile["focus"],
            "unit_hint": profile["unit_hint"],
            "examples": profile["examples"],
            "config_path": str(config_path.relative_to(ROOT_DIR)).replace("\\", "/"),
            "checkpoint_path": checkpoint_path,
            "featurization": str(featurization) if featurization else "",
        }
    return catalog


TASK_CATALOG = build_task_catalog()
DEFAULT_TASK_KEY = next(iter(TASK_CATALOG), "")


def load_dataset_for_config(config_path: str):
    config = OmegaConf.load(ROOT_DIR / config_path)
    import sys

    src_path = str(ROOT_DIR / "src")
    if src_path not in sys.path:
        sys.path.insert(0, src_path)
    from mixhub.data.data import DATA_CATALOG

    dataset = DATA_CATALOG[config.dataset.name]()
    return config, dataset


def build_theory_prompt(task_key: str, analysis_goal: str) -> str:
    task = TASK_CATALOG[task_key]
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


def task_dropdown_choices() -> list[tuple[str, str]]:
    return [(task["label"], key) for key, task in TASK_CATALOG.items()]


def summarize_task(task_key: str) -> tuple[str, str]:
    task = TASK_CATALOG[task_key]
    return (
        f"**任务说明**\n\n{task['summary']}",
        task["unit_hint"],
    )


def fill_demo_inputs(task_key: str) -> tuple[str, str, str, str]:
    task = TASK_CATALOG[task_key]
    examples = task.get("examples", {})
    return (
        examples.get("components", "乙醇 | 水"),
        examples.get("fractions", "0.5 | 0.5"),
        examples.get("context", ""),
        f"请预测 {task['property']}，并解释该体系的结构-性质关系。",
    )


def chat_once(
    message: str,
    chat_history: list[dict[str, str]] | None,
    message_state: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, str]], list[dict[str, Any]], str]:
    chat_history = list(chat_history or [])
    message_state = list(message_state or create_initial_messages(SYSTEM_PROMPT))
    text = (message or "").strip()
    if not text:
        return chat_history, message_state, ""

    message_state.append({"role": "user", "content": text})
    chat_history.append({"role": "user", "content": text})
    try:
        client = create_client()
        result = run_agent_conversation(
            client=client,
            model=DEFAULT_MODEL,
            messages=message_state,
        )
        assistant_text = result["assistant_text"]
    except Exception as exc:
        assistant_text = build_local_chat_response(text, str(exc))
        message_state.append({"role": "assistant", "content": assistant_text})

    chat_history.append({"role": "assistant", "content": assistant_text})
    return chat_history, message_state, ""


def predict_and_analyze(
    task_key: str,
    components_text: str,
    fractions_text: str,
    context_text: str,
    analysis_goal: str,
    chat_history: list[dict[str, str]] | None,
) -> tuple[str, str, str, list[dict[str, str]], str]:
    chat_history = list(chat_history or [])
    if task_key not in TASK_CATALOG:
        raise gr.Error("未知预测任务。")

    task = TASK_CATALOG[task_key]
    config_path = task["config_path"]
    checkpoint_path = task["checkpoint_path"]

    try:
        config, dataset = load_dataset_for_config(config_path)
        dataset_alias_map = build_dataset_alias_map(dataset)
    except Exception as exc:
        raise gr.Error(f"无法加载任务配置或数据集：{exc}") from exc

    try:
        component_groups = split_component_groups(components_text or "")
        fraction_groups = split_numeric_groups(fractions_text or "")
        context_values = split_context_values(context_text or "")
    except Exception as exc:
        raise gr.Error(f"输入解析失败：{exc}") from exc

    id_columns = dataset.metadata["columns"]["id_column"]
    fraction_columns = dataset.metadata["columns"]["fraction_column"]
    context_columns = dataset.metadata["columns"]["context_columns"]

    if len(component_groups) != len(id_columns):
        raise gr.Error(f"组分组数不匹配：期望 {len(id_columns)} 组，实际 {len(component_groups)} 组。")
    if len(fraction_groups) != len(fraction_columns):
        raise gr.Error(f"比例组数不匹配：期望 {len(fraction_columns)} 组，实际 {len(fraction_groups)} 组。")
    if len(context_values) != len(context_columns):
        raise gr.Error(f"上下文数值不匹配：期望 {len(context_columns)} 个，实际 {len(context_values)} 个。")

    try:
        resolved_groups, resolved_meta = resolve_component_groups(component_groups, dataset_alias_map)
        direct_result = predict_custom_mixture(
            config_path=config_path,
            checkpoint_path=checkpoint_path,
            component_smiles_groups=resolved_groups,
            fraction_groups=fraction_groups,
            context_values=context_values,
        )
    except Exception as exc:
        raise gr.Error(f"预测失败：{exc}") from exc

    assistant_text = build_local_theory_analysis(task, direct_result, resolved_meta)
    status_note = "已使用本地机理分析。"
    try:
        client = create_client()
        analysis_messages = [
            {"role": "system", "content": SYSTEM_PROMPT + "只基于已给出的工具结果分析，不要再次调用工具。"},
            {
                "role": "user",
                "content": (
                    f"{build_theory_prompt(task_key, analysis_goal)}\n"
                    f"工具结果：{json.dumps(direct_result, ensure_ascii=False)}\n"
                    f"解析后的组分：{json.dumps(resolved_meta, ensure_ascii=False)}"
                ),
            },
        ]
        response = client.chat.completions.create(model=DEFAULT_MODEL, messages=analysis_messages)
        online_text = response.choices[0].message.content
        if online_text:
            assistant_text = online_text
            status_note = "已使用在线模型解释。"
    except Exception as exc:
        status_note = f"在线解释不可用，已切换到本地分析。原因：{exc}"

    resolved_text = "\n".join(
        f"{item['input']} -> {item['smiles']} / {item['source']}"
        for group in resolved_meta
        for item in group
    )

    chat_history.append(
        {
            "role": "user",
            "content": f"[预测任务] {task['label']}\n{analysis_goal or '运行性质预测并分析结果。'}",
        }
    )
    chat_history.append({"role": "assistant", "content": assistant_text})

    prediction_value = direct_result.get("prediction")
    prediction_text = f"{prediction_value:.6g}" if isinstance(prediction_value, (int, float)) else str(prediction_value)

    return prediction_text, assistant_text, resolved_text, chat_history, status_note


def reset_all() -> tuple[list[dict[str, str]], list[dict[str, Any]], str, str, str, str]:
    return [], create_initial_messages(SYSTEM_PROMPT), "等待运行", "", "", "会话已重置。"


THEME_CSS = """
.gradio-container {
  width: 100% !important;
  max-width: none !important;
  padding-left: clamp(12px, 2vw, 28px) !important;
  padding-right: clamp(12px, 2vw, 28px) !important;
  padding-top: 0 !important;
  font-family: 'Inter', 'Source Sans 3', 'Noto Sans SC', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  --body-background-fill: #f3f2ee !important;
  --background-fill-primary: #fbfbf8 !important;
  --background-fill-secondary: #f6f5f1 !important;
  --block-background-fill: rgba(255, 255, 255, 0.96) !important;
  --block-border-color: #dddcd5 !important;
  --input-background-fill: #fbfbf8 !important;
  --input-border-color: #d8d8d2 !important;
  --chatbot-message-background-color: #fafaf7 !important;
  --chatbot-message-user-background-color: #eef5f2 !important;
  --button-primary-background-fill: #2d6658 !important;
  --button-primary-background-fill-hover: #245749 !important;
  --button-secondary-background-fill: #f7f7f4 !important;
  background:
    radial-gradient(circle at top, rgba(53, 88, 74, 0.04), transparent 22%),
    linear-gradient(180deg, #f7f7f4 0%, #f3f2ee 100%);
  color: #000000 !important;
}

.gradio-container,
.gradio-container .contain,
.gradio-container .wrap,
.gradio-container .main,
.gradio-container .gr-block,
.gradio-container .gr-column,
.gradio-container .gr-row {
  background-color: transparent !important;
}

.app-shell {
  min-height: calc(100vh - 8px);
  padding: 10px 0 14px 0;
}

.app-header {
  margin-bottom: 10px;
  padding: 0 0 8px 0;
}

.app-kicker {
  margin: 0 0 4px 0;
  color: #6b7280;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.app-title {
  margin: 0;
  color: #000000;
  font-size: 2rem;
  line-height: 1.08;
  letter-spacing: -0.04em;
  font-weight: 700;
}

.app-subtitle {
  margin: 6px 0 0 0;
  max-width: 1100px;
  color: #000000;
  font-size: 0.96rem;
  line-height: 1.5;
}

.left-rail .gr-group,
.chat-stage .gr-group {
  border: 1px solid #dddcd5 !important;
  border-radius: 0 !important;
  background: rgba(255, 255, 255, 0.94) !important;
  box-shadow: 0 12px 30px rgba(17, 24, 39, 0.04) !important;
}

.left-rail .gr-group {
  position: sticky;
  top: 10px;
}

.gradio-container .gr-group {
  padding: 12px !important;
}

.gradio-container .gr-row {
  gap: 12px !important;
}

.gradio-container .gr-column {
  gap: 12px !important;
}

.left-rail,
.chat-stage {
  min-width: 0 !important;
}

.chat-stage textarea {
  max-height: 8rem;
  line-height: 1.5 !important;
}

.chat-window,
.chat-window > div,
.chat-window [data-testid="chatbot"],
.chat-window .chatbot,
.chat-window .gradio-chatbot {
  height: clamp(340px, 48vh, 560px) !important;
  min-height: 340px !important;
  max-height: 560px !important;
}

.chat-window [data-testid="chatbot"],
.chat-window .chatbot,
.chat-window .gradio-chatbot,
.chat-window .wrap,
.chat-window .bubble-wrap,
.chat-window .message-wrap {
  overflow-y: auto !important;
}

.fixed-output textarea {
  resize: none !important;
  overflow-y: auto !important;
  line-height: 1.5 !important;
}

.resolved-box textarea {
  min-height: 160px !important;
  max-height: 160px !important;
}

.analysis-box textarea {
  min-height: 260px !important;
  max-height: 260px !important;
}

.status-box textarea {
  min-height: 88px !important;
  max-height: 88px !important;
}

.gradio-container .gr-form,
.gradio-container .gr-box,
.gradio-container .gr-panel,
.gradio-container .gr-group,
.gradio-container .block,
.gradio-container .gradio-chatbot,
.gradio-container [data-testid="bot"],
.gradio-container [data-testid="user"] {
  border-color: #dddcd5 !important;
  background: rgba(255, 255, 255, 0.96) !important;
}

.gradio-container textarea,
.gradio-container input,
.gradio-container select {
  border-radius: 0 !important;
  background: #fbfbf8 !important;
  border: 1px solid #d8d8d2 !important;
  color: #000000 !important;
  box-shadow: none !important;
}

.gradio-container label,
.gradio-container .block-label,
.gradio-container .gr-form > label,
.gradio-container .gr-block-label,
.gradio-container .gr-label,
.gradio-container legend {
  color: #000000 !important;
}

.gradio-container textarea::placeholder,
.gradio-container input::placeholder {
  color: #9ca3af !important;
}

.gradio-container button.primary {
  background: linear-gradient(135deg, #2d6658, #3a7b69) !important;
  border: none !important;
  color: #ffffff !important;
  border-radius: 0 !important;
}

.gradio-container button.primary *,
.gradio-container button.primary span,
.gradio-container button.primary p {
  color: #ffffff !important;
}

.gradio-container button.secondary {
  background: #f7f7f4 !important;
  color: #000000 !important;
  border: 1px solid #d8d8d2 !important;
  border-radius: 0 !important;
}

.gradio-container button.secondary:hover {
  background: #efe9df !important;
  color: #7c4f2f !important;
  border-color: #c8b39e !important;
}

.gradio-container [data-testid="chatbot"],
.gradio-container .chatbot,
.gradio-container .gradio-chatbot,
.gradio-container .message-wrap,
.gradio-container .bubble-wrap,
.gradio-container .message-row,
.gradio-container .panel-wrap {
  background: #fcfcf9 !important;
  border-radius: 0 !important;
  color: #000000 !important;
}

.gradio-container [data-testid="chatbot"] * {
  color: #000000 !important;
}

.gradio-container [data-testid="chatbot"] h1,
.gradio-container [data-testid="chatbot"] h2,
.gradio-container [data-testid="chatbot"] h3,
.gradio-container [data-testid="chatbot"] strong,
.gradio-container [data-testid="chatbot"] p,
.gradio-container [data-testid="chatbot"] li,
.gradio-container [data-testid="chatbot"] span {
  color: #000000 !important;
}

.gradio-container [data-testid="user"] .message,
.gradio-container .message.user,
.gradio-container .user .message,
.gradio-container .message-wrap.user {
  background: #eef5f2 !important;
  border: 1px solid #d8e6df !important;
  color: #000000 !important;
  border-radius: 0 !important;
}

.gradio-container [data-testid="bot"] .message,
.gradio-container .message.bot,
.gradio-container .bot .message,
.gradio-container .message-wrap.bot {
  background: #fafaf7 !important;
  border: 1px solid #e5e7eb !important;
  color: #000000 !important;
  border-radius: 0 !important;
}

.gradio-container .message,
.gradio-container .bubble,
.gradio-container .icon-button,
.gradio-container .gr-button {
  border-radius: 0 !important;
  color: #000000 !important;
}

.gradio-container .icon-button,
.gradio-container .icon-button svg,
.gradio-container button[aria-label*="Copy"],
.gradio-container button[aria-label*="copy"],
.gradio-container button[aria-label*="Clear"],
.gradio-container button[aria-label*="clear"],
.gradio-container button[title*="Copy"],
.gradio-container button[title*="copy"],
.gradio-container button[title*="Clear"],
.gradio-container button[title*="clear"] {
  color: #7c4f2f !important;
  fill: #7c4f2f !important;
  stroke: #7c4f2f !important;
}

.gradio-container .icon-button:hover,
.gradio-container .icon-button:hover svg,
.gradio-container button[aria-label*="Copy"]:hover,
.gradio-container button[aria-label*="copy"]:hover,
.gradio-container button[aria-label*="Clear"]:hover,
.gradio-container button[aria-label*="clear"]:hover {
  color: #9a5f37 !important;
  fill: #9a5f37 !important;
  stroke: #9a5f37 !important;
}

.gradio-container .chatbot-footer,
.gradio-container .chatbot-controls,
.gradio-container .gradio-chatbot footer,
.gradio-container .gradio-chatbot .controls {
  background: #fcfcf9 !important;
  color: #000000 !important;
}

.gradio-container .wrap-inner,
.gradio-container .form,
.gradio-container .scroll-hide {
  background: transparent !important;
}

.gradio-container .gr-markdown,
.gradio-container .gr-markdown p,
.gradio-container .gr-markdown li,
.gradio-container .gr-markdown strong,
.gradio-container .gr-markdown h1,
.gradio-container .gr-markdown h2,
.gradio-container .gr-markdown h3,
.gradio-container .prose {
  color: #000000 !important;
}

.gradio-container .gradio-chatbot label,
.gradio-container .gr-chatbot label,
.gradio-container .gr-markdown h3,
.gradio-container .gr-markdown h2,
.gradio-container .gr-markdown h1 {
  color: #000000 !important;
}

.left-rail,
.left-rail *,
.chat-stage,
.chat-stage * {
  color: #000000 !important;
}

.left-rail .gr-markdown *,
.chat-stage .gr-markdown *,
.left-rail .panel-note,
.chat-stage .panel-note,
.left-rail h1,
.left-rail h2,
.left-rail h3,
.left-rail p,
.left-rail span,
.chat-stage h1,
.chat-stage h2,
.chat-stage h3,
.chat-stage p,
.chat-stage span {
  color: #000000 !important;
}

.panel-note {
  margin: 0 0 4px 0;
  color: #000000;
  font-size: 0.9rem;
  line-height: 1.45;
}

@media (min-width: 1200px) {
  .left-rail {
    max-width: 420px;
  }
}

@media (max-width: 1100px) {
  .app-title {
    font-size: 1.7rem;
  }

  .app-subtitle {
    max-width: 100%;
  }

  .left-rail .gr-group {
    position: static;
  }

  .chat-window,
  .chat-window > div,
  .chat-window .wrap,
  .chat-window .bubble-wrap,
  .chat-window .message-wrap,
  .chat-window .message-row,
  .chat-window [data-testid="chatbot"],
  .chat-window .chatbot,
  .chat-window .gradio-chatbot {
    height: clamp(300px, 46vh, 540px) !important;
    min-height: 300px !important;
    max-height: 540px !important;
  }
}

@media (max-width: 760px) {
  .gradio-container {
    padding-left: 10px !important;
    padding-right: 10px !important;
  }

  .app-shell {
    min-height: auto;
    padding: 8px 0 12px 0;
  }

  .app-header {
    margin-bottom: 8px;
    padding-bottom: 6px;
  }

  .chat-window,
  .chat-window > div,
  .chat-window .wrap,
  .chat-window .bubble-wrap,
  .chat-window .message-wrap,
  .chat-window .message-row,
  .chat-window [data-testid="chatbot"],
  .chat-window .chatbot,
  .chat-window .gradio-chatbot {
    height: clamp(260px, 42vh, 460px) !important;
    min-height: 260px !important;
    max-height: 460px !important;
  }
}
"""


def build_app() -> gr.Blocks:
    theme = gr.themes.Soft(
        primary_hue="emerald",
        secondary_hue="gray",
        neutral_hue="stone",
        radius_size=gr.themes.sizes.radius_md,
        text_size=gr.themes.sizes.text_md,
        spacing_size=gr.themes.sizes.spacing_md,
        font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui", "sans-serif"],
        font_mono=[gr.themes.GoogleFont("IBM Plex Mono"), "ui-monospace", "Consolas", "monospace"],
    )

    with gr.Blocks(theme=theme, css=THEME_CSS, title="Chem World") as demo:
        message_state = gr.State(create_initial_messages(SYSTEM_PROMPT))

        with gr.Column(elem_classes=["app-shell"]):
            gr.HTML(
                """
                <div class="app-header">
                  <p class="app-kicker">Chem World</p>
                  <h1 class="app-title">化学混合物性质预测与对话分析</h1>
                  <p class="app-subtitle">
                    在左侧设置任务与输入体系，在右侧连续追问、比较和解释结果。
                    这是一个面向研究使用的化学工作台，而不是配置页面。
                  </p>
                </div>
                """
            )

            with gr.Row(equal_height=False):
                with gr.Column(scale=3, min_width=340, elem_classes=["left-rail"]):
                    with gr.Group():
                        gr.Markdown("### 任务设置")
                        gr.HTML("<p class='panel-note'>选择目标性质、输入组分与条件，并查看预测值与运行状态。</p>")
                        task_select = gr.Dropdown(
                            choices=task_dropdown_choices(),
                            value=DEFAULT_TASK_KEY,
                            label="任务类型",
                        )
                        task_summary = gr.Markdown()
                        prediction_value = gr.Textbox(label="预测值", value="等待运行", interactive=False)
                        prediction_unit = gr.Textbox(label="单位说明", interactive=False)
                        components_input = gr.Textbox(
                            label="组分输入",
                            lines=3,
                            placeholder="一行是一组，同组内用 | 分隔，例如：乙醇 | 水",
                        )
                        fractions_input = gr.Textbox(
                            label="摩尔分数",
                            lines=2,
                            placeholder="0.35 | 0.65",
                        )
                        context_input = gr.Textbox(
                            label="上下文条件",
                            placeholder="例如：298.15，多个值用 | 分隔",
                        )
                        analysis_goal = gr.Textbox(
                            label="分析目标",
                            lines=2,
                            placeholder="例如：解释为什么该体系的密度偏高。",
                        )
                        with gr.Row():
                            fill_demo_btn = gr.Button("填入示例", variant="secondary")
                            predict_btn = gr.Button("运行预测", variant="primary")
                        resolved_text = gr.Textbox(label="组分解析", lines=7, interactive=False, elem_classes=["fixed-output", "resolved-box"])
                        status_note = gr.Textbox(label="运行状态", interactive=False, elem_classes=["fixed-output", "status-box"])

                with gr.Column(scale=7, min_width=760, elem_classes=["chat-stage"]):
                    with gr.Group():
                        gr.Markdown("### 对话记录")
                        gr.HTML("<p class='panel-note'>像聊天一样连续追问结构、相互作用和机理，也可以在运行预测后继续展开分析。</p>")
                        chatbot = gr.Chatbot(
                            type="messages",
                            height=620,
                            show_copy_button=True,
                            label="Chem World Chat",
                            elem_classes=["chat-window"],
                        )
                        analysis_output = gr.Textbox(label="最近一次机理分析", lines=10, interactive=False, elem_classes=["fixed-output", "analysis-box"])
                        chat_input = gr.Textbox(
                            label="输入问题",
                            lines=3,
                            placeholder="例如：为什么乙醇和水的混合密度不是线性平均？",
                        )
                        with gr.Row():
                            send_btn = gr.Button("发送", variant="primary")
                            reset_btn = gr.Button("重置会话", variant="secondary")

        initial_summary, initial_unit = summarize_task(DEFAULT_TASK_KEY)
        demo.load(
            lambda: (
                initial_summary,
                initial_unit,
                [{"role": "assistant", "content": "欢迎来到 Chem World。你可以先运行一个任务，也可以直接开始提问。"}],
                "就绪",
            ),
            outputs=[task_summary, prediction_unit, chatbot, status_note],
        )

        task_select.change(
            summarize_task,
            inputs=task_select,
            outputs=[task_summary, prediction_unit],
        ).then(
            fill_demo_inputs,
            inputs=task_select,
            outputs=[components_input, fractions_input, context_input, analysis_goal],
        )

        fill_demo_btn.click(
            fill_demo_inputs,
            inputs=task_select,
            outputs=[components_input, fractions_input, context_input, analysis_goal],
        )

        send_btn.click(
            chat_once,
            inputs=[chat_input, chatbot, message_state],
            outputs=[chatbot, message_state, chat_input],
        )
        chat_input.submit(
            chat_once,
            inputs=[chat_input, chatbot, message_state],
            outputs=[chatbot, message_state, chat_input],
        )

        predict_btn.click(
            predict_and_analyze,
            inputs=[task_select, components_input, fractions_input, context_input, analysis_goal, chatbot],
            outputs=[prediction_value, analysis_output, resolved_text, chatbot, status_note],
        )

        reset_btn.click(
            reset_all,
            outputs=[chatbot, message_state, prediction_value, prediction_unit, analysis_output, status_note],
        ).then(
            lambda: "",
            outputs=resolved_text,
        )

    return demo


demo = build_app()


if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", "7860")))
