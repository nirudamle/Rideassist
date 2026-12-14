"""Password accounts in our own store (auth.db). ridewise.db is never modified."""
import hashlib, hmac, secrets, sqlite3, time
from pathlib import Path

STORE = Path(__file__).parent / "auth.db"
MAX_FAILS, LOCK_SECONDS = 5, 300

def _db():
    db = sqlite3.connect(STORE)
    db.execute("""CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, role TEXT, salt BLOB,
                  hash BLOB, fails INTEGER DEFAULT 0, locked_until REAL DEFAULT 0)""")
    return db

def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)

def create_user(username, role, password):
    if role not in ("customer", "agent") or len(password) < 8:
        raise ValueError("Role must be customer or agent, and the password at least 8 characters.")
    salt = secrets.token_bytes(16)
    with _db() as db:
        db.execute("INSERT OR REPLACE INTO users(username, role, salt, hash) VALUES(?,?,?,?)",
                   (username.strip().upper(), role, salt, _hash(password, salt)))

def verify(username, password):
    """Returns the role, or None. Locks an account for 5 minutes after 5 wrong tries."""
    name = username.strip().upper()
    with _db() as db:
        row = db.execute("SELECT role, salt, hash, fails, locked_until FROM users WHERE username=?",
                         (name,)).fetchone()
        if not row or row[4] > time.time():
            _hash(password, b"0" * 16)  # similar timing whether or not the user exists
            return None
        role, salt, stored, fails, _ = row
        if hmac.compare_digest(stored, _hash(password, salt)):
            db.execute("UPDATE users SET fails=0 WHERE username=?", (name,))
            return role
        fails += 1
        locked = time.time() + LOCK_SECONDS if fails >= MAX_FAILS else 0
        db.execute("UPDATE users SET fails=?, locked_until=? WHERE username=?",
                   (0 if locked else fails, locked, name))
    return None