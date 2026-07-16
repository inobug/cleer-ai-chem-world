from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
CHEMIXHUB_ROOT = Path(os.environ.get("CHEMIXHUB_ROOT", ROOT_DIR)).expanduser().resolve()
CONFIG_DIR = CHEMIXHUB_ROOT / "config"
OUTPUTS_DIR = CHEMIXHUB_ROOT / "outputs"
DEFAULT_MODEL = os.environ.get("CHEMIXHUB_CHAT_MODEL", "qwen3.7-plus")

SYSTEM_PROMPT = (
    "你是 Cleer Property 的化学混合物性质预测与机理分析助手。"
    "用户可以自由提问，也可以要求预测密度、黏度、溶解度、电导率、熔点等混合物性质。"
    "当需要模型预测时，应使用本地 CheMixHub 工具结果。"
    "分析时优先从分子结构、极性、氢键、离子缔合、分子尺寸、链长或支化、"
    "堆积效率、温度效应和溶剂化机制解释。"
    "回答使用中文，重点讲清楚结构与性质之间的关系。"
)

PROPERTY_PROFILES = {
    "density": {
        "match": ["density"], "label": "密度",
        "summary": "关注分子体积、极性匹配、氢键网络和混合致密化。",
        "focus": "请重点解释分子体积、极性、氢键、形状互补性和堆积效率如何影响密度。",
        "unit_hint": "单位与数据集标签保持一致。",
        "examples": {"components": "乙醇 | 水", "fractions": "0.35 | 0.65", "context": "298.15"},
    },
    "viscosity": {
        "match": ["viscosity", "log_viscosity"], "label": "黏度",
        "summary": "关注链长、构象摩擦、氢键或缔合网络和温度激活流动。",
        "focus": "请重点解释分子尺寸、链长、支化、氢键网络和温度如何改变流动阻力。",
        "unit_hint": "可能为原始黏度或对数黏度，取决于所选任务。",
        "examples": {"components": "乙醇 | 水", "fractions": "0.5 | 0.5", "context": "298.15"},
    },
    "conductivity": {
        "match": ["conductivity"], "label": "电导率",
        "summary": "关注载流子浓度、离子缔合、溶剂化、介电环境和黏度耦合。",
        "focus": "请重点解释离子解离、溶剂化壳层、黏度、温度和迁移阻力如何影响电导率。",
        "unit_hint": "可能为电导率或对数电导率，取决于所选任务。",
        "examples": {"components": "CCOC(=O)OC | COC(=O)OC", "fractions": "0.4 | 0.6", "context": "298.15"},
    },
    "solubility": {
        "match": ["solubility"], "label": "溶解度",
        "summary": "关注溶剂化补偿、极性匹配、氢键供受体和疏水或亲水平衡。",
        "focus": "请重点解释溶剂化、极性匹配、氢键供受体、疏水效应和温度如何影响溶解度。",
        "unit_hint": "可能为溶解度或对数溶解度，取决于所选任务。",
        "examples": {"components": "水 | 乙醇\nCC(=O)Nc1ccc(O)cc1", "fractions": "0.7 | 0.3\n1.0", "context": "298.15"},
    },
    "melting": {
        "match": ["melting"], "label": "熔点",
        "summary": "关注晶格稳定性、共熔效应、氢键网络和组分相互作用。",
        "focus": "请重点解释晶格破坏、氢键竞争、分子形状和共熔相互作用如何影响熔点。",
        "unit_hint": "通常为温度，单位随数据集标注。",
        "examples": {"components": "CCO | O", "fractions": "0.5 | 0.5", "context": ""},
    },
}


class ChemError(Exception):
    """User-facing error surfaced to the web client."""


class DependencyError(ChemError):
    """An optional CheMixHub dependency is not available."""


def ensure_runtime_paths() -> None:
    for path in (CHEMIXHUB_ROOT, CHEMIXHUB_ROOT / "src"):
        value = str(path)
        if value not in sys.path:
            sys.path.insert(0, value)


def load_omegaconf():
    try:
        from omegaconf import OmegaConf  # noqa: PLC0415
    except Exception as exc:
        raise DependencyError("未安装 omegaconf。请先安装完整的 CheMixHub 依赖。") from exc
    return OmegaConf


def load_resolver() -> dict[str, Any]:
    ensure_runtime_paths()
    try:
        from agents.chemical_resolver import (  # noqa: PLC0415
            build_dataset_alias_map, resolve_component_groups,
            split_component_groups, split_context_values, split_numeric_groups,
        )
    except Exception as exc:
        raise DependencyError("未找到 agents.chemical_resolver，请提供 CheMixHub agents/ 目录。") from exc
    return locals()


def load_agent() -> dict[str, Any]:
    ensure_runtime_paths()
    try:
        from agents.qwen_chemixhub_agent import (  # noqa: PLC0415
            create_client, create_initial_messages, predict_custom_mixture,
            run_agent_conversation,
        )
    except Exception as exc:
        raise DependencyError("未找到 agents.qwen_chemixhub_agent，请提供 CheMixHub agents/ 目录。") from exc
    return locals()


def create_initial_messages(system_prompt: str = SYSTEM_PROMPT) -> list[dict[str, Any]]:
    try:
        return load_agent()["create_initial_messages"](system_prompt)
    except DependencyError:
        return [{"role": "system", "content": system_prompt}]

