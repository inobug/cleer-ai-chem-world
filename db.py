from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime
from typing import Any

import pymysql
from pymysql.cursors import DictCursor


class DatabaseError(RuntimeError):
    pass


_SCHEMA_LOCK = threading.Lock()
_SCHEMA_READY = False


def _connection():
    try:
        return pymysql.connect(
            host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
            port=int(os.environ.get("MYSQL_PORT", "3307")),
            user=os.environ.get("MYSQL_USER", "cleer_app"),
            password=os.environ.get("MYSQL_PASSWORD", "cleer_dev"),
            database=os.environ.get("MYSQL_DATABASE", "cleer_property"),
            charset="utf8mb4",
            cursorclass=DictCursor,
            autocommit=False,
            connect_timeout=5,
            read_timeout=15,
            write_timeout=15,
        )
    except Exception as exc:
        raise DatabaseError(f"无法连接任务数据库：{exc}") from exc


def ensure_schema() -> None:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    with _SCHEMA_LOCK:
        if _SCHEMA_READY:
            return
        sql = """
        CREATE TABLE IF NOT EXISTS prediction_task_runs (
          id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
          public_id CHAR(36) NOT NULL,
          name VARCHAR(255) NOT NULL,
          task_key VARCHAR(160) NOT NULL,
          category VARCHAR(40) NOT NULL,
          task_label VARCHAR(255) NOT NULL,
          dataset_name VARCHAR(160) NOT NULL,
          property_name VARCHAR(160) NOT NULL,
          status VARCHAR(24) NOT NULL,
          request_json JSON NOT NULL,
          result_json JSON NULL,
          sweep_json JSON NULL,
          prediction_value DOUBLE NULL,
          prediction_text VARCHAR(120) NULL,
          unit_text VARCHAR(120) NULL,
          model_online BOOLEAN NULL,
          error_message TEXT NULL,
          is_archived BOOLEAN NOT NULL DEFAULT FALSE,
          started_at DATETIME(6) NULL,
          completed_at DATETIME(6) NULL,
          created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
          updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
          PRIMARY KEY (id),
          UNIQUE KEY uq_prediction_task_runs_public_id (public_id),
          KEY idx_prediction_task_runs_created_at (created_at),
          KEY idx_prediction_task_runs_status (status),
          KEY idx_prediction_task_runs_category (category),
          KEY idx_prediction_task_runs_archived (is_archived)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
        """
        chat_sql = """
        CREATE TABLE IF NOT EXISTS chat_messages (
          id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
          session_id VARCHAR(64) NOT NULL,
          scope VARCHAR(180) NOT NULL,
          role VARCHAR(16) NOT NULL,
          content MEDIUMTEXT NOT NULL,
          created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
          PRIMARY KEY (id),
          KEY idx_chat_messages_scope (session_id, scope, id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
        """
        connection = _connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql)
                cursor.execute(chat_sql)
            connection.commit()
            _SCHEMA_READY = True
        except Exception as exc:
            connection.rollback()
            raise DatabaseError(f"初始化任务表失败：{exc}") from exc
        finally:
            connection.close()


def _json_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _decode_row(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    decoded = dict(row)
    for key in ("request_json", "result_json", "sweep_json"):
        if key in decoded:
            value = decoded.pop(key)
            decoded[key.replace("_json", "")] = json.loads(value) if isinstance(value, str) else value
    for key, value in list(decoded.items()):
        if isinstance(value, datetime):
            decoded[key] = value.isoformat(timespec="seconds")
    decoded["is_archived"] = bool(decoded.get("is_archived"))
    if decoded.get("model_online") is not None:
        decoded["model_online"] = bool(decoded["model_online"])
    return decoded


def create_task_run(payload: dict[str, Any], task: dict[str, Any]) -> str:
    ensure_schema()
    public_id = str(uuid.uuid4())
    name = f"{task['label']} · {datetime.now().strftime('%m-%d %H:%M')}"
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO prediction_task_runs (
                  public_id, name, task_key, category, task_label, dataset_name,
                  property_name, status, request_json, started_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'running', %s, NOW(6))
                """,
                (
                    public_id,
                    name,
                    task["key"],
                    task["category"],
                    task["label"],
                    task["dataset"],
                    task["property"],
                    _json_dump(payload),
                ),
            )
        connection.commit()
        return public_id
    except Exception as exc:
        connection.rollback()
        raise DatabaseError(f"创建任务记录失败：{exc}") from exc
    finally:
        connection.close()


def complete_task_run(public_id: str, result: dict[str, Any]) -> None:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE prediction_task_runs
                SET status = 'completed', result_json = %s, prediction_value = %s,
                    prediction_text = %s, unit_text = %s, model_online = %s,
                    error_message = NULL, completed_at = NOW(6)
                WHERE public_id = %s
                """,
                (
                    _json_dump(result),
                    result.get("prediction_raw"),
                    result.get("prediction"),
                    result.get("unit") or result.get("unit_hint"),
                    result.get("online"),
                    public_id,
                ),
            )
        connection.commit()
    except Exception as exc:
        connection.rollback()
        raise DatabaseError(f"保存预测结果失败：{exc}") from exc
    finally:
        connection.close()


def fail_task_run(public_id: str, error_message: str) -> None:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE prediction_task_runs
                SET status = 'failed', error_message = %s, completed_at = NOW(6)
                WHERE public_id = %s
                """,
                (error_message, public_id),
            )
        connection.commit()
    except Exception as exc:
        connection.rollback()
        raise DatabaseError(f"保存失败状态失败：{exc}") from exc
    finally:
        connection.close()


def save_task_sweep(public_id: str, sweep: dict[str, Any]) -> None:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE prediction_task_runs SET sweep_json = %s WHERE public_id = %s",
                (_json_dump(sweep), public_id),
            )
        connection.commit()
    except Exception as exc:
        connection.rollback()
        raise DatabaseError(f"保存趋势结果失败：{exc}") from exc
    finally:
        connection.close()


def list_task_runs(
    *,
    status: str | None = None,
    category: str | None = None,
    search: str | None = None,
    archived: bool = False,
    limit: int = 100,
) -> list[dict[str, Any]]:
    ensure_schema()
    clauses = ["is_archived = %s"]
    parameters: list[Any] = [archived]
    if status:
        clauses.append("status = %s")
        parameters.append(status)
    if category:
        clauses.append("category = %s")
        parameters.append(category)
    if search:
        clauses.append("(name LIKE %s OR task_label LIKE %s OR dataset_name LIKE %s)")
        pattern = f"%{search}%"
        parameters.extend([pattern, pattern, pattern])
    parameters.append(max(1, min(limit, 500)))
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT public_id, name, task_key, category, task_label, dataset_name,
                       property_name, status, prediction_value, prediction_text, unit_text,
                       model_online, error_message, is_archived, started_at, completed_at,
                       created_at, updated_at
                FROM prediction_task_runs
                WHERE {' AND '.join(clauses)}
                ORDER BY created_at DESC
                LIMIT %s
                """,
                parameters,
            )
            return [_decode_row(row) for row in cursor.fetchall()]
    except Exception as exc:
        raise DatabaseError(f"读取任务列表失败：{exc}") from exc
    finally:
        connection.close()


def get_task_run(public_id: str) -> dict[str, Any] | None:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM prediction_task_runs WHERE public_id = %s", (public_id,))
            return _decode_row(cursor.fetchone())
    except Exception as exc:
        raise DatabaseError(f"读取任务详情失败：{exc}") from exc
    finally:
        connection.close()


def archive_task_run(public_id: str, archived: bool = True) -> bool:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            affected = cursor.execute(
                "UPDATE prediction_task_runs SET is_archived = %s WHERE public_id = %s",
                (archived, public_id),
            )
        connection.commit()
        return bool(affected)
    except Exception as exc:
        connection.rollback()
        raise DatabaseError(f"更新任务归档状态失败：{exc}") from exc
    finally:
        connection.close()


def task_stats() -> dict[str, int]:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                  COUNT(*) AS total,
                  SUM(status = 'completed') AS completed,
                  SUM(status = 'running') AS running,
                  SUM(status = 'failed') AS failed,
                  SUM(created_at >= CURRENT_DATE()) AS today
                FROM prediction_task_runs
                WHERE is_archived = FALSE
                """
            )
            row = cursor.fetchone() or {}
            return {key: int(row.get(key) or 0) for key in ("total", "completed", "running", "failed", "today")}
    except Exception as exc:
        raise DatabaseError(f"读取任务统计失败：{exc}") from exc
    finally:
        connection.close()


def load_chat_messages(session_id: str, scope: str) -> list[dict[str, str]]:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT role, content
                FROM chat_messages
                WHERE session_id = %s AND scope = %s
                ORDER BY id ASC
                """,
                (session_id, scope),
            )
            return [
                {"role": str(row["role"]), "content": str(row["content"])}
                for row in cursor.fetchall()
            ]
    except Exception as exc:
        raise DatabaseError(f"读取聊天记录失败：{exc}") from exc
    finally:
        connection.close()


def append_chat_messages(session_id: str, scope: str, messages: list[dict[str, Any]]) -> None:
    if not messages:
        return
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO chat_messages (session_id, scope, role, content)
                VALUES (%s, %s, %s, %s)
                """,
                [
                    (session_id, scope, str(item.get("role", "assistant")), str(item.get("content", "")))
                    for item in messages
                    if item.get("content") is not None
                ],
            )
        connection.commit()
    except Exception as exc:
        connection.rollback()
        raise DatabaseError(f"保存聊天记录失败：{exc}") from exc
    finally:
        connection.close()


def reset_chat_messages(session_id: str, scope: str) -> None:
    ensure_schema()
    connection = _connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM chat_messages WHERE session_id = %s AND scope = %s",
                (session_id, scope),
            )
        connection.commit()
    except Exception as exc:
        connection.rollback()
        raise DatabaseError(f"清空聊天记录失败：{exc}") from exc
    finally:
        connection.close()
