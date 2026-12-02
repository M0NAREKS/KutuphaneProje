"""FastAPI bağımlılıkları."""

import sqlite3
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated

from fastapi import Depends

from backend.app.config import Settings, get_settings
from backend.app.database import open_connection
from backend.app.time_utils import utc_now


def get_db(settings: Annotated[Settings, Depends(get_settings)]) -> Iterator[sqlite3.Connection]:
    """Her istek için ayrı bir veritabanı bağlantısı açar ve istek bitince kapatır."""
    with open_connection(settings.database_path) as conn:
        yield conn


def get_now() -> datetime:
    """İsteğin işlendiği andaki sunucu saati (UTC). Testlerde sabit bir saatle değiştirilir."""
    return utc_now()


DbConnection = Annotated[sqlite3.Connection, Depends(get_db)]
Now = Annotated[datetime, Depends(get_now)]
AppSettings = Annotated[Settings, Depends(get_settings)]
