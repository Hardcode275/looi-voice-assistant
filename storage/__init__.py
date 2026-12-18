"""Almacenamiento persistente por usuario (SQLite)."""

from .db import ALLOWED_VOICES, UserRecord, UserStore

__all__ = ["ALLOWED_VOICES", "UserRecord", "UserStore"]
