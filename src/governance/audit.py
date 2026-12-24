"""M4 操作日志：记录关键操作的操作人、角色、时间、目标对象与前后取值。"""


def log(conn, actor_id, role, action, target="", detail="", before_val=None, after_val=None):
    conn.execute(
        "INSERT INTO audit_logs(actor_id, role, action, target, detail, before_val, after_val) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (actor_id, role, action, target, detail, before_val, after_val),
    )


def query(conn, action=None, actor_id=None, limit=100):
    sql = "SELECT * FROM audit_logs WHERE 1 = 1"
    args = []
    if action:
        sql += " AND action = ?"
        args.append(action)
    if actor_id is not None:
        sql += " AND actor_id = ?"
        args.append(actor_id)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    return [dict(r) for r in conn.execute(sql, args).fetchall()]
