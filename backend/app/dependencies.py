"""FastAPI bağımlılıkları."""

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends

from backend.app.config import Settings, get_settings
from backend.app.database import open_connection


def get_db(settings: Annotated[Settings, Depends(get_settings)]) -> Iterator[sqlite3.Connection]:
    """Her istek için ayrı bir veritabanı bağlantısı açar ve istek bitince kapatır."""
    with open_connection(settings.database_path) as conn:
        yield conn


DbConnection = Annotated[sqlite3.Connection, Depends(get_db)]
