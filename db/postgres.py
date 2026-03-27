import psycopg2
import weakref
import threading
from psycopg2.extras import RealDictCursor

PG_PROD_CONFIG = {
    "host": "10.99.20.11",
    "port": 5488,
    "dbname": "ap2t_db",
    "user": "dev_ap2t",
    "password": "welcome1",
}

PG_STAGING_CONFIG = {
    "host": "10.99.20.68",
    "port": 5432,
    "dbname": "ap2t_db",
    "user": "dev_ap2t",
    "password": "welcome1",
}

_OPEN_CONNECTIONS = weakref.WeakSet()
_OPEN_CONNECTIONS_LOCK = threading.Lock()


def close_all_pg_connections():
    # Paksa tutup semua koneksi PostgreSQL yang masih terbuka pada request berjalan.
    with _OPEN_CONNECTIONS_LOCK:
        connections = list(_OPEN_CONNECTIONS)
    for conn in connections:
        try:
            conn.close()
        except Exception:
            pass


def get_pg_connection():
    conn = psycopg2.connect(
        host="10.1.50.15",
        port=5432,
        database="postgres",
        user="muhammad_darajatun",
        password="K3capm4nis!",
        cursor_factory=RealDictCursor
    )
    return _AutoClosingConnection(conn)


def get_pg_conn():
    return get_pg_prod_conn()


def get_pg_prod_conn():
    conn = psycopg2.connect(
        **PG_PROD_CONFIG
    )
    return _AutoClosingConnection(conn)


def get_pg_staging_conn():
    conn = psycopg2.connect(
        **PG_STAGING_CONFIG
    )
    return _AutoClosingConnection(conn)


class _AutoClosingConnection:
    def __init__(self, conn):
        self._conn = conn
        self._closed = False
        self._finalizer = weakref.finalize(self, self._safe_close, conn)
        with _OPEN_CONNECTIONS_LOCK:
            _OPEN_CONNECTIONS.add(self)

    @staticmethod
    def _safe_close(conn):
        try:
            conn.close()
        except Exception:
            pass

    def cursor(self, *args, **kwargs):
        return _AutoClosingCursor(self._conn.cursor(*args, **kwargs))

    def close(self):
        if not self._closed:
            self._closed = True
            self._finalizer()
            with _OPEN_CONNECTIONS_LOCK:
                _OPEN_CONNECTIONS.discard(self)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False

    def __getattr__(self, item):
        return getattr(self._conn, item)


class _AutoClosingCursor:
    def __init__(self, cursor):
        self._cursor = cursor
        self._closed = False
        self._finalizer = weakref.finalize(self, self._safe_close, cursor)

    @staticmethod
    def _safe_close(cursor):
        try:
            cursor.close()
        except Exception:
            pass

    def close(self):
        if not self._closed:
            self._closed = True
            self._finalizer()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False

    def __getattr__(self, item):
        return getattr(self._cursor, item)
