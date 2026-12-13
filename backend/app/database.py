"""SQLite bağlantı ve transaction yönetimi.

- Her bağlantıda PRAGMA foreign_keys=ON çalıştırılır (SQLite'ta varsayılan kapalıdır).
- Bağlantılar sürücü düzeyinde autocommit modundadır; çok adımlı işlemler açıkça
  `transaction()` içinde yapılır. Böylece hangi işlemlerin atomik olduğu kodda görünür.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

BUSY_TIMEOUT_MS = 5000


def connect(database_path: Path) -> sqlite3.Connection:
    """Yeni bir bağlantı açar. Veritabanı klasörü yoksa oluşturur."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: FastAPI bir isteğin bağımlılığını ve uç fonksiyonunu farklı
    # iş parçacıklarında çalıştırabilir. Bağlantı yine de tek bir isteğe aittir ve sırayla kullanılır.
    conn = sqlite3.connect(database_path, autocommit=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    return conn


@contextmanager
def open_connection(database_path: Path) -> Iterator[sqlite3.Connection]:
    """Bağlantıyı açar ve blok bitince kapatır."""
    conn = connect(database_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection, *, read_only: bool = False) -> Iterator[sqlite3.Connection]:
    """Blok içindeki işlemleri tek transaction olarak çalıştırır.

    Hata olursa tüm değişiklikler geri alınır ve hata yeniden fırlatılır.
    Yazma işlemlerinde BEGIN IMMEDIATE, yazma kilidini en başta alır; eşzamanlı iki yazma işlemi
    birbirinin ara durumunu göremez. read_only=True, yazma kilidi almadan tutarlı bir okuma
    anlık görüntüsü sağlar (ör. birden çok etiketin aynı anda değerlendirilmesi).
    """
    conn.execute("BEGIN" if read_only else "BEGIN IMMEDIATE")
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
