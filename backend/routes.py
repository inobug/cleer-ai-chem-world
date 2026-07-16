from __future__ import annotations

import secrets
from datetime import datetime

from flask import jsonify, render_template, request, session

import core
import db

from . import chat_service


def _session_id() -> str:
    sid = session.get("sid")
    if not sid:
        sid = secrets.token_hex(8)
        session["sid"] = sid
    return sid


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def register_routes(app) -> None:
    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/tasks")
    def api_tasks():
        tasks = []
        for key, task in core.TASK_CATALOG.items():
            tasks.append(
                {
                    "key": key,
                    "label": task["label"],
                    "dataset": task["dataset"],
                    "property": task["property"],
                    "summary": task["summary"],
                    "unit_hint": task["unit_hint"],
                    "examples": task.get("examples", {}),
                }
            )
        return jsonify(
            {
                "tasks": tasks,
                "default": core.DEFAULT_TASK_KEY,
                "checkpoints": core.discover_checkpoint_options(),
                "status": core.dependency_status(),
            }
        )

    @app.route("/api/catalog")
    def api_catalog():
        try:
            tasks = core.build_frontend_catalog()
        except core.ChemError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 500
        return jsonify({"tasks": tasks, "default": core.DEFAULT_TASK_KEY})

    @app.route("/api/assets/datasets")
    def api_dataset_assets():
        try:
            return jsonify({"items": core.build_data_asset_catalog()})
        except core.ChemError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 500

    @app.route("/api/assets/models")
    def api_model_assets():
        try:
            return jsonify({"items": core.build_model_asset_catalog()})
        except core.ChemError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 500

    @app.route("/api/assets/providers")
    def api_provider_assets():
        return jsonify({"items": core.build_analysis_provider_catalog()})

    @app.route("/api/refresh", methods=["POST"])
    def api_refresh():
        core.refresh_catalog()
        return api_tasks()

    @app.route("/api/demo/<task_key>")
    def api_demo(task_key: str):
        if task_key not in core.TASK_CATALOG:
            return jsonify({"error": "未知任务"}), 400
        return jsonify(core.fill_demo_inputs(task_key))

    @app.route("/api/predict", methods=["POST"])
    def api_predict():
        payload = request.get_json(silent=True) or {}
        task_run_id = None
        frontend_task = next(
            (item for item in core.build_frontend_catalog() if item["key"] == payload.get("task_key")),
            None,
        )
        if frontend_task:
            try:
                task_run_id = db.create_task_run(payload, frontend_task)
            except db.DatabaseError as exc:
                app.logger.warning("Task persistence unavailable: %s", exc)
        try:
            result = core.run_prediction(
                task_key=payload.get("task_key", ""),
                components_text=payload.get("components", ""),
                fractions_text=payload.get("fractions", ""),
                context_text=payload.get("context", ""),
                analysis_goal=payload.get("analysis_goal", ""),
            )
        except core.ChemError as exc:
            if task_run_id:
                try:
                    db.fail_task_run(task_run_id, str(exc))
                except db.DatabaseError:
                    app.logger.exception("Failed to persist task failure")
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 400
        sid = _session_id()
        scope = chat_service.normalize_scope(
            payload.get("assistant_scope") or f"workbench:{task_run_id or payload.get('task_key', 'draft')}"
        )
        try:
            chat_service.append_prediction(sid, scope, result, payload.get("analysis_goal", ""))
        except db.DatabaseError:
            app.logger.exception("Failed to persist prediction chat context")
        result["timestamp"] = _now()
        result["task_run_id"] = task_run_id
        result["assistant_scope"] = scope
        if task_run_id:
            try:
                db.complete_task_run(task_run_id, result)
            except db.DatabaseError:
                app.logger.exception("Failed to persist completed task")
        return jsonify(result)

    @app.route("/api/predict/sweep", methods=["POST"])
    def api_predict_sweep():
        payload = request.get_json(silent=True) or {}
        try:
            result = core.run_prediction_sweep(
                task_key=payload.get("task_key", ""),
                components_text=payload.get("components", ""),
                fractions_text=payload.get("fractions", ""),
                context_text=payload.get("context", ""),
            )
        except core.ChemError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 400
        task_run_id = payload.get("task_run_id")
        if task_run_id:
            try:
                db.save_task_sweep(task_run_id, result)
            except db.DatabaseError:
                app.logger.exception("Failed to persist task sweep")
        return jsonify(result)

    @app.route("/api/task-runs")
    def api_task_runs():
        try:
            items = db.list_task_runs(
                status=request.args.get("status") or None,
                category=request.args.get("category") or None,
                search=request.args.get("search") or None,
                archived=request.args.get("archived", "false").lower() == "true",
                limit=int(request.args.get("limit", "100")),
            )
            return jsonify({"items": items, "stats": db.task_stats()})
        except (db.DatabaseError, ValueError) as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 503

    @app.route("/api/task-runs/<public_id>")
    def api_task_run_detail(public_id: str):
        try:
            item = db.get_task_run(public_id)
        except db.DatabaseError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 503
        if not item:
            return jsonify({"error": "任务不存在"}), 404
        return jsonify(item)

    @app.route("/api/task-runs/<public_id>/archive", methods=["POST"])
    def api_task_run_archive(public_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            updated = db.archive_task_run(public_id, bool(payload.get("archived", True)))
        except db.DatabaseError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 503
        if not updated:
            return jsonify({"error": "任务不存在"}), 404
        return jsonify({"ok": True})

    @app.route("/api/chat", methods=["POST"])
    def api_chat():
        payload = request.get_json(silent=True) or {}
        sid = _session_id()
        scope = chat_service.normalize_scope(payload.get("scope"))
        try:
            output = chat_service.run_turn(
                sid,
                scope,
                payload.get("message", ""),
                str(payload.get("context") or ""),
            )
            return jsonify({"assistant": output["assistant"], "online": output.get("online", False)})
        except db.DatabaseError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 503

    @app.route("/api/chat/history")
    def api_chat_history():
        scope = chat_service.normalize_scope(request.args.get("scope"))
        context = str(request.args.get("context") or "")
        try:
            messages = chat_service.load_scope(_session_id(), scope, context)
            return jsonify(
                {
                    "scope": scope,
                    "messages": [item for item in messages if item.get("role") in {"user", "assistant"}],
                }
            )
        except db.DatabaseError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 503

    @app.route("/api/chat/reset", methods=["POST"])
    def api_chat_reset():
        payload = request.get_json(silent=True) or {}
        try:
            chat_service.reset_scope(_session_id(), chat_service.normalize_scope(payload.get("scope")))
            return jsonify({"ok": True})
        except db.DatabaseError as exc:
            return jsonify({"error": str(exc), "kind": type(exc).__name__}), 503
