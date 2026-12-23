"""Base de datos SQLite segura para usuarios (locales y Google), sesiones e historial."""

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
from typing import Optional

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
ALLOWED_VOICES = ("Orus", "Kore", "Charon", "Zephyr", "Nova")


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
        }


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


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
    """Administra cuentas de usuario, sesiones individuales e historial en SQLite."""

    def __init__(
        self,
        db_path: str = "data/chuzy.db",
        default_voice: str = "Orus",
        session_secret: str = "",
    ) -> None:
        self.db_path = Path(db_path)
        self.default_voice = default_voice if default_voice in ALLOWED_VOICES else "Orus"
        self._session_secret = (session_secret or secrets.token_urlsafe(32)).encode("utf-8")
        self._lock = threading.Lock()
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        except OSError as exc:
            fallback_path = Path("data/chuzy.db")
            print(
                f"[DB] No se pudo abrir {self.db_path} ({exc}); usando {fallback_path}.",
                flush=True,
            )
            fallback_path.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = fallback_path
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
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
            )
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    self._conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def};")

            self._conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub ON users(google_sub) WHERE google_sub IS NOT NULL;"
            )
            self._conn.commit()

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> UserRecord:
        return UserRecord(
            id=int(row["id"]),
            username=str(row["username"]),
            display_name=str(row["display_name"]),
            tts_voice=str(row["tts_voice"]),
            custom_notes=str(row["custom_notes"]),
            email=str(row["email"] or ""),
            avatar_url=str(row["avatar_url"] or ""),
            auth_provider=str(row["auth_provider"] or "local"),
        )

    def _select_user_by_id(self, user_id: int) -> sqlite3.Row:
        row = self._conn.execute(
            """
            SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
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
            existing = self._conn.execute(
                "SELECT id FROM users WHERE username = ?", (clean_user,)
            ).fetchone()
            if existing is not None:
                raise ValueError("Ese nombre de usuario ya existe. Elige otro o inicia sesión.")

            cur = self._conn.execute(
                """
                INSERT INTO users (username, display_name, password_hash, tts_voice, custom_notes, auth_provider, created_at)
                VALUES (?, ?, ?, ?, '', 'local', ?)
                """,
                (clean_user, clean_name, pw_hash, self.default_voice, now_iso),
            )
            self._conn.commit()
            return self._row_to_user(self._select_user_by_id(int(cur.lastrowid)))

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
            row = self._conn.execute(
                """
                SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider
                FROM users
                WHERE google_sub = ?
                """,
                (clean_sub,),
            ).fetchone()

            if row is not None:
                self._conn.execute(
                    """
                    UPDATE users
                    SET email = ?, avatar_url = ?
                    WHERE id = ?
                    """,
                    (clean_email, clean_avatar, int(row["id"])),
                )
                self._conn.commit()
                return self._row_to_user(self._select_user_by_id(int(row["id"])))

            base_slug = re.sub(r"[^a-zA-Z0-9_.-]", "", fallback_name.lower())[:24]
            if len(base_slug) < 3:
                base_slug = f"google_{clean_sub[:8]}"

            candidate = base_slug
            while (
                self._conn.execute(
                    "SELECT id FROM users WHERE username = ?", (candidate,)
                ).fetchone()
                is not None
            ):
                candidate = f"{base_slug[:20]}_{secrets.token_hex(2)}"

            pw_hash = _hash_password(secrets.token_urlsafe(32))
            now_iso = _utc_now().isoformat()
            cur = self._conn.execute(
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
            self._conn.commit()
            return self._row_to_user(self._select_user_by_id(int(cur.lastrowid)))

    def authenticate(self, username: str, password: str) -> Optional[UserRecord]:
        clean_user = username.strip().lower()
        if not clean_user or not password:
            return None

        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, username, display_name, password_hash, tts_voice, custom_notes,
                       email, avatar_url, auth_provider
                FROM users
                WHERE username = ?
                """,
                (clean_user,),
            ).fetchone()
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
        """Restaura usuario en SQLite tras reinicio o disco efímero a partir de un token firmado."""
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

        row = None
        if google_sub:
            row = self._conn.execute(
                """
                SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider
                FROM users
                WHERE google_sub = ?
                """,
                (google_sub,),
            ).fetchone()
        if row is None:
            row = self._conn.execute(
                """
                SELECT id, username, display_name, tts_voice, custom_notes, email, avatar_url, auth_provider
                FROM users
                WHERE username = ?
                """,
                (username,),
            ).fetchone()

        if row is not None:
            return self._row_to_user(row)

        pw_hash = _hash_password(secrets.token_urlsafe(32))
        now_iso = _utc_now().isoformat()
        cur = self._conn.execute(
            """
            INSERT INTO users (
                username, display_name, password_hash, tts_voice, custom_notes,
                email, google_sub, avatar_url, auth_provider, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                now_iso,
            ),
        )
        self._conn.commit()
        return self._row_to_user(self._select_user_by_id(int(cur.lastrowid)))

    def create_session(self, user_id: int, days_valid: int = 90) -> str:
        now = _utc_now()
        expires = now + timedelta(days=days_valid)
        with self._lock:
            user_row = self._conn.execute(
                """
                SELECT id, username, display_name, tts_voice, custom_notes,
                       email, google_sub, avatar_url, auth_provider
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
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
                "exp": int(expires.timestamp()),
                "jti": secrets.token_urlsafe(12),
            }
            raw_token = self._sign_token_claims(claims)
            token_hash = hash_session_token(raw_token)
            # Limpia sesiones expiradas del usuario para mantener la tabla compacta
            self._conn.execute(
                "DELETE FROM sessions WHERE user_id = ? AND expires_at <= ?",
                (user_id, now.isoformat()),
            )
            self._conn.execute(
                "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (token_hash, user_id, now.isoformat(), expires.isoformat()),
            )
            self._conn.commit()
        return raw_token

    def get_user_by_session(self, token: str) -> Optional[UserRecord]:
        if not token:
            return None
        token_hash = hash_session_token(token)
        with self._lock:
            revoked = self._conn.execute(
                "SELECT 1 FROM revoked_tokens WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
            if revoked is not None:
                return None

            row = self._conn.execute(
                """
                SELECT u.id, u.username, u.display_name, u.tts_voice, u.custom_notes,
                       u.email, u.avatar_url, u.auth_provider, s.expires_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token = ?
                """,
                (token_hash,),
            ).fetchone()
            if row is not None:
                try:
                    expires_at = datetime.fromisoformat(str(row["expires_at"]))
                except ValueError:
                    expires_at = _utc_now() - timedelta(seconds=1)
                if expires_at <= _utc_now():
                    self._conn.execute("DELETE FROM sessions WHERE token = ?", (token_hash,))
                    self._conn.commit()
                    return None
                return self._row_to_user(row)

            # Respaldo sin estado: si SQLite se reinició en la nube, restaura sesión desde el token HMAC
            claims = self._verify_token_claims(token)
            if claims is None:
                return None
            restored = self._restore_user_from_claims(claims)
            if restored is None:
                return None
            now = _utc_now()
            expires = datetime.fromtimestamp(float(claims["exp"]), tz=timezone.utc)
            self._conn.execute(
                "INSERT OR IGNORE INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (token_hash, restored.id, now.isoformat(), expires.isoformat()),
            )
            self._conn.commit()
            return restored

    def delete_session(self, token: str) -> None:
        if not token:
            return
        token_hash = hash_session_token(token)
        with self._lock:
            self._conn.execute("DELETE FROM sessions WHERE token = ?", (token_hash,))
            self._conn.execute(
                "INSERT OR IGNORE INTO revoked_tokens (token_hash, revoked_at) VALUES (?, ?)",
                (token_hash, _utc_now().isoformat()),
            )
            self._conn.commit()

    def update_user_profile(
        self,
        user_id: int,
        display_name: str,
        tts_voice: str,
        custom_notes: str,
    ) -> UserRecord:
        clean_name = display_name.strip()[:48]
        if not clean_name:
            raise ValueError("El nombre no puede estar vacío.")
        clean_voice = tts_voice.strip()
        if clean_voice not in ALLOWED_VOICES:
            clean_voice = self.default_voice
        clean_notes = custom_notes.strip()[:500]

        with self._lock:
            self._conn.execute(
                """
                UPDATE users
                SET display_name = ?, tts_voice = ?, custom_notes = ?
                WHERE id = ?
                """,
                (clean_name, clean_voice, clean_notes, user_id),
            )
            self._conn.commit()
            return self._row_to_user(self._select_user_by_id(user_id))

    def get_recent_messages(self, user_id: int, limit: int = 30) -> list[dict[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT role, content, created_at
                FROM (
                    SELECT id, role, content, created_at
                    FROM messages
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                )
                ORDER BY id ASC
                """,
                (user_id, limit),
            ).fetchall()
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
            self._conn.execute(
                "INSERT INTO messages (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (user_id, role, content.strip(), _utc_now().isoformat()),
            )
            self._conn.commit()

    def clear_messages(self, user_id: int) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))
            self._conn.commit()
