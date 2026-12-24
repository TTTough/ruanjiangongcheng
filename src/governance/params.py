"""M4 参数配置：读取、校验范围、写入并记录日志。"""
from src.common import config
from src.governance import audit


class ParamError(Exception):
    """参数不存在或取值超出范围。"""


def list_params(conn):
    config.ensure_defaults(conn)
    rows = conn.execute("SELECT * FROM params ORDER BY key").fetchall()
    return [dict(r) for r in rows]


def set_param(conn, key, value, actor_id=None, role=None):
    config.ensure_defaults(conn)
    row = conn.execute("SELECT * FROM params WHERE key = ?", (key,)).fetchone()
    if row is None:
        raise ParamError("未知参数：%s" % key)
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ParamError("参数值必须是数字")
    lo, hi = row["min_value"], row["max_value"]
    if (lo is not None and num < lo) or (hi is not None and num > hi):
        raise ParamError("取值超出范围：允许 %s ~ %s" % (lo, hi))
    old = row["value"]
    conn.execute(
        "UPDATE params SET value = ?, updated_by = ?, updated_at = CURRENT_TIMESTAMP WHERE key = ?",
        (str(value), actor_id, key),
    )
    audit.log(conn, actor_id, role, "参数变更", "param:%s" % key, "修改参数 %s" % key, old, str(value))
    conn.commit()
    return True
