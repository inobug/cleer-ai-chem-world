"""Prediction use cases exposed to HTTP handlers."""

from __future__ import annotations

from typing import Any

import core


def predict(
    *,
    task_key: str,
    components: str,
    fractions: str,
    context: str,
    analysis_goal: str,
) -> dict[str, Any]:
    return core.run_prediction(
        task_key=task_key,
        components_text=components,
        fractions_text=fractions,
        context_text=context,
        analysis_goal=analysis_goal,
    )


def sweep(*, task_key: str, components: str, fractions: str, context: str) -> dict[str, Any]:
    return core.run_prediction_sweep(
        task_key=task_key,
        components_text=components,
        fractions_text=fractions,
        context_text=context,
    )

