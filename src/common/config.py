"""参数配置：默认值来自需求规格说明书附录 A 的候选值，可在运行时调整。"""

# key: (默认值, 最小值, 最大值, 说明)
PARAM_DEFS = {
    "chunk_size": (500, 50, 2000, "资料块切分长度（字符）"),
    "chunk_overlap": (50, 0, 200, "资料块重叠长度（字符）"),
    "retrieval_top_k": (5, 1, 50, "检索召回条数上限"),
    "relevance_threshold": (0.35, 0.0, 1.0, "拒答阈值"),
    "max_question_len": (200, 10, 2000, "单次提问长度上限（字符）"),
    "max_answer_len": (500, 50, 2000, "单次答案长度上限（字符）"),
    "daily_question_limit": (100, 1, 10000, "单用户每日提问上限"),
}


def ensure_defaults(conn):
    """把缺失的默认参数补进 params 表（INSERT OR IGNORE，不动已改过的值）。"""
    for key, (default, lo, hi, desc) in PARAM_DEFS.items():
        conn.execute(
            "INSERT OR IGNORE INTO params(key, value, min_value, max_value, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (key, str(default), lo, hi, desc),
        )
    conn.commit()


def get_param(conn, key):
    """读取参数值；数值型返回 int/float。"""
    ensure_defaults(conn)
    row = conn.execute("SELECT value FROM params WHERE key = ?", (key,)).fetchone()
    if row is None:
        raise KeyError("未知参数：%s" % key)
    raw = row["value"]
    try:
        num = float(raw)
        return int(num) if num.is_integer() else num
    except (TypeError, ValueError):
        return raw
