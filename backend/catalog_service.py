"""Task, dataset, model and provider catalog use cases."""

from __future__ import annotations

from typing import Any

import core


def list_tasks() -> list[dict[str, Any]]:
    return [
        {
            "key": key,
            "label": task["label"],
            "dataset": task["dataset"],
            "property": task["property"],
            "summary": task["summary"],
            "unit_hint": task["unit_hint"],
            "examples": task.get("examples", {}),
        }
        for key, task in core.TASK_CATALOG.items()
    ]


def frontend_catalog() -> list[dict[str, Any]]:
    return core.build_frontend_catalog()


def refresh() -> dict[str, dict[str, Any]]:
    return core.refresh_catalog()


def dependency_status() -> dict[str, Any]:
    return core.dependency_status()


def demo(task_key: str) -> dict[str, str]:
    return core.fill_demo_inputs(task_key)


def dataset_assets() -> list[dict[str, Any]]:
    return core.build_data_asset_catalog()


def model_assets() -> list[dict[str, Any]]:
    return core.build_model_asset_catalog()


def analysis_providers() -> list[dict[str, Any]]:
    return core.build_analysis_provider_catalog()

