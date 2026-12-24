"""M4 使用统计与反馈处理：未命中问题清单、反馈汇总、反馈提交。"""

FB_TYPES = ("答案有用", "答案无用", "引用有误")


def unanswered(conn, course_id, limit=50):
    """未命中（被拒答）的问题清单，供教师补充资料。"""
    rows = conn.execute(
        "SELECT id, question, created_at FROM qa_records "
        "WHERE course_id = ? AND status = '已拒答' ORDER BY id DESC LIMIT ?",
        (course_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def feedback_summary(conn, course_id):
    rows = conn.execute(
        """
        SELECT f.fb_type AS fb_type, COUNT(*) AS c
        FROM feedbacks f JOIN qa_records q ON q.id = f.qa_id
        WHERE q.course_id = ? GROUP BY f.fb_type
        """,
        (course_id,),
    ).fetchall()
    return {r["fb_type"]: r["c"] for r in rows}


def submit_feedback(conn, qa_id, user_id, fb_type, citation_id=None, note=""):
    if fb_type not in FB_TYPES:
        raise ValueError("反馈类型只能是：%s" % " / ".join(FB_TYPES))
    if fb_type == "引用有误" and citation_id is None:
        raise ValueError("反馈「引用有误」时必须指定具体引用")
    cur = conn.execute(
        "INSERT INTO feedbacks(qa_id, user_id, fb_type, citation_id, note) VALUES (?, ?, ?, ?, ?)",
        (qa_id, user_id, fb_type, citation_id, note),
    )
    conn.commit()
    return cur.lastrowid
