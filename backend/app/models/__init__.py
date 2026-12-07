"""ORM models. Importing this package registers every table on `Base.metadata`.

Tables are added in Milestone 2 (docs/ARCHITECTURE.md §3).
"""

from app.db.base import Base

__all__ = ["Base"]
