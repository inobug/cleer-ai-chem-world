"""Web-facing business logic for Chem World.

This module mirrors the business logic in ``app.py`` (the original Gradio
application) but is framework-agnostic so the Flask server can reuse it:

* ``gr.Error`` becomes :class:`ChemError` (a plain exception).
* Heavy / optional dependencies (``omegaconf``, ``agents.*``, ``mixhub``) are
  imported lazily so the server still starts before the real CheMixHub
  dependencies are dropped into the project root. When a dependency is missing
  the relevant call raises :class:`ChemError` with a clear message instead of
  crashing the process at import time.

``app.py`` is intentionally left untouched — it remains the reference
implementation of the same logic.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
CHEMIXHUB_ROOT = Path(os.environ.get("CHEMIXHUB_ROOT", ROOT_DIR)).expanduser().resolve()
CONFIG_DIR = CHEMIXHUB_ROOT / "config"
OUTPUTS_DIR = CHEMIXHUB_ROOT / "outputs"
DEFAULT_MODEL = os.environ.get("CHEMIXHUB_CHAT_MODEL", "qwen3.7-plus")


def _ensure_runtime_paths() -> None:
    import sys

    for path in (CHEMIXHUB_ROOT, CHEMIXHUB_ROOT / "src"):
        value = str(path)
        if value not in sys.path:
            sys.path.insert(0, value)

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


class ChemError(Exception):
    """User-facing error surfaced to the web client (analogue of ``gr.Error``)."""


class DependencyError(ChemError):
    """Raised when an optional CheMixHub dependency has not been provided yet."""


# --------------------------------------------------------------------------- #
# Lazy dependency loaders                                                      #
# --------------------------------------------------------------------------- #
def _load_omegaconf():
    try:
        from omegaconf import OmegaConf  # noqa: PLC0415
    except Exception as exc:  # pragma: no cover - depends on user's env
        raise DependencyError(
            "未安装 omegaconf。请先 `pip install omegaconf`，或放入完整的 CheMixHub 依赖。"
        ) from exc
    return OmegaConf


def _load_resolver():
    _ensure_runtime_paths()
    try:
        from agents.chemical_resolver import (  # noqa: PLC0415
            build_dataset_alias_map,
            resolve_component_groups,
            split_component_groups,
            split_context_values,
            split_numeric_groups,
        )
    except Exception as exc:  # pragma: no cover
        raise DependencyError(
            "未找到 agents.chemical_resolver。请把 CheMixHub 的 agents/ 目录放到项目根目录后重试。"
        ) from exc
    return {
        "build_dataset_alias_map": build_dataset_alias_map,
        "resolve_component_groups": resolve_component_groups,
        "split_component_groups": split_component_groups,
        "split_context_values": split_context_values,
        "split_numeric_groups": split_numeric_groups,
    }


def _load_agent():
    _ensure_runtime_paths()
    try:
        from agents.qwen_chemixhub_agent import (  # noqa: PLC0415
            create_client,
            create_initial_messages,
            predict_custom_mixture,
            run_agent_conversation,
        )
    except Exception as exc:  # pragma: no cover
        raise DependencyError(
            "未找到 agents.qwen_chemixhub_agent。请把 CheMixHub 的 agents/ 目录放到项目根目录后重试。"
        ) from exc
    return {
        "create_client": create_client,
        "create_initial_messages": create_initial_messages,
        "predict_custom_mixture": predict_custom_mixture,
        "run_agent_conversation": run_agent_conversation,
    }


def create_initial_messages(system_prompt: str = SYSTEM_PROMPT) -> list[dict[str, Any]]:
    """Return the seed message list. Falls back to a local seed if agents missing."""
    try:
        return _load_agent()["create_initial_messages"](system_prompt)
    except DependencyError:
        return [{"role": "system", "content": system_prompt}]


# --------------------------------------------------------------------------- #
# Task catalog (mirrors app.py)                                                #
# --------------------------------------------------------------------------- #
def humanize_stem(stem: str) -> str:
    return stem.replace("best_model_dict_", "").replace("_", " ").replace("-", " ").strip().title()


def discover_checkpoint_options() -> list[dict[str, str]]:
    options = []
    if not OUTPUTS_DIR.exists():
        return options
    for path in sorted(OUTPUTS_DIR.glob("best_model_dict_*.pt")):
        options.append(
            {
                "key": path.stem.replace("best_model_dict_", ""),
                "label": humanize_stem(path.stem),
                "path": str(path.relative_to(CHEMIXHUB_ROOT)).replace("\\", "/"),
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
    """Scan config/*.yaml + outputs/*.pt. Returns {} gracefully if unavailable."""
    if not CONFIG_DIR.exists():
        return {}
    try:
        OmegaConf = _load_omegaconf()
    except DependencyError:
        return {}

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
            "config_path": str(config_path.relative_to(CHEMIXHUB_ROOT)).replace("\\", "/"),
            "checkpoint_path": checkpoint_path,
            "featurization": str(featurization) if featurization else "",
        }
    return catalog


# Built once at import; rebuildable via refresh_catalog().
TASK_CATALOG: dict[str, dict[str, Any]] = build_task_catalog()
DEFAULT_TASK_KEY = next(iter(TASK_CATALOG), "")


def refresh_catalog() -> dict[str, dict[str, Any]]:
    """Rebuild the catalog (e.g. after the user drops in config/ + outputs/)."""
    global TASK_CATALOG, DEFAULT_TASK_KEY
    TASK_CATALOG = build_task_catalog()
    DEFAULT_TASK_KEY = next(iter(TASK_CATALOG), "")
    return TASK_CATALOG


def dependency_status() -> dict[str, Any]:
    """Report which optional pieces are present, for a UI banner."""
    status = {"omegaconf": False, "agents": False, "config_dir": CONFIG_DIR.exists(),
              "outputs_dir": OUTPUTS_DIR.exists(), "task_count": len(TASK_CATALOG)}
    try:
        _load_omegaconf()
        status["omegaconf"] = True
    except DependencyError:
        pass
    try:
        _load_agent()
        status["agents"] = True
    except DependencyError:
        pass
    status["ready"] = status["omegaconf"] and status["agents"] and status["task_count"] > 0
    return status


_DATASET_CACHE: dict[str, Any] = {}
_FRONTEND_CATALOG: list[dict[str, Any]] | None = None


def _category_for_property(property_name: str) -> str | None:
    normalized = property_name.casefold()
    if "density" in normalized:
        return "density"
    if "viscosity" in normalized:
        return "viscosity"
    if "conductivity" in normalized:
        return "conductivity"
    if "solubility" in normalized:
        return "solubility"
    if "melting" in normalized:
        return "melting"
    if "enthalpy of mixing" in normalized:
        return "enthalpy"
    return None


def _dataset_for_task(task: dict[str, Any]):
    dataset_name = task["dataset"]
    if dataset_name not in _DATASET_CACHE:
        _, dataset = load_dataset_for_config(task["config_path"])
        _DATASET_CACHE[dataset_name] = dataset
    return _DATASET_CACHE[dataset_name]


def _matching_rows(dataset, property_name: str) -> list[dict[str, Any]]:
    target = property_name.casefold()
    return [
        row for row in dataset.data
        if str(row.get("property", "")).casefold() == target
    ]


def _example_row(rows: list[dict[str, Any]], id_columns: list[str], context_columns: list[str]):
    def score(row: dict[str, Any]) -> float:
        component_count = sum(len(row.get(column) or []) for column in id_columns)
        context_distance = 0.0
        for column in context_columns:
            try:
                context_distance += abs(float(row[column]) - 298.15) / 100
            except (KeyError, TypeError, ValueError):
                context_distance += 10
        return component_count + context_distance

    return min(rows, key=score) if rows else None


def _component_rows(dataset) -> dict[int, dict[str, Any]]:
    return {int(index): row for index, row in dataset.compounds.iterrows()}


def _group_label(column: str) -> str:
    if column.endswith("_solvent"):
        return "溶剂组"
    if column.endswith("_drug"):
        return "药物 / 溶质"
    return "混合物组分"


def build_frontend_catalog(force: bool = False) -> list[dict[str, Any]]:
    global _FRONTEND_CATALOG
    if _FRONTEND_CATALOG is not None and not force:
        return _FRONTEND_CATALOG

    OmegaConf = _load_omegaconf()
    catalog: list[dict[str, Any]] = []
    for task_key, task in TASK_CATALOG.items():
        category = _category_for_property(task["property"])
        if category is None:
            continue

        dataset = _dataset_for_task(task)
        columns = dataset.metadata["columns"]
        id_columns = list(columns["id_column"])
        fraction_columns = list(columns["fraction_column"])
        context_columns = list(columns["context_columns"])
        rows = _matching_rows(dataset, task["property"])
        example_row = _example_row(rows, id_columns, context_columns)
        compounds = _component_rows(dataset)

        component_groups = []
        example_groups = []
        for index, id_column in enumerate(id_columns):
            counts = [len(row.get(id_column) or []) for row in rows if row.get(id_column)]
            fraction_column = fraction_columns[index] if index < len(fraction_columns) else None
            component_groups.append(
                {
                    "key": id_column,
                    "label": _group_label(id_column),
                    "fractionRequired": fraction_column is not None,
                    "minComponents": min(counts) if counts else 1,
                    "maxComponents": max(counts) if counts else 1,
                    "fixedSize": id_column.endswith("_drug"),
                }
            )

            identifiers = list(example_row.get(id_column) or []) if example_row else []
            fractions = list(example_row.get(fraction_column) or []) if example_row and fraction_column else []
            example_components = []
            for component_index, identifier in enumerate(identifiers):
                compound = compounds.get(int(identifier), {})
                smiles = str(compound.get("smiles") or "")
                name = str(compound.get("name") or smiles or identifier)
                raw_fraction = fractions[component_index] if component_index < len(fractions) else None
                fraction = None
                if raw_fraction is not None:
                    numeric_fraction = float(raw_fraction)
                    fraction = numeric_fraction * 100 if abs(numeric_fraction) <= 1.000001 else numeric_fraction
                example_components.append(
                    {
                        "name": name,
                        "english": name,
                        "formula": smiles,
                        "fraction": fraction,
                    }
                )
            example_groups.append(example_components)

        context_values: dict[str, float] = {}
        contexts = []
        for context_column in context_columns:
            values = [float(row[context_column]) for row in rows if row.get(context_column) not in (None, "")]
            default_value = float(example_row[context_column]) if example_row else 298.15
            context_values[context_column] = default_value
            contexts.append(
                {
                    "key": context_column,
                    "label": "温度" if context_column in {"T", "Temperature, K"} else context_column,
                    "unit": "K" if context_column in {"T", "Temperature, K"} else "",
                    "min": min(values) if values else None,
                    "max": max(values) if values else None,
                    "defaultValue": default_value,
                }
            )

        unit = str(example_row.get("unit") or "") if example_row else ""
        metrics_path = OUTPUTS_DIR / f"metrics_{task_key}.yaml"
        metrics = {}
        if metrics_path.exists():
            metrics_config = OmegaConf.load(metrics_path)
            metric_mapping = {
                "r2": "R2Score",
                "mae": "MeanAbsoluteError",
                "mse": "MeanSquaredError",
                "pearson": "PearsonCorrCoef",
                "kendall": "KendallRankCorrCoef",
            }
            for response_key, config_key in metric_mapping.items():
                value = OmegaConf.select(metrics_config, config_key)
                if value is not None:
                    metrics[response_key] = float(value)

        catalog.append(
            {
                "key": task_key,
                "category": category,
                "label": task["label"],
                "dataset": task["dataset"],
                "property": task["property"],
                "unit": unit or None,
                "description": task["summary"],
                "featurization": task["featurization"],
                "configPath": task["config_path"],
                "checkpointPath": task["checkpoint_path"],
                "metrics": metrics,
                "componentGroups": component_groups,
                "contexts": contexts,
                "example": {
                    "componentGroups": example_groups,
                    "contextValues": context_values,
                    "analysisGoal": f"请预测 {task['property']}，并解释该体系的结构-性质关系。",
                },
            }
        )

    _FRONTEND_CATALOG = catalog
    return catalog


def build_data_asset_catalog() -> list[dict[str, Any]]:
    assets: dict[str, dict[str, Any]] = {}
    for task in build_frontend_catalog():
        dataset_name = task["dataset"]
        if dataset_name not in assets:
            dataset = _dataset_for_task(task)
            columns = dataset.metadata["columns"]
            rows = getattr(dataset, "data", [])
            compounds = getattr(dataset, "compounds", None)
            assets[dataset_name] = {
                "key": dataset_name,
                "name": dataset_name,
                "row_count": len(rows),
                "compound_count": int(len(compounds)) if compounds is not None else None,
                "properties": [],
                "tasks": [],
                "id_columns": list(columns.get("id_column", [])),
                "fraction_columns": list(columns.get("fraction_column", [])),
                "context_columns": list(columns.get("context_columns", [])),
                "context_schema": [],
                "featurizations": [],
            }
        asset = assets[dataset_name]
        if task["property"] not in asset["properties"]:
            asset["properties"].append(task["property"])
        if task["key"] not in asset["tasks"]:
            asset["tasks"].append(task["key"])
        if task["featurization"] not in asset["featurizations"]:
            asset["featurizations"].append(task["featurization"])
        for context in task["contexts"]:
            if not any(item["key"] == context["key"] for item in asset["context_schema"]):
                asset["context_schema"].append(context)
    return sorted(assets.values(), key=lambda item: item["name"])


def build_model_asset_catalog() -> list[dict[str, Any]]:
    assets = []
    catalog = build_frontend_catalog()
    task_by_checkpoint = {task["checkpointPath"]: task for task in catalog}
    for checkpoint_option in discover_checkpoint_options():
        checkpoint_path = checkpoint_option["path"]
        task = task_by_checkpoint.get(checkpoint_path)
        checkpoint = CHEMIXHUB_ROOT / checkpoint_path
        if not checkpoint.exists():
            continue
        stat = checkpoint.stat()
        assets.append(
            {
                "key": task["key"] if task else checkpoint_option["key"],
                "name": task["label"] if task else checkpoint_option["label"],
                "task_key": task["key"] if task else None,
                "category": task["category"] if task else "unknown",
                "dataset": task["dataset"] if task else None,
                "property": task["property"] if task else None,
                "unit": task["unit"] if task else None,
                "featurization": task["featurization"] if task else None,
                "metrics": task["metrics"] if task else {},
                "checkpoint": checkpoint_path,
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                "device": "CUDA / CPU",
                "status": "可用" if task else "未映射任务",
            }
        )
    return sorted(assets, key=lambda item: item["name"])


def build_analysis_provider_catalog() -> list[dict[str, Any]]:
    key = os.environ.get("QWEN_API_KEY", "")
    base_url = os.environ.get("QWEN_BASE_URL", "")
    model = os.environ.get("CHEMIXHUB_CHAT_MODEL", DEFAULT_MODEL)
    return [
        {
            "key": "qwen",
            "provider": "PackyAPI / OpenAI Compatible",
            "model": model,
            "base_url": base_url or "未配置",
            "role": "机理分析、连续对话与结果解释",
            "configured": bool(key and base_url),
            "status": "已配置" if key and base_url else "未配置",
            "online": bool(key and base_url),
        }
    ]


# --------------------------------------------------------------------------- #
# Dataset loading + prompts (mirrors app.py)                                   #
# --------------------------------------------------------------------------- #
def load_dataset_for_config(config_path: str):
    OmegaConf = _load_omegaconf()
    config = OmegaConf.load(CHEMIXHUB_ROOT / config_path)
    _ensure_runtime_paths()
    try:
        from mixhub.data.data import DATA_CATALOG  # noqa: PLC0415
    except Exception as exc:
        raise DependencyError(
            "未找到 mixhub.data。请把 CheMixHub 的 src/ 目录放到项目根目录后重试。"
        ) from exc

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
    external_count = sum(
        1 for group in resolved_meta for item in group if item.get("source") != "dataset_name"
    )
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


def task_dropdown_choices() -> list[dict[str, str]]:
    return [{"label": task["label"], "value": key} for key, task in TASK_CATALOG.items()]


def summarize_task(task_key: str) -> tuple[str, str]:
    task = TASK_CATALOG[task_key]
    return (task["summary"], task["unit_hint"])


def fill_demo_inputs(task_key: str) -> dict[str, str]:
    task = TASK_CATALOG[task_key]
    examples = task.get("examples", {})
    return {
        "components": examples.get("components", "乙醇 | 水"),
        "fractions": examples.get("fractions", "0.5 | 0.5"),
        "context": examples.get("context", ""),
        "analysis_goal": f"请预测 {task['property']}，并解释该体系的结构-性质关系。",
    }


# --------------------------------------------------------------------------- #
# Service functions (mirror chat_once / predict_and_analyze)                   #
# --------------------------------------------------------------------------- #
def run_chat(message: str, message_state: list[dict[str, Any]] | None) -> dict[str, Any]:
    """Single chat turn. Returns {'assistant': str, 'messages': list, 'online': bool}."""
    message_state = list(message_state or create_initial_messages(SYSTEM_PROMPT))
    text = (message or "").strip()
    if not text:
        return {"assistant": "", "messages": message_state, "online": False, "skipped": True}

    message_state.append({"role": "user", "content": text})
    online = False
    try:
        agent = _load_agent()
        client = agent["create_client"]()
        result = agent["run_agent_conversation"](
            client=client, model=DEFAULT_MODEL, messages=message_state
        )
        assistant_text = result["assistant_text"]
        online = True
    except Exception as exc:  # includes DependencyError + network/API errors
        assistant_text = build_local_chat_response(text, str(exc))
        message_state.append({"role": "assistant", "content": assistant_text})

    return {"assistant": assistant_text, "messages": message_state, "online": online}


def _prediction_to_text(value: Any) -> str:
    if isinstance(value, (int, float)):
        return f"{value:.6g}"
    return str(value)


def _linspace(start: float, stop: float, count: int) -> list[float]:
    if count <= 1 or start == stop:
        return [start]
    step = (stop - start) / (count - 1)
    return [start + step * index for index in range(count)]


def run_prediction_sweep(
    task_key: str,
    components_text: str,
    fractions_text: str,
    context_text: str,
) -> dict[str, Any]:
    """Run a real local-model response sweep without invoking the chat model."""
    if task_key not in TASK_CATALOG:
        raise ChemError("未知预测任务。")

    task = TASK_CATALOG[task_key]
    config_path = task["config_path"]
    checkpoint_path = task["checkpoint_path"]
    absolute_config_path = str(CHEMIXHUB_ROOT / config_path)
    absolute_checkpoint_path = str(CHEMIXHUB_ROOT / checkpoint_path)
    resolver = _load_resolver()
    agent = _load_agent()

    try:
        _, dataset = load_dataset_for_config(config_path)
        dataset_alias_map = resolver["build_dataset_alias_map"](dataset)
        component_groups = resolver["split_component_groups"](components_text or "")
        fraction_groups = resolver["split_numeric_groups"](fractions_text or "")
        context_values = resolver["split_context_values"](context_text or "")
        resolved_groups, resolved_meta = resolver["resolve_component_groups"](
            component_groups, dataset_alias_map
        )
    except Exception as exc:
        raise ChemError(f"趋势输入解析失败：{exc}") from exc

    columns = dataset.metadata["columns"]
    id_columns = list(columns["id_column"])
    fraction_columns = list(columns["fraction_column"])
    context_columns = list(columns["context_columns"])
    if len(component_groups) != len(id_columns):
        raise ChemError("趋势扫描的组分组数与任务配置不匹配。")
    if len(fraction_groups) != len(fraction_columns):
        raise ChemError("趋势扫描的比例组数与任务配置不匹配。")
    if len(context_values) != len(context_columns):
        raise ChemError("趋势扫描的上下文数与任务配置不匹配。")

    frontend_task = next(
        (item for item in build_frontend_catalog() if item["key"] == task_key),
        None,
    )
    started_at = time.perf_counter()
    sweep_inputs: list[tuple[float, list[list[float]], list[float]]] = []
    axis: dict[str, Any]

    if context_columns:
        context_index = 0
        schema = (frontend_task.get("contexts", []) if frontend_task else [])
        field = schema[context_index] if context_index < len(schema) else {}
        current_value = float(context_values[context_index])
        minimum = float(field.get("min", current_value - 10.0))
        maximum = float(field.get("max", current_value + 10.0))
        total_range = max(maximum - minimum, 1.0)
        half_window = min(25.0, max(5.0, total_range * 0.12))
        lower = max(minimum, current_value - half_window)
        upper = min(maximum, current_value + half_window)
        values = sorted(set(_linspace(lower, upper, 9) + [current_value]))
        for value in values:
            next_context = list(context_values)
            next_context[context_index] = value
            sweep_inputs.append((value, [list(group) for group in fraction_groups], next_context))
        axis = {
            "type": "context",
            "key": context_columns[context_index],
            "label": field.get("label", context_columns[context_index]),
            "unit": field.get("unit", ""),
            "current_value": current_value,
        }
    else:
        group_index = next(
            (
                index
                for index, group in enumerate(component_groups)
                if len(group) == 2 and index < len(fraction_columns) and fraction_columns[index] is not None
            ),
            None,
        )
        if group_index is None:
            return {
                "available": False,
                "reason": "该任务没有可扫描的上下文参数或二元配比。",
                "points": [],
            }
        current_value = float(fraction_groups[group_index][0])
        values = sorted(set(_linspace(0.0, 1.0, 11) + [current_value]))
        for value in values:
            next_fractions = [list(group) for group in fraction_groups]
            next_fractions[group_index] = [value, 1.0 - value]
            sweep_inputs.append((value * 100.0, next_fractions, list(context_values)))
        first_component = resolved_meta[group_index][0]["input"]
        axis = {
            "type": "composition",
            "key": f"fraction_group_{group_index}",
            "label": f"{first_component} 摩尔分数",
            "unit": "%",
            "current_value": current_value * 100.0,
        }

    points = []
    for axis_value, next_fractions, next_context in sweep_inputs:
        try:
            output = agent["predict_custom_mixture"](
                config_path=absolute_config_path,
                checkpoint_path=absolute_checkpoint_path,
                component_smiles_groups=resolved_groups,
                fraction_groups=next_fractions,
                context_values=next_context,
            )
            prediction = output.get("prediction")
            if isinstance(prediction, (int, float)):
                points.append({"x": axis_value, "y": float(prediction)})
        except Exception as exc:
            raise ChemError(f"趋势扫描失败：{exc}") from exc

    return {
        "available": bool(points),
        "axis": axis,
        "points": points,
        "property": task["property"],
        "unit": frontend_task.get("unit") if frontend_task else None,
        "value_scale": "log" if "log" in str(task["property"]).casefold() else "linear",
        "compute_time": time.perf_counter() - started_at,
        "source": "local_model_sweep",
    }


def run_prediction(
    task_key: str,
    components_text: str,
    fractions_text: str,
    context_text: str,
    analysis_goal: str,
    checkpoint_override: str | None = None,
) -> dict[str, Any]:
    """Mirror of app.py::predict_and_analyze, returning a structured dict."""
    if task_key not in TASK_CATALOG:
        raise ChemError("未知预测任务。请先在 config/ 中提供任务配置。")

    task = TASK_CATALOG[task_key]
    config_path = task["config_path"]
    checkpoint_path = checkpoint_override or task["checkpoint_path"]
    absolute_config_path = str(CHEMIXHUB_ROOT / config_path)
    absolute_checkpoint_path = str(CHEMIXHUB_ROOT / checkpoint_path)
    started_at = time.perf_counter()

    resolver = _load_resolver()
    agent = _load_agent()

    try:
        config, dataset = load_dataset_for_config(config_path)
        dataset_alias_map = resolver["build_dataset_alias_map"](dataset)
    except DependencyError:
        raise
    except Exception as exc:
        raise ChemError(f"无法加载任务配置或数据集：{exc}") from exc

    try:
        component_groups = resolver["split_component_groups"](components_text or "")
        fraction_groups = resolver["split_numeric_groups"](fractions_text or "")
        context_values = resolver["split_context_values"](context_text or "")
    except Exception as exc:
        raise ChemError(f"输入解析失败：{exc}") from exc

    id_columns = dataset.metadata["columns"]["id_column"]
    fraction_columns = dataset.metadata["columns"]["fraction_column"]
    context_columns = dataset.metadata["columns"]["context_columns"]

    if len(component_groups) != len(id_columns):
        raise ChemError(f"组分组数不匹配：期望 {len(id_columns)} 组，实际 {len(component_groups)} 组。")
    if len(fraction_groups) != len(fraction_columns):
        raise ChemError(f"比例组数不匹配：期望 {len(fraction_columns)} 组，实际 {len(fraction_groups)} 组。")
    if len(context_values) != len(context_columns):
        raise ChemError(
            f"上下文数值不匹配：期望 {len(context_columns)} 个，实际 {len(context_values)} 个。"
        )

    try:
        resolved_groups, resolved_meta = resolver["resolve_component_groups"](
            component_groups, dataset_alias_map
        )
        inference_started_at = time.perf_counter()
        direct_result = agent["predict_custom_mixture"](
            config_path=absolute_config_path,
            checkpoint_path=absolute_checkpoint_path,
            component_smiles_groups=resolved_groups,
            fraction_groups=fraction_groups,
            context_values=context_values,
        )
        inference_time = time.perf_counter() - inference_started_at
    except Exception as exc:
        raise ChemError(f"预测失败：{exc}") from exc

    frontend_task = next(
        (item for item in build_frontend_catalog() if item["key"] == task_key),
        None,
    )
    unit = frontend_task.get("unit") if frontend_task else None

    assistant_text = build_local_theory_analysis(task, direct_result, resolved_meta)
    status_note = "已使用本地机理分析。"
    online = False
    try:
        client = agent["create_client"]()
        analysis_messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT + "只基于已给出的工具结果分析，不要再次调用工具。",
            },
            {
                "role": "user",
                "content": (
                    f"{build_theory_prompt(task_key, analysis_goal)}\n"
                    f"数据集单位元数据：{unit or task['unit_hint']}。"
                    "预测值必须严格按该单位解释，不得自行换算或猜测其他单位。"
                    "若性质名称包含 Log，仅报告模型的对数输出；除非元数据明确给出对数底和反算定义，"
                    "否则禁止进行指数反算。\n"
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
            online = True
    except Exception as exc:
        status_note = f"在线解释不可用，已切换到本地分析。原因：{exc}"

    resolved_view = [
        {"input": item["input"], "smiles": item["smiles"], "source": item["source"]}
        for group in resolved_meta
        for item in group
    ]

    component_group_schemas = frontend_task.get("componentGroups", []) if frontend_task else []
    resolved_group_view = []
    for group_index, group in enumerate(resolved_meta):
        schema = component_group_schemas[group_index] if group_index < len(component_group_schemas) else {}
        fractions = fraction_groups[group_index] if group_index < len(fraction_groups) else []
        resolved_group_view.append(
            {
                "key": schema.get("key", f"group_{group_index + 1}"),
                "label": schema.get("label", f"组分组 {group_index + 1}"),
                "components": [
                    {
                        "input": item["input"],
                        "smiles": item["smiles"],
                        "source": item["source"],
                        "fraction": fractions[item_index] if item_index < len(fractions) else None,
                    }
                    for item_index, item in enumerate(group)
                ],
            }
        )

    prediction_value = direct_result.get("prediction")
    # Only surface optional fields that the tool actually returned — never fabricate.
    result: dict[str, Any] = {
        "prediction": _prediction_to_text(prediction_value),
        "prediction_raw": prediction_value if isinstance(prediction_value, (int, float)) else None,
        "task_key": task_key,
        "category": frontend_task.get("category", "density") if frontend_task else "density",
        "value_scale": "log" if "log" in str(task["property"]).casefold() else "linear",
        "property": task["property"],
        "dataset": task["dataset"],
        "label": task["label"],
        "unit_hint": unit or task["unit_hint"],
        "unit": unit,
        "model": task["label"],
        "checkpoint": checkpoint_path,
        "analysis": assistant_text,
        "status": status_note,
        "online": online,
        "resolved": resolved_view,
        "resolved_groups": resolved_group_view,
        "compute_time": inference_time,
        "total_time": time.perf_counter() - started_at,
        "metrics": frontend_task.get("metrics", {}) if frontend_task else {},
        "featurization": direct_result.get("featurization"),
        "device": direct_result.get("device"),
        "fraction_groups": direct_result.get("fraction_groups", []),
        "context_columns": direct_result.get("context_columns", []),
        "context_values": direct_result.get("context_values", []),
        "context_schema": frontend_task.get("contexts", []) if frontend_task else [],
        "component_sources": direct_result.get("component_sources", []),
        "contains_out_of_dataset_molecules": direct_result.get(
            "contains_out_of_dataset_molecules", False
        ),
        "out_of_dataset_smiles": direct_result.get("out_of_dataset_smiles", []),
    }
    for optional_key in ("confidence", "compute_time", "feature_importance", "unit"):
        if optional_key in direct_result and direct_result[optional_key] is not None:
            result[optional_key] = direct_result[optional_key]
    return result
