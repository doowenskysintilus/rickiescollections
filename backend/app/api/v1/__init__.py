"""Version 1 public API composition."""

from flask import Blueprint

from app.api.v1.admin import admin_blueprint
from app.api.v1.admin_users import admin_users_blueprint
from app.api.v1.auth import auth_blueprint
from app.api.v1.bundles import bundles_blueprint
from app.api.v1.catalog import catalog_blueprint
from app.api.v1.checkout import checkout_blueprint
from app.api.v1.collections import collections_blueprint
from app.api.v1.health import health_blueprint
from app.api.v1.internal import internal_blueprint
from app.api.v1.media import media_blueprint
from app.api.v1.openapi import openapi_blueprint
from app.api.v1.sellers import sellers_blueprint
from app.api.v1.shop import shop_blueprint
from app.api.v1.supplier_ops import supplier_ops_blueprint


def create_api_blueprint() -> Blueprint:
    blueprint = Blueprint("api_v1", __name__)
    for child in (
        health_blueprint,
        openapi_blueprint,
        auth_blueprint,
        catalog_blueprint,
        bundles_blueprint,
        collections_blueprint,
        admin_blueprint,
        admin_users_blueprint,
        shop_blueprint,
        sellers_blueprint,
        supplier_ops_blueprint,
        media_blueprint,
        checkout_blueprint,
        internal_blueprint,
    ):
        blueprint.register_blueprint(child)
    return blueprint
