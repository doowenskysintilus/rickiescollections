"""WSGI entry point."""

from app.core.application import create_app

__all__ = ["create_app"]
