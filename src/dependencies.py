"""Central dependency injection module.

Re-exports dependencies from various domain modules for convenient importing.
"""

from src.database import get_db_session
from src.auth.dependencies import get_current_user

__all__ = [
    "get_db_session",
    "get_current_user",
]
