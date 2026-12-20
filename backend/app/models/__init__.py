"""Import every model here so Alembic can see it."""

from app.models.base import Base
from app.models.identity import Role, RoleCode

__all__ = ["Base", "Role", "RoleCode"]
