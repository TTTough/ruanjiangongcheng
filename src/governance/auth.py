"""M4 用户与角色：创建账号、校验密码。"""
import hashlib

ROLES = ("student", "teacher", "assistant", "admin")


class AuthError(Exception):
    """身份相关操作失败（重名、密码错误、角色不合法等）。"""


def _hash(password):
    return hashlib.sha256(("course-qa::" + password).encode("utf-8")).hexdigest()


def create_user(conn, username, password, role, display_name=""):
    if role not in ROLES:
        raise AuthError("未知角色：%s" % role)
    if not username or len(password) < 4:
        raise AuthError("用户名不能为空，密码至少 4 位")
    if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
        raise AuthError("用户名已存在：%s" % username)
    cur = conn.execute(
        "INSERT INTO users(username, password_hash, role, display_name) VALUES (?, ?, ?, ?)",
        (username, _hash(password), role, display_name or username),
    )
    conn.commit()
    return cur.lastrowid


def authenticate(conn, username, password):
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if row is None or row["password_hash"] != _hash(password):
        raise AuthError("用户名或密码错误")
    return dict(row)
