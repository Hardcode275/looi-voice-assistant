"""Base de datos dual (SQLite local y PostgreSQL/Neon en nube) para usuarios, sesiones y métricas."""

import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sqlite3
import threading
from typing import Any, Mapping, Optional
import wave  # noqa: F401 (compat)

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
ALLOWED_VOICES = ("Orus", "Kore", "Charon", "Zephyr", "Nova")
DEFAULT_FACE_COLOR = "#00e5ff"
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
DEFAULT_FACE_HAT = "cap"
ALLOWED_HATS = (
    "none",
    "cap",
    "tophat",
    "beanie",
    "crown",
    "wizard",
    "cowboy",
    "beret",
    "party",
)
DEFAULT_FACE_MUSTACHE = "none"
ALLOWED_MUSTACHES = (
    "none",
    "handlebar",
    "classic",
    "walrus",
    "pencil",
    "imperial",
    "dali",
    "viking",
    "cat",
)
DEFAULT_FACE_VISOR = "solid"
ALLOWED_VISORS = (
    "solid",
    "none",
)


def normalize_coord(value: Any, min_val: float, max_val: float) -> Optional[float]:
    """Valida y normaliza una coordenada geográfica (latitud o longitud)."""
    if value is None or value == "":
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if num != num or num < min_val or num > max_val:
        return None
    return round(num, 5)


def normalize_face_color(value: Optional[str], fallback: str = DEFAULT_FACE_COLOR) -> str:
    """Valida y normaliza un color hexadecimal #rrggbb en minúsculas."""
    if not value:
        return fallback
    cleaned = str(value).strip().lower()
    if HEX_COLOR_RE.match(cleaned):
        return cleaned
    return fallback


def normalize_face_hat(value: Optional[str], fallback: str = DEFAULT_FACE_HAT) -> str:
    """Valida y normaliza el estilo de sombrero de Chuzy."""
    if not value:
        return fallback
    cleaned = str(value).strip().lower()
    if cleaned in ALLOWED_HATS:
        return cleaned
    return fallback


def normalize_face_mustache(value: Optional[str], fallback: str = DEFAULT_FACE_MUSTACHE) -> str:
    """Valida y normaliza el estilo de bigote de Chuzy."""
    if not value:
        return fallback
    cleaned = str(value).strip().lower()
    if cleaned in ALLOWED_MUSTACHES:
        return cleaned
    return fallback


def normalize_face_visor(value: Optional[str], fallback: str = DEFAULT_FACE_VISOR) -> str:
    """Valida y normaliza la línea orbital del óvalo de Chuzy."""
    if not value:
        return fallback
    cleaned = str(value).strip().lower()
    if cleaned in ALLOWED_VISORS:
        return cleaned
    return fallback


@dataclass(frozen=True)
class UserRecord:
    """Representa la cuenta y preferencias guardadas de un usuario."""

    id: int
    username: str
    display_name: str
    tts_voice: str
    custom_notes: str
    email: str = ""
    avatar_url: str = ""
    auth_provider: str = "local"
    face_color: str = DEFAULT_FACE_COLOR
    face_hat: str = DEFAULT_FACE_HAT
    face_mustache: str = DEFAULT_FACE_MUSTACHE
    face_visor: str = DEFAULT_FACE_VISOR
    location_name: str = ""
    location_lat: Optional[float] = None
    location_lon: Optional[float] = None

    def to_public_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "username": self.username,
            "display_name": self.display_name,
            "tts_voice": self.tts_voice,
            "custom_notes": self.custom_notes,
            "email": self.email,
            "avatar_url": self.avatar_url,
            "auth_provider": self.auth_provider,
            "face_color": self.face_color,
            "face_hat": self.face_hat,
            "face_mustache": self.face_mustache,
            "face_visor": self.face_visor,
            "location_name": self.location_name,
            "location_lat": self.location_lat,
            "location_lon": self.location_lon,
        }


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _today_str() -> str:
    return _utc_now().strftime("%Y-%m-%d")


def hash_session_token(token: str) -> str:
    """Calcula el hash SHA-256 de un token de sesión para no guardarlo en texto plano."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
    actual_salt = salt if salt is not None else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt, 200_000)
    return f"{actual_salt.hex()}:{digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return hmac.compare_digest(candidate, expected)


class UserStore:
    """Administra cuentas, sesiones HMAC, historial y uso diario/mensual en SQLite o PostgreSQL."""

    def __init__(
        self,
        db_path: str = "data/chuzy.db",
        default_voice: str = "Orus",
        session_secret: str = "",
        database_url: str = "",
    ) -> None:
        self.db_path = Path(db_path)
        self.database_url = database_url.strip()
        self.default_voice = default_voice if default_voice in ALLOWED_VOICES else "Orus"
        self._session_secret = (session_secret or secrets.token_urlsafe(32)).encode("utf-8")
        self._lock = threading.Lock()
        self.backend = "postgres" if self.database_url.startswith(("postgres://", "postgresql://")) else "sqlite"

        if self.backend == "postgres":
            if psycopg is None:
                raise RuntimeError(
                    "DATABASE_URL está configurada para PostgreSQL, pero falta 'psycopg[binary]'. "
                    "Instala requirements.txt."
                )
            self._conn = self._connect_postgres()
        else:
            self._conn = self._connect_sqlite()

        self._init_schema()

    def _connect_sqlite(self) -> sqlite3.Connection:
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        except OSError as exc:
            fallback_path = Path("data/chuzy.db")
            print(
                f"[DB] No se pudo abrir {self.db_path} ({exc}); usando {fallback_path}.",
                flush=True,
            )
            fallback_path.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = fallback_path
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _connect_postgres(self):
        return psycopg.connect(
            self.database_url,
            row_factory=dict_row,
            connect_timeout=8,
            autocommit=False,
        )

    def _ensure_pg_conn(self) -> None:
        if self.backend != "postgres":
            return
        if self._conn is None or getattr(self._conn, "closed", False):
            self._conn = self._connect_postgres()

    def _translate_sql(self, sql: str) -> str:
        if self.backend == "postgres":
            return sql.replace("?", "%s")
        return sql

    def _exec(
        self,
        sql: str,
        params: tuple[Any, ...] = (),
        *,
        fetch: Optional[str] = None,
        commit: bool = False,
    ) -> Any:
        """Ejecuta una consulta de forma uniforme en SQLite y PostgreSQL con reconexión Neon."""
        query = self._translate_sql(sql)
        attempts = 2 if self.backend == "postgres" else 1
        for attempt in range(attempts):
            try:
                if self.backend == "postgres":
                    self._ensure_pg_conn()
                    with self._conn.cursor() as cur:
                        cur.execute(query, params)
                        result = None
                        if fetch == "one":
                            result = cur.fetchone()
                        elif fetch == "all":
                            result = cur.fetchall()
                    if commit:
                        self._conn.commit()
                    return result
                else:
                    cur = self._conn.execute(query, params)
                    result = None
                    if fetch == "one":
                        result = cur.fetchone()
                    elif fetch == "all":
                        result = cur.fetchall()
                    if commit:
                        self._conn.commit()
                    return result
            except Exception as exc:
                if self.backend == "postgres" and attempt + 1 < attempts:
                    is_conn_err = isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError))
                    try:
                        self._conn.rollback()
                    except Exception:
                        pass
                    if is_conn_err or getattr(self._conn, "closed", False):
                        try:
                            self._conn.close()
                        except Exception:
                            pass
                        self._conn = self._connect_postgres()
                        continue
                if self.backend == "postgres":
                    try:
                        self._conn.rollback()
                    except Exception:
                        pass
                raise

    def _insert_returning_id(self, sql: str, params: tuple[Any, ...] = ()) -> int:
        if self.backend == "postgres":
            row = self._exec(f"{sql} RETURNING id", params, fetch="one", commit=True)
            return int(row["id"])
        cur = self._conn.execute(sql, params)
        self._conn.commit()
        return int(cur.lastrowid)

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    def _init_schema(self) -> None:
        with self._lock:
            if self.backend == "postgres":
                stmts = (
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        username TEXT NOT NULL UNIQUE,
                        display_name TEXT NOT NULL,
                        password_hash TEXT NOT NULL,
                        tts_voice TEXT NOT NULL DEFAULT 'Orus',
                        custom_notes TEXT NOT NULL DEFAULT '',
                        email TEXT NOT NULL DEFAULT '',
                        google_sub TEXT,
                        avatar_url TEXT NOT NULL DEFAULT '',
                        auth_provider TEXT NOT NULL DEFAULT 'local',
                        face_color TEXT NOT NULL DEFAULT '#00e5ff',
                        face_hat TEXT NOT NULL DEFAULT 'cap',
                        face_mustache TEXT NOT NULL DEFAULT 'none',
                        face_visor TEXT NOT NULL DEFAULT 'solid',
                        location_name TEXT NOT NULL DEFAULT '',
                        location_lat DOUBLE PRECISION,
                        location_lon DOUBLE PRECISION,
                        created_at TEXT NOT NULL
                    );
                    """,
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        token TEXT PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        created_at TEXT NOT NULL,
                        expires_at TEXT NOT NULL
                    );
                    """,
                    """
                    CREATE TABLE IF NOT EXISTS revoked_tokens (
                        token_hash TEXT PRIMARY KEY,
                        revoked_at TEXT NOT NULL
                    );
                    """,
                    """
                    CREATE TABLE IF NOT EXISTS messages (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        role TEXT NOT NULL CHECK (role IN ('user', 'model')),
                        content TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    """,
                    "CREATE INDEX IF NOT EXISTS idx_messages_user_id ON messages(user_id, id);",
                    """
                    CREATE TABLE IF NOT EXISTS usage_metrics (
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        date TEXT NOT NULL,
                        requests_count INTEGER NOT NULL DEFAULT 0,
                        free_local_requests INTEGER NOT NULL DEFAULT 0,
                        prompt_tokens INTEGER NOT NULL DEFAULT 0,
                        completion_tokens INTEGER NOT NULL DEFAULT 0,
                        tts_chars INTEGER NOT NULL DEFAULT 0,
                        PRIMARY KEY (user_id, date)
                    );
                    """,
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        title TEXT NOT NULL,
                        priority TEXT NOT NULL DEFAULT 'normal',
                        status TEXT NOT NULL DEFAULT 'pending',
                        due_at TEXT,
                        created_at TEXT NOT NULL,
                        completed_at TEXT
                    );
                    """,
                    "CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id, status, id);",
                    """
                    CREATE TABLE IF NOT EXISTS habits (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        name TEXT NOT NULL,
                        streak INTEGER NOT NULL DEFAULT 0,
                        last_done_date TEXT,
                        created_at TEXT NOT NULL
                    );
                    """,
                    "CREATE INDEX IF NOT EXISTS idx_habits_user ON habits(user_id, id);",
                    """
                    CREATE TABLE IF NOT EXISTS timers (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        label TEXT NOT NULL,
                        mode TEXT NOT NULL DEFAULT 'focus',
                        duration_seconds INTEGER NOT NULL,
                        ends_at TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'running',
                        created_at TEXT NOT NULL
                    );
                    """,
                    "CREATE INDEX IF NOT EXISTS idx_timers_user ON timers(user_id, status, ends_at);",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT NOT NULL DEFAULT '';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub TEXT;",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url TEXT NOT NULL DEFAULT '';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_provider TEXT NOT NULL DEFAULT 'local';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS face_color TEXT NOT NULL DEFAULT '#00e5ff';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS face_hat TEXT NOT NULL DEFAULT 'cap';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS face_mustache TEXT NOT NULL DEFAULT 'none';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS face_visor TEXT NOT NULL DEFAULT 'solid';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS location_name TEXT NOT NULL DEFAULT '';",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS location_lat DOUBLE PRECISION;",
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS location_lon DOUBLE PRECISION;",
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub ON users(google_sub) WHERE google_sub IS NOT NULL;",
                )
                ddl_script = "\n".join(stmts)
                for attempt in range(2):
                    try:
                        self._ensure_pg_conn()
                        with self._conn.cursor() as cur:
                            try:
                                cur.execute(ddl_script)
                            except Exception:
                                self._conn.rollback()
                                for stmt in stmts:
                                    cur.execute(stmt)
                        self._conn.commit()
                        break
                    except Exception:
                        if attempt == 0:
                            try:
                                self._conn.rollback()
                            except Exception:
                                pass
                            self._conn = self._connect_postgres()
                            continue
                        raise
            else:
                self._conn.execute("PRAGMA foreign_keys = ON;")
                self._conn.execute("PRAGMA journal_mode = WAL;")
                self._conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL UNIQUE,
                        display_name TEXT NOT NULL,
                        password_hash TEXT NOT NULL,
                        tts_voice TEXT NOT NULL DEFAULT 'Orus',
                        custom_notes TEXT NOT NULL DEFAULT '',
                        email TEXT NOT NULL DEFAULT '',
                        google_sub TEXT,
                        avatar_url TEXT NOT NULL DEFAULT '',
                        auth_provider TEXT NOT NULL DEFAULT 'local',
                        face_color TEXT NOT NULL DEFAULT '#00e5ff',
                        face_hat TEXT NOT NULL DEFAULT 'cap',
                        face_mustache TEXT NOT NULL DEFAULT 'none',
                        face_visor TEXT NOT NULL DEFAULT 'solid',
                        location_name TEXT NOT NULL DEFAULT '',
                        location_lat DOUBLE PRECISION,
                        location_lon DOUBLE PRECISION,
                        created_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS sessions (
                        token TEXT PRIMARY KEY,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        created_at TEXT NOT NULL,
                        expires_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS revoked_tokens (
                        token_hash TEXT PRIMARY KEY,
                        revoked_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        role TEXT NOT NULL CHECK (role IN ('user', 'model')),
                        content TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_messages_user_id ON messages(user_id, id);

                    CREATE TABLE IF NOT EXISTS usage_metrics (
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        date TEXT NOT NULL,
                        requests_count INTEGER NOT NULL DEFAULT 0,
                        free_local_requests INTEGER NOT NULL DEFAULT 0,
                        prompt_tokens INTEGER NOT NULL DEFAULT 0,
                        completion_tokens INTEGER NOT NULL DEFAULT 0,
                        tts_chars INTEGER NOT NULL DEFAULT 0,
                        PRIMARY KEY (user_id, date)
                    );

                    CREATE TABLE IF NOT EXISTS tasks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        title TEXT NOT NULL,
                        priority TEXT NOT NULL DEFAULT 'normal',
                        status TEXT NOT NULL DEFAULT 'pending',
                        due_at TEXT,
                        created_at TEXT NOT NULL,
                        completed_at TEXT
                    );

                    CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id, status, id);

                    CREATE TABLE IF NOT EXISTS habits (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        name TEXT NOT NULL,
                        streak INTEGER NOT NULL DEFAULT 0,
                        last_done_date TEXT,
                        created_at TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_habits_user ON habits(user_id, id);

                    CREATE TABLE IF NOT EXISTS timers (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        label TEXT NOT NULL,
                        mode TEXT NOT NULL DEFAULT 'focus',
                        duration_seconds INTEGER NOT NULL,
                        ends_at TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'running',
                        created_at TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_timers_user ON timers(user_id, status, ends_at);
                    """
                )

                existing_cols = {
                    str(r["name"])
                    for r in self._conn.execute("PRAGMA table_info(users)").fetchall()
                }
                migrations = (
                    ("email", "TEXT NOT NULL DEFAULT ''"),
                    ("google_sub", "TEXT"),
                    ("avatar_url", "TEXT NOT NULL DEFAULT ''"),
                    ("auth_provider", "TEXT NOT NULL DEFAULT 'local'"),
                    ("face_color", "TEXT NOT NULL DEFAULT '#00e5ff'"),
                    ("face_hat", "TEXT NOT NULL DEFAULT 'cap'"),
                    ("face_mustache", "TEXT NOT NULL DEFAULT 'none'"),
                    ("face_visor", "TEXT NOT NULL DEFAULT 'solid'"),
                    ("location_name", "TEXT NOT NULL DEFAULT ''"),
                    ("location_lat", "REAL"),
                    ("location_lon", "REAL"),
                )
                for col_name, col_def in migrations:
                    if col_name not in existing_cols:
                        self._conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def};")

                self._conn.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub ON users(google_sub) WHERE google_sub IS NOT NULL;"
                )
                self._conn.commit()

    @staticmethod
    def _row_to_user(row: Mapping[str, Any]) -> UserRecord:
        return UserRecord(
            id=int(row["id"]),
            username=str(row["username"]),
            display_name=str(row["display_name"]),
            tts_voice=str(row["tts_voice"]),
            custom_notes=str(row["custom_notes"]),
            email=str(row["email"] or ""),
            avatar_url=str(row["avatar_url"] or ""),
            auth_provider=str(row["auth_provider"] or "local"),
            face_color=normalize_face_color(str(row["face_color"] or DEFAULT_FACE_COLOR)),
            face_hat=normalize_face_hat(str(row["face_hat"] or DEFAULT_FACE_HAT)),
            face_mustache=normalize_face_mustache(str(row["face_mustache"] or DEFAULT_FACE_MUSTACHE)),
            face_visor=normalize_face_visor(str(row["face_visor"] or DEFAULT_FACE_VISOR)),
            location_name=str(row["location_name"] or ""),
            location_lat=normalize_coord(row["location_lat"], -90.0, 90.0),
            location_lon=normalize_coord(row["location_lon"], -180.0, 180.0),
        )

    def _select_user_by_id(self, user_id: int) -> Mapping[str, Any]:
        row = self._exec(
            """
            SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider,
                   face_color, face_hat, face_mustache, face_visor, location_name, location_lat, location_lon
            FROM users
            WHERE id = ?
            """,
            (user_id,),
            fetch="one",
        )
        if row is None:
            raise ValueError("Usuario no encontrado.")
        return row

    def register_user(
        self,
        username: str,
        password: str,
        display_name: str = "",
    ) -> UserRecord:
        clean_user = username.strip().lower()
        if not USERNAME_RE.match(clean_user):
            raise ValueError(
                "El usuario debe tener entre 3 y 32 caracteres (letras, números, '.', '_' o '-')."
            )
        if len(password) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres.")

        clean_name = (display_name.strip() or username.strip())[:48]
        pw_hash = _hash_password(password)
        now_iso = _utc_now().isoformat()

        with self._lock:
            existing = self._exec(
                "SELECT id FROM users WHERE username = ?", (clean_user,), fetch="one"
            )
            if existing is not None:
                raise ValueError("Ese nombre de usuario ya existe. Elige otro o inicia sesión.")

            new_id = self._insert_returning_id(
                """
                INSERT INTO users (username, display_name, password_hash, tts_voice, custom_notes, auth_provider, created_at)
                VALUES (?, ?, ?, ?, '', 'local', ?)
                """,
                (clean_user, clean_name, pw_hash, self.default_voice, now_iso),
            )
            return self._row_to_user(self._select_user_by_id(new_id))

    def get_or_create_device_user(self, device_id: str, display_name: str = "Dispositivo") -> UserRecord:
        """Obtiene o crea una cuenta aislada para hardware IoT (ESP32-S3 / Raspberry Pi)."""
        slug = re.sub(r"[^a-zA-Z0-9_.-]", "", device_id.strip().lower())[:24] or "esp32"
        username = f"dev_{slug}"[:32]
        clean_name = (display_name.strip() or f"Chuzy {slug}")[:48]

        with self._lock:
            row = self._exec(
                """
                SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider,
                       face_color, face_hat, face_mustache, face_visor, location_name, location_lat, location_lon
                FROM users
                WHERE username = ?
                """,
                (username,),
                fetch="one",
            )
            if row is not None:
                return self._row_to_user(row)

            pw_hash = _hash_password(secrets.token_urlsafe(24))
            now_iso = _utc_now().isoformat()
            new_id = self._insert_returning_id(
                """
                INSERT INTO users (username, display_name, password_hash, tts_voice, custom_notes, auth_provider, created_at)
                VALUES (?, ?, ?, ?, '', 'device', ?)
                """,
                (username, clean_name, pw_hash, self.default_voice, now_iso),
            )
            return self._row_to_user(self._select_user_by_id(new_id))

    def upsert_google_user(
        self,
        google_sub: str,
        email: str,
        display_name: str,
        avatar_url: str = "",
        email_verified: bool = True,
    ) -> UserRecord:
        clean_sub = google_sub.strip()
        if not clean_sub:
            raise ValueError("Google no devolvió un identificador de cuenta válido.")
        clean_email = email.strip().lower()
        if clean_email and not email_verified:
            raise ValueError("La cuenta de Google no tiene su correo verificado.")

        fallback_name = clean_email.split("@")[0] if "@" in clean_email else "Usuario"
        clean_name = (display_name.strip() or fallback_name)[:48]
        clean_avatar = avatar_url.strip()

        with self._lock:
            row = self._exec(
                """
                SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider,
                       face_color, face_hat, face_mustache, face_visor, location_name, location_lat, location_lon
                FROM users
                WHERE google_sub = ?
                """,
                (clean_sub,),
                fetch="one",
            )

            if row is not None:
                self._exec(
                    """
                    UPDATE users
                    SET email = ?, avatar_url = ?
                    WHERE id = ?
                    """,
                    (clean_email, clean_avatar, int(row["id"])),
                    commit=True,
                )
                return self._row_to_user(self._select_user_by_id(int(row["id"])))

            base_slug = re.sub(r"[^a-zA-Z0-9_.-]", "", fallback_name.lower())[:24]
            if len(base_slug) < 3:
                base_slug = f"google_{clean_sub[:8]}"

            candidate = base_slug
            while (
                self._exec("SELECT id FROM users WHERE username = ?", (candidate,), fetch="one")
                is not None
            ):
                candidate = f"{base_slug[:20]}_{secrets.token_hex(2)}"

            pw_hash = _hash_password(secrets.token_urlsafe(32))
            now_iso = _utc_now().isoformat()
            new_id = self._insert_returning_id(
                """
                INSERT INTO users (
                    username, display_name, password_hash, tts_voice, custom_notes,
                    email, google_sub, avatar_url, auth_provider, created_at
                )
                VALUES (?, ?, ?, ?, '', ?, ?, ?, 'google', ?)
                """,
                (
                    candidate,
                    clean_name,
                    pw_hash,
                    self.default_voice,
                    clean_email,
                    clean_sub,
                    clean_avatar,
                    now_iso,
                ),
            )
            return self._row_to_user(self._select_user_by_id(new_id))

    def authenticate(self, username: str, password: str) -> Optional[UserRecord]:
        clean_user = username.strip().lower()
        if not clean_user or not password:
            return None

        with self._lock:
            row = self._exec(
                """
                SELECT id, username, display_name, password_hash, tts_voice, custom_notes,
                       email, avatar_url, auth_provider, face_color, face_hat, face_mustache, face_visor,
                       location_name, location_lat, location_lon
                FROM users
                WHERE username = ?
                """,
                (clean_user,),
                fetch="one",
            )
            if row is None or not _verify_password(password, str(row["password_hash"])):
                return None
            return self._row_to_user(row)

    def _sign_token_claims(self, claims: dict[str, object]) -> str:
        raw_json = json.dumps(claims, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        payload_b64 = base64.urlsafe_b64encode(raw_json).decode("ascii").rstrip("=")
        sig = hmac.new(self._session_secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
        sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
        return f"v1.{payload_b64}.{sig_b64}"

    def _verify_token_claims(self, token: str) -> Optional[dict[str, object]]:
        if not token.startswith("v1."):
            return None
        parts = token.split(".", 2)
        if len(parts) != 3:
            return None
        _, payload_b64, sig_b64 = parts
        expected_sig = hmac.new(
            self._session_secret,
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_b64):
            return None
        try:
            padded = payload_b64 + "=" * (-len(payload_b64) % 4)
            claims = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        except Exception:
            return None
        if not isinstance(claims, dict):
            return None
        try:
            exp_ts = float(claims.get("exp", 0))
        except (TypeError, ValueError):
            return None
        if exp_ts <= _utc_now().timestamp():
            return None
        return claims

    def _restore_user_from_claims(self, claims: dict[str, object]) -> Optional[UserRecord]:
        """Restaura usuario en la BD tras reinicio o disco efímero a partir de un token firmado."""
        username = str(claims.get("u", "")).strip().lower()
        if not username:
            return None
        display_name = (str(claims.get("dn", "")).strip() or username)[:48]
        tts_voice = str(claims.get("tv", self.default_voice)).strip()
        if tts_voice not in ALLOWED_VOICES:
            tts_voice = self.default_voice
        custom_notes = str(claims.get("cn", "")).strip()[:500]
        email = str(claims.get("em", "")).strip().lower()
        avatar_url = str(claims.get("av", "")).strip()
        auth_provider = str(claims.get("ap", "local")).strip() or "local"
        google_sub = str(claims.get("gs", "")).strip() or None
        face_color = normalize_face_color(str(claims.get("fc", DEFAULT_FACE_COLOR)))
        face_hat = normalize_face_hat(str(claims.get("fh", DEFAULT_FACE_HAT)))
        face_mustache = normalize_face_mustache(str(claims.get("fm", DEFAULT_FACE_MUSTACHE)))
        face_visor = normalize_face_visor(str(claims.get("fv", DEFAULT_FACE_VISOR)))
        location_name = str(claims.get("ln", "") or "").strip()[:120]
        location_lat = normalize_coord(claims.get("la"), -90.0, 90.0)
        location_lon = normalize_coord(claims.get("lo"), -180.0, 180.0)

        row = None
        if google_sub:
            row = self._exec(
                """
                SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider,
                       face_color, face_hat, face_mustache, face_visor, location_name, location_lat, location_lon
                FROM users
                WHERE google_sub = ?
                """,
                (google_sub,),
                fetch="one",
            )
        if row is None:
            row = self._exec(
                """
                SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider,
                       face_color, face_hat, face_mustache, face_visor, location_name, location_lat, location_lon
                FROM users
                WHERE username = ?
                """,
                (username,),
                fetch="one",
            )

        if row is not None:
            return self._row_to_user(row)

        pw_hash = _hash_password(secrets.token_urlsafe(32))
        now_iso = _utc_now().isoformat()
        new_id = self._insert_returning_id(
            """
            INSERT INTO users (
                username, display_name, password_hash, tts_voice, custom_notes,
                email, google_sub, avatar_url, auth_provider, face_color, face_hat, face_mustache, face_visor,
                location_name, location_lat, location_lon, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                display_name,
                pw_hash,
                tts_voice,
                custom_notes,
                email,
                google_sub,
                avatar_url,
                auth_provider,
                face_color,
                face_hat,
                face_mustache,
                face_visor,
                location_name,
                location_lat,
                location_lon,
                now_iso,
            ),
        )
        return self._row_to_user(self._select_user_by_id(new_id))

    def create_session(self, user_id: int, days_valid: int = 90) -> str:
        now = _utc_now()
        expires = now + timedelta(days=days_valid)
        with self._lock:
            user_row = self._exec(
                """
                SELECT id, username, display_name, tts_voice, custom_notes,
                       email, google_sub, avatar_url, auth_provider, face_color, face_hat, face_mustache, face_visor,
                       location_name, location_lat, location_lon
                FROM users
                WHERE id = ?
                """,
                (user_id,),
                fetch="one",
            )
            if user_row is None:
                raise ValueError("Usuario no encontrado.")

            claims: dict[str, object] = {
                "uid": int(user_row["id"]),
                "u": str(user_row["username"]),
                "dn": str(user_row["display_name"]),
                "tv": str(user_row["tts_voice"]),
                "cn": str(user_row["custom_notes"] or "")[:200],
                "em": str(user_row["email"] or ""),
                "av": str(user_row["avatar_url"] or ""),
                "ap": str(user_row["auth_provider"] or "local"),
                "gs": str(user_row["google_sub"] or ""),
                "fc": normalize_face_color(str(user_row["face_color"] or DEFAULT_FACE_COLOR)),
                "fh": normalize_face_hat(str(user_row["face_hat"] or DEFAULT_FACE_HAT)),
                "fm": normalize_face_mustache(str(user_row["face_mustache"] or DEFAULT_FACE_MUSTACHE)),
                "fv": normalize_face_visor(str(user_row["face_visor"] or DEFAULT_FACE_VISOR)),
                "ln": str(user_row["location_name"] or "")[:120],
                "la": normalize_coord(user_row["location_lat"], -90.0, 90.0),
                "lo": normalize_coord(user_row["location_lon"], -180.0, 180.0),
                "exp": int(expires.timestamp()),
                "jti": secrets.token_urlsafe(12),
            }
            raw_token = self._sign_token_claims(claims)
            token_hash = hash_session_token(raw_token)
            self._exec(
                "DELETE FROM sessions WHERE user_id = ? AND expires_at <= ?",
                (user_id, now.isoformat()),
            )
            self._exec(
                "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (token_hash, user_id, now.isoformat(), expires.isoformat()),
                commit=True,
            )
        return raw_token

    def get_user_by_session(self, token: str) -> Optional[UserRecord]:
        if not token:
            return None
        token_hash = hash_session_token(token)
        with self._lock:
            revoked = self._exec(
                "SELECT 1 AS ok FROM revoked_tokens WHERE token_hash = ?",
                (token_hash,),
                fetch="one",
            )
            if revoked is not None:
                return None

            row = self._exec(
                """
                SELECT u.id, u.username, u.display_name, u.tts_voice, u.custom_notes,
                       u.email, u.avatar_url, u.auth_provider, u.face_color, u.face_hat, u.face_mustache, u.face_visor,
                       u.location_name, u.location_lat, u.location_lon, s.expires_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token = ?
                """,
                (token_hash,),
                fetch="one",
            )
            if row is not None:
                try:
                    expires_at = datetime.fromisoformat(str(row["expires_at"]))
                except ValueError:
                    expires_at = _utc_now() - timedelta(seconds=1)
                if expires_at <= _utc_now():
                    self._exec("DELETE FROM sessions WHERE token = ?", (token_hash,), commit=True)
                    return None
                return self._row_to_user(row)

            claims = self._verify_token_claims(token)
            if claims is None:
                return None
            restored = self._restore_user_from_claims(claims)
            if restored is None:
                return None
            now = _utc_now()
            expires = datetime.fromtimestamp(float(claims["exp"]), tz=timezone.utc)
            self._exec(
                """
                INSERT INTO sessions (token, user_id, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (token) DO NOTHING
                """,
                (token_hash, restored.id, now.isoformat(), expires.isoformat()),
                commit=True,
            )
            return restored

    def delete_session(self, token: str) -> None:
        if not token:
            return
        token_hash = hash_session_token(token)
        with self._lock:
            self._exec("DELETE FROM sessions WHERE token = ?", (token_hash,))
            self._exec(
                """
                INSERT INTO revoked_tokens (token_hash, revoked_at)
                VALUES (?, ?)
                ON CONFLICT (token_hash) DO NOTHING
                """,
                (token_hash, _utc_now().isoformat()),
                commit=True,
            )

    def update_user_profile(
        self,
        user_id: int,
        display_name: str,
        tts_voice: str,
        custom_notes: str,
        face_color: Optional[str] = None,
        face_hat: Optional[str] = None,
        face_mustache: Optional[str] = None,
        face_visor: Optional[str] = None,
        location_name: Optional[str] = None,
        location_lat: Optional[float] = None,
        location_lon: Optional[float] = None,
    ) -> UserRecord:
        clean_name = display_name.strip()[:48]
        if not clean_name:
            raise ValueError("El nombre no puede estar vacío.")
        clean_voice = tts_voice.strip()
        if clean_voice not in ALLOWED_VOICES:
            clean_voice = self.default_voice
        clean_notes = custom_notes.strip()[:500]
        clean_color: Optional[str] = None
        if face_color is not None and face_color.strip():
            candidate = face_color.strip().lower()
            if not HEX_COLOR_RE.match(candidate):
                raise ValueError("Color inválido. Usa formato hexadecimal #RRGGBB.")
            clean_color = candidate
        clean_hat: Optional[str] = None
        if face_hat is not None and face_hat.strip():
            candidate_hat = face_hat.strip().lower()
            if candidate_hat not in ALLOWED_HATS:
                raise ValueError("Sombrero inválido.")
            clean_hat = candidate_hat
        clean_mustache: Optional[str] = None
        if face_mustache is not None and face_mustache.strip():
            candidate_mustache = face_mustache.strip().lower()
            if candidate_mustache not in ALLOWED_MUSTACHES:
                raise ValueError("Bigote inválido.")
            clean_mustache = candidate_mustache
        clean_visor: Optional[str] = None
        if face_visor is not None and face_visor.strip():
            candidate_visor = face_visor.strip().lower()
            if candidate_visor not in ALLOWED_VISORS:
                raise ValueError("Línea del óvalo inválida.")
            clean_visor = candidate_visor
        clean_loc_name: Optional[str] = None
        if location_name is not None:
            clean_loc_name = location_name.strip()[:120]
        clean_lat = normalize_coord(location_lat, -90.0, 90.0)
        clean_lon = normalize_coord(location_lon, -180.0, 180.0)

        with self._lock:
            set_clauses = ["display_name = ?", "tts_voice = ?", "custom_notes = ?"]
            params: list[object] = [clean_name, clean_voice, clean_notes]
            if clean_color is not None:
                set_clauses.append("face_color = ?")
                params.append(clean_color)
            if clean_hat is not None:
                set_clauses.append("face_hat = ?")
                params.append(clean_hat)
            if clean_mustache is not None:
                set_clauses.append("face_mustache = ?")
                params.append(clean_mustache)
            if clean_visor is not None:
                set_clauses.append("face_visor = ?")
                params.append(clean_visor)
            if clean_loc_name is not None:
                set_clauses.append("location_name = ?")
                params.append(clean_loc_name)
                if clean_loc_name == "" and clean_lat is None and clean_lon is None:
                    set_clauses.append("location_lat = NULL")
                    set_clauses.append("location_lon = NULL")
            if clean_lat is not None and clean_lon is not None:
                set_clauses.append("location_lat = ?")
                params.append(clean_lat)
                set_clauses.append("location_lon = ?")
                params.append(clean_lon)
            params.append(user_id)
            self._exec(
                f"UPDATE users SET {', '.join(set_clauses)} WHERE id = ?",
                tuple(params),
                commit=True,
            )
            return self._row_to_user(self._select_user_by_id(user_id))

    def update_user_location(
        self,
        user_id: int,
        location_name: str,
        location_lat: Optional[float] = None,
        location_lon: Optional[float] = None,
    ) -> UserRecord:
        clean_name = location_name.strip()[:120]
        clean_lat = normalize_coord(location_lat, -90.0, 90.0)
        clean_lon = normalize_coord(location_lon, -180.0, 180.0)
        with self._lock:
            self._exec(
                """
                UPDATE users
                SET location_name = ?, location_lat = ?, location_lon = ?
                WHERE id = ?
                """,
                (clean_name, clean_lat, clean_lon, user_id),
                commit=True,
            )
            return self._row_to_user(self._select_user_by_id(user_id))

    def get_recent_messages(self, user_id: int, limit: int = 30) -> list[dict[str, str]]:
        with self._lock:
            rows = self._exec(
                """
                SELECT role, content, created_at
                FROM (
                    SELECT id, role, content, created_at
                    FROM messages
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                ) AS recent_msgs
                ORDER BY id ASC
                """,
                (user_id, limit),
                fetch="all",
            )
            return [
                {
                    "role": str(r["role"]),
                    "content": str(r["content"]),
                    "created_at": str(r["created_at"]),
                }
                for r in rows
            ]

    def add_message(self, user_id: int, role: str, content: str) -> None:
        if role not in ("user", "model") or not content.strip():
            return
        with self._lock:
            self._exec(
                "INSERT INTO messages (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (user_id, role, content.strip(), _utc_now().isoformat()),
                commit=True,
            )

    def clear_messages(self, user_id: int) -> None:
        with self._lock:
            self._exec("DELETE FROM messages WHERE user_id = ?", (user_id,), commit=True)

    def record_usage(
        self,
        user_id: int,
        date_str: Optional[str] = None,
        *,
        llm_requests: int = 0,
        free_local_requests: int = 0,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        tts_chars: int = 0,
    ) -> None:
        """Acumula métricas diarias por usuario para control de cuota y cálculo de costos."""
        day = (date_str or _today_str()).strip()
        with self._lock:
            self._exec(
                """
                INSERT INTO usage_metrics (
                    user_id, date, requests_count, free_local_requests,
                    prompt_tokens, completion_tokens, tts_chars
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (user_id, date) DO UPDATE SET
                    requests_count = usage_metrics.requests_count + excluded.requests_count,
                    free_local_requests = usage_metrics.free_local_requests + excluded.free_local_requests,
                    prompt_tokens = usage_metrics.prompt_tokens + excluded.prompt_tokens,
                    completion_tokens = usage_metrics.completion_tokens + excluded.completion_tokens,
                    tts_chars = usage_metrics.tts_chars + excluded.tts_chars
                """,
                (
                    user_id,
                    day,
                    max(0, int(llm_requests)),
                    max(0, int(free_local_requests)),
                    max(0, int(prompt_tokens)),
                    max(0, int(completion_tokens)),
                    max(0, int(tts_chars)),
                ),
                commit=True,
            )

    def get_today_llm_count(self, user_id: int, date_str: Optional[str] = None) -> int:
        day = (date_str or _today_str()).strip()
        with self._lock:
            row = self._exec(
                "SELECT requests_count FROM usage_metrics WHERE user_id = ? AND date = ?",
                (user_id, day),
                fetch="one",
            )
            return int(row["requests_count"]) if row is not None else 0

    def get_usage_summary(
        self,
        user_id: int,
        daily_limit: int,
        price_input_per_1m: float = 0.075,
        price_output_per_1m: float = 0.30,
        price_tts_per_1m_chars: float = 4.00,
        date_str: Optional[str] = None,
    ) -> dict[str, Any]:
        """Devuelve uso diario frente al límite, totales del mes y costo estimado en USD."""
        day = (date_str or _today_str()).strip()
        month_prefix = f"{day[:7]}%"
        with self._lock:
            today_row = self._exec(
                """
                SELECT requests_count, free_local_requests, prompt_tokens, completion_tokens, tts_chars
                FROM usage_metrics
                WHERE user_id = ? AND date = ?
                """,
                (user_id, day),
                fetch="one",
            )
            month_row = self._exec(
                """
                SELECT
                    COALESCE(SUM(requests_count), 0) AS reqs,
                    COALESCE(SUM(free_local_requests), 0) AS free_reqs,
                    COALESCE(SUM(prompt_tokens), 0) AS p_tok,
                    COALESCE(SUM(completion_tokens), 0) AS c_tok,
                    COALESCE(SUM(tts_chars), 0) AS tts_c
                FROM usage_metrics
                WHERE user_id = ? AND date LIKE ?
                """,
                (user_id, month_prefix),
                fetch="one",
            )

        used_today = int(today_row["requests_count"]) if today_row else 0
        free_today = int(today_row["free_local_requests"]) if today_row else 0
        m_reqs = int(month_row["reqs"]) if month_row else 0
        m_free = int(month_row["free_reqs"]) if month_row else 0
        m_prompt = int(month_row["p_tok"]) if month_row else 0
        m_completion = int(month_row["c_tok"]) if month_row else 0
        m_tts = int(month_row["tts_c"]) if month_row else 0

        cost_usd = (
            (m_prompt * price_input_per_1m)
            + (m_completion * price_output_per_1m)
            + (m_tts * price_tts_per_1m_chars)
        ) / 1_000_000.0

        return {
            "date": day,
            "used_today": used_today,
            "limit_today": daily_limit,
            "remaining_today": max(0, daily_limit - used_today),
            "free_local_today": free_today,
            "month": day[:7],
            "month_requests": m_reqs,
            "month_free_local_requests": m_free,
            "month_prompt_tokens": m_prompt,
            "month_completion_tokens": m_completion,
            "month_tts_chars": m_tts,
            "estimated_cost_usd": round(cost_usd, 6),
        }

    # ----------------- Tareas, Hábitos y Temporizadores (Fase 1) -----------------

    @staticmethod
    def _row_to_task(row: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "title": str(row["title"]),
            "priority": str(row["priority"]),
            "status": str(row["status"]),
            "due_at": str(row["due_at"]) if row["due_at"] else None,
            "created_at": str(row["created_at"]),
            "completed_at": str(row["completed_at"]) if row["completed_at"] else None,
        }

    def create_task(
        self,
        user_id: int,
        title: str,
        priority: str = "normal",
        due_at: Optional[str] = None,
    ) -> dict[str, Any]:
        clean_title = title.strip()[:140]
        if not clean_title:
            raise ValueError("El título de la tarea no puede estar vacío.")
        prio = priority.strip().lower()
        if prio not in ("low", "normal", "high"):
            prio = "normal"
        now_iso = _utc_now().isoformat()
        with self._lock:
            new_id = self._insert_returning_id(
                """
                INSERT INTO tasks (user_id, title, priority, status, due_at, created_at)
                VALUES (?, ?, ?, 'pending', ?, ?)
                """,
                (user_id, clean_title, prio, due_at, now_iso),
            )
            row = self._exec("SELECT * FROM tasks WHERE id = ?", (new_id,), fetch="one")
            return self._row_to_task(row)

    def list_tasks(
        self,
        user_id: int,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        with self._lock:
            if status in ("pending", "done"):
                rows = self._exec(
                    """
                    SELECT * FROM tasks
                    WHERE user_id = ? AND status = ?
                    ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, id DESC
                    LIMIT ?
                    """,
                    (user_id, status, limit),
                    fetch="all",
                )
            else:
                rows = self._exec(
                    """
                    SELECT * FROM tasks
                    WHERE user_id = ?
                    ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END,
                             CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                             id DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                    fetch="all",
                )
            return [self._row_to_task(r) for r in rows]

    def count_pending_tasks(self, user_id: int) -> int:
        with self._lock:
            row = self._exec(
                "SELECT COUNT(*) AS cnt FROM tasks WHERE user_id = ? AND status = 'pending'",
                (user_id,),
                fetch="one",
            )
            return int(row["cnt"]) if row else 0

    def update_task(
        self,
        user_id: int,
        task_id: int,
        *,
        title: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        with self._lock:
            row = self._exec(
                "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, user_id),
                fetch="one",
            )
            if row is None:
                return None
            new_title = title.strip()[:140] if (title is not None and title.strip()) else str(row["title"])
            new_status = status.strip().lower() if status in ("pending", "done") else str(row["status"])
            new_prio = priority.strip().lower() if priority in ("low", "normal", "high") else str(row["priority"])
            completed_at = _utc_now().isoformat() if new_status == "done" else None
            self._exec(
                """
                UPDATE tasks
                SET title = ?, status = ?, priority = ?, completed_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (new_title, new_status, new_prio, completed_at, task_id, user_id),
                commit=True,
            )
            updated = self._exec("SELECT * FROM tasks WHERE id = ?", (task_id,), fetch="one")
            return self._row_to_task(updated)

    def complete_task_by_query(self, user_id: int, query: str = "") -> Optional[dict[str, Any]]:
        q = query.strip().lower()
        pending = self.list_tasks(user_id, status="pending", limit=30)
        if not pending:
            return None
        match = None
        if q:
            for t in pending:
                if q in t["title"].lower() or t["title"].lower() in q:
                    match = t
                    break
            if match is None:
                q_words = [w for w in re.findall(r"[a-z0-9áéíóúñ]+", q) if len(w) >= 3]
                for t in pending:
                    t_low = t["title"].lower()
                    if any(w in t_low for w in q_words):
                        match = t
                        break
        if match is None and not q:
            match = pending[0]
        if match is None:
            return None
        return self.update_task(user_id, int(match["id"]), status="done")

    def clear_completed_tasks(self, user_id: int) -> int:
        with self._lock:
            row = self._exec(
                "SELECT COUNT(*) AS cnt FROM tasks WHERE user_id = ? AND status = 'done'",
                (user_id,),
                fetch="one",
            )
            cnt = int(row["cnt"]) if row else 0
            if cnt > 0:
                self._exec(
                    "DELETE FROM tasks WHERE user_id = ? AND status = 'done'",
                    (user_id,),
                    commit=True,
                )
            return cnt

    def delete_task(self, user_id: int, task_id: int) -> bool:
        with self._lock:
            row = self._exec(
                "SELECT id FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, user_id),
                fetch="one",
            )
            if row is None:
                return False
            self._exec("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id), commit=True)
            return True

    @staticmethod
    def _row_to_habit(row: Mapping[str, Any], today: str) -> dict[str, Any]:
        last_done = str(row["last_done_date"]) if row["last_done_date"] else None
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "streak": int(row["streak"]),
            "last_done_date": last_done,
            "done_today": last_done == today,
            "created_at": str(row["created_at"]),
        }

    def create_habit(self, user_id: int, name: str) -> dict[str, Any]:
        clean_name = name.strip()[:80]
        if not clean_name:
            raise ValueError("El nombre del hábito no puede estar vacío.")
        now_iso = _utc_now().isoformat()
        today = _today_str()
        with self._lock:
            new_id = self._insert_returning_id(
                """
                INSERT INTO habits (user_id, name, streak, last_done_date, created_at)
                VALUES (?, ?, 0, NULL, ?)
                """,
                (user_id, clean_name, now_iso),
            )
            row = self._exec("SELECT * FROM habits WHERE id = ?", (new_id,), fetch="one")
            return self._row_to_habit(row, today)

    def list_habits(self, user_id: int, today_str: Optional[str] = None) -> list[dict[str, Any]]:
        today = (today_str or _today_str()).strip()
        with self._lock:
            rows = self._exec(
                "SELECT * FROM habits WHERE user_id = ? ORDER BY id DESC",
                (user_id,),
                fetch="all",
            )
            return [self._row_to_habit(r, today) for r in rows]

    def checkin_habit(
        self,
        user_id: int,
        habit_id: int,
        today_str: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        today = (today_str or _today_str()).strip()
        yesterday = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        with self._lock:
            row = self._exec(
                "SELECT * FROM habits WHERE id = ? AND user_id = ?",
                (habit_id, user_id),
                fetch="one",
            )
            if row is None:
                return None
            last_done = str(row["last_done_date"]) if row["last_done_date"] else None
            streak = int(row["streak"])
            if last_done == today:
                return self._row_to_habit(row, today)
            new_streak = streak + 1 if last_done == yesterday else 1
            self._exec(
                """
                UPDATE habits
                SET streak = ?, last_done_date = ?
                WHERE id = ? AND user_id = ?
                """,
                (new_streak, today, habit_id, user_id),
                commit=True,
            )
            updated = self._exec("SELECT * FROM habits WHERE id = ?", (habit_id,), fetch="one")
            return self._row_to_habit(updated, today)

    def checkin_habit_by_query(
        self,
        user_id: int,
        query: str = "",
        today_str: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        q = query.strip().lower()
        habits = self.list_habits(user_id, today_str=today_str)
        if not habits:
            return None
        target = None
        if q:
            for h in habits:
                if q in h["name"].lower() or h["name"].lower() in q:
                    target = h
                    break
        if target is None:
            for h in habits:
                if not h["done_today"]:
                    target = h
                    break
        if target is None:
            target = habits[0]
        return self.checkin_habit(user_id, int(target["id"]), today_str=today_str)

    def delete_habit(self, user_id: int, habit_id: int) -> bool:
        with self._lock:
            row = self._exec(
                "SELECT id FROM habits WHERE id = ? AND user_id = ?",
                (habit_id, user_id),
                fetch="one",
            )
            if row is None:
                return False
            self._exec("DELETE FROM habits WHERE id = ? AND user_id = ?", (habit_id, user_id), commit=True)
            return True

    @staticmethod
    def _row_to_timer(row: Mapping[str, Any], now_utc: Optional[datetime] = None) -> dict[str, Any]:
        ref = now_utc or _utc_now()
        ends_at_str = str(row["ends_at"])
        try:
            ends_dt = datetime.fromisoformat(ends_at_str)
        except ValueError:
            ends_dt = ref
        rem = max(0, int((ends_dt - ref).total_seconds()))
        return {
            "id": int(row["id"]),
            "label": str(row["label"]),
            "mode": str(row["mode"]),
            "duration_seconds": int(row["duration_seconds"]),
            "remaining_seconds": rem,
            "ends_at": ends_at_str,
            "status": str(row["status"]),
        }

    def start_timer(
        self,
        user_id: int,
        duration_seconds: int,
        label: str = "Pomodoro",
        mode: str = "focus",
    ) -> dict[str, Any]:
        dur = max(10, min(4 * 3600, int(duration_seconds)))
        clean_label = (label.strip() or "Pomodoro")[:40]
        clean_mode = mode if mode in ("focus", "break", "timer") else "focus"
        now = _utc_now()
        ends_at = now + timedelta(seconds=dur)
        with self._lock:
            self._exec(
                "UPDATE timers SET status = 'cancelled' WHERE user_id = ? AND status = 'running'",
                (user_id,),
            )
            new_id = self._insert_returning_id(
                """
                INSERT INTO timers (user_id, label, mode, duration_seconds, ends_at, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'running', ?)
                """,
                (user_id, clean_label, clean_mode, dur, ends_at.isoformat(), now.isoformat()),
            )
            row = self._exec("SELECT * FROM timers WHERE id = ?", (new_id,), fetch="one")
            return self._row_to_timer(row, now)

    def get_active_timer(self, user_id: int) -> Optional[dict[str, Any]]:
        now = _utc_now()
        with self._lock:
            row = self._exec(
                """
                SELECT * FROM timers
                WHERE user_id = ? AND status = 'running'
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_id,),
                fetch="one",
            )
            if row is None:
                return None
            timer_dict = self._row_to_timer(row, now)
            if timer_dict["remaining_seconds"] <= 0:
                self._exec(
                    "UPDATE timers SET status = 'completed' WHERE id = ?",
                    (timer_dict["id"],),
                    commit=True,
                )
                return None
            return timer_dict

    def cancel_active_timer(self, user_id: int) -> bool:
        with self._lock:
            row = self._exec(
                "SELECT id FROM timers WHERE user_id = ? AND status = 'running' LIMIT 1",
                (user_id,),
                fetch="one",
            )
            if row is None:
                return False
            self._exec(
                "UPDATE timers SET status = 'cancelled' WHERE user_id = ? AND status = 'running'",
                (user_id,),
                commit=True,
            )
            return True

    def pop_newly_expired_timers(self) -> list[dict[str, Any]]:
        """Marca como completados los timers vencidos y devuelve lista para notificar por WS."""
        now_iso = _utc_now().isoformat()
        with self._lock:
            rows = self._exec(
                """
                SELECT id, user_id, label, mode, duration_seconds
                FROM timers
                WHERE status = 'running' AND ends_at <= ?
                """,
                (now_iso,),
                fetch="all",
            )
            if not rows:
                return []
            expired = [
                {
                    "id": int(r["id"]),
                    "user_id": int(r["user_id"]),
                    "label": str(r["label"]),
                    "mode": str(r["mode"]),
                    "duration_seconds": int(r["duration_seconds"]),
                }
                for r in rows
            ]
            self._exec(
                "UPDATE timers SET status = 'completed' WHERE status = 'running' AND ends_at <= ?",
                (now_iso,),
                commit=True,
            )
            return expired
