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
from typing import Any

# --------------------------------------------------------------------------- #
# Task catalog (mirrors app.py)                                                #
# --------------------------------------------------------------------------- #
from backend.runtime import (
    CHEMIXHUB_ROOT as _RUNTIME_CHEMIXHUB_ROOT,
    CONFIG_DIR as _RUNTIME_CONFIG_DIR,
    DEFAULT_MODEL as _RUNTIME_DEFAULT_MODEL,
    OUTPUTS_DIR as _RUNTIME_OUTPUTS_DIR,
    PROPERTY_PROFILES as _RUNTIME_PROPERTY_PROFILES,
    SYSTEM_PROMPT as _RUNTIME_SYSTEM_PROMPT,
    ChemError as _RuntimeChemError,
    DependencyError as _RuntimeDependencyError,
    create_initial_messages as _runtime_create_initial_messages,
    ensure_runtime_paths as _ensure_runtime_paths,
    load_agent as _runtime_load_agent,
    load_omegaconf as _runtime_load_omegaconf,
    load_resolver as _runtime_load_resolver,
)

CHEMIXHUB_ROOT = _RUNTIME_CHEMIXHUB_ROOT
CONFIG_DIR = _RUNTIME_CONFIG_DIR
OUTPUTS_DIR = _RUNTIME_OUTPUTS_DIR
DEFAULT_MODEL = _RUNTIME_DEFAULT_MODEL
PROPERTY_PROFILES = _RUNTIME_PROPERTY_PROFILES
SYSTEM_PROMPT = _RUNTIME_SYSTEM_PROMPT
ChemError = _RuntimeChemError
DependencyError = _RuntimeDependencyError
_load_agent = _runtime_load_agent
_load_omegaconf = _runtime_load_omegaconf
_load_resolver = _runtime_load_resolver


def create_initial_messages(system_prompt: str = SYSTEM_PROMPT) -> list[dict[str, Any]]:
    return _runtime_create_initial_messages(system_prompt)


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


from backend.analysis_service import (  # noqa: E402
    build_local_chat_response as _service_build_local_chat_response,
    build_local_theory_analysis as _service_build_local_theory_analysis,
    build_theory_prompt as _service_build_theory_prompt,
    run_chat as _service_run_chat,
)

build_local_chat_response = _service_build_local_chat_response
build_local_theory_analysis = _service_build_local_theory_analysis


def build_theory_prompt(task_key: str, analysis_goal: str) -> str:
    return _service_build_theory_prompt(task_key, analysis_goal, TASK_CATALOG)


run_chat = _service_run_chat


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
