import oracledb
import weakref
import threading

# ================= ORACLE CLIENT =================
oracledb.init_oracle_client(
    lib_dir=r"C:\instantclient_23_4"
)

ORACLE_PROD_CONFIG = {
    "user": "MDARAJATUNMUDZAKIR",
    "password": "Januari@2026",
    "dsn": """
        (DESCRIPTION=
      (LOAD_BALANCE=yes)
      (ADDRESS_LIST=
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.10)(PORT=1521))
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.11)(PORT=1521))
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.12)(PORT=1521))
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.13)(PORT=1521))
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.14)(PORT=1521))
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.15)(PORT=1521))
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.16)(PORT=1521))
        (ADDRESS=(PROTOCOL=TCP)(HOST=10.14.158.17)(PORT=1521))
      )
      (CONNECT_DATA=
        (SERVER=dedicated)
        (SERVICE_NAME=AP2T)
    )
  )
    """,
}

ORACLE_STAGING_CONFIG = {
    "user": "OPHARAPP",
    "password": "300km/jam",
    "dsn": """
      (DESCRIPTION=
        (ADDRESS=
          (PROTOCOL=TCP)
          (HOST=10.14.158.145)
          (PORT=1521)
        )
        (CONNECT_DATA=
          (SERVER=dedicated)
          (SERVICE_NAME=ap2ttrain.localdomain)
        )
      )
    """,
}

_OPEN_CONNECTIONS = weakref.WeakSet()
_OPEN_CONNECTIONS_LOCK = threading.Lock()


def close_all_oracle_connections():
    # Paksa tutup semua koneksi Oracle yang masih terbuka pada request berjalan.
    with _OPEN_CONNECTIONS_LOCK:
        connections = list(_OPEN_CONNECTIONS)
    for conn in connections:
        try:
            conn.close()
        except BaseException:
            pass

def get_connection():
    return get_oracle_prod_conn()


def get_oracle_prod_conn():
    conn = oracledb.connect(**ORACLE_PROD_CONFIG)
    return _AutoClosingConnection(conn)


def get_oracle_staging_conn():
    conn = oracledb.connect(**ORACLE_STAGING_CONFIG)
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
        except BaseException:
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
        except BaseException:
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
