"""Thin HTTP adapters for orchestrator and dependency health checks."""

from dataclasses import asdict

from flask import Blueprint, Response, current_app, jsonify

from app.core.container import Container

health_blueprint = Blueprint("health", __name__, url_prefix="/health")


@health_blueprint.get("/live")
def liveness() -> tuple[Response, int]:
    """Confirm that the process can serve HTTP; never check dependencies here."""

    return jsonify({"status": "alive"}), 200


@health_blueprint.get("/ready")
def readiness() -> tuple[Response, int]:
    container: Container = current_app.extensions["container"]
    report = container.health_service.readiness()
    return jsonify(asdict(report)), 200 if report.is_ready else 503
