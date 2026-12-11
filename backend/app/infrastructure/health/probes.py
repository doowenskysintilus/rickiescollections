"""Infrastructure adapters for database and cache readiness."""

import structlog
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.application.dto.health import ComponentHealth
from app.core.database.database import Database

logger = structlog.get_logger(__name__)


class DatabaseReadinessProbe:
    def __init__(self, database: Database) -> None:
        self._database = database

    def check(self) -> ComponentHealth:
        try:
            self._database.ping()
        except SQLAlchemyError as exc:
            logger.warning("database_readiness_failed", error_type=type(exc).__name__)
            return ComponentHealth(name="database", healthy=False)
        return ComponentHealth(name="database", healthy=True)


class RedisReadinessProbe:
    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    def check(self) -> ComponentHealth:
        try:
            self._redis.ping()
        except RedisError as exc:
            logger.warning("redis_readiness_failed", error_type=type(exc).__name__)
            return ComponentHealth(name="redis", healthy=False)
        return ComponentHealth(name="redis", healthy=True)
