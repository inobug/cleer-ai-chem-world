"""Chem World Flask entry point.

The application wiring lives in :mod:`backend.app`; this file remains as the
stable command-line entry point used by ``run.sh`` and existing deployments.
"""

from __future__ import annotations

import os

from flask import Flask

import db
from backend.routes import register_routes


def create_app() -> Flask:
    app = Flask(__name__)
    app.secret_key = os.environ.get("CHEMWORLD_SECRET", "chem-world-local-session")
    register_routes(app)

    @app.before_request
    def initialize_database() -> None:
        # Schema creation is guarded and cheap after the first successful call.
        # Keeping it here makes every API entry point safe after a fresh deploy.
        try:
            db.ensure_schema()
        except db.DatabaseError:
            # Individual routes preserve the existing degraded behavior when
            # MySQL is unavailable; prediction itself can still be inspected.
            app.logger.debug("Database schema unavailable", exc_info=True)

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=bool(os.environ.get("FLASK_DEBUG")))
