"""M3 问答流水线：校验 → 检索 → 判定（生成/低置信/拒答）→ 落库。"""
import re

from src.common import config
from src.qa import citations

REFUSAL_MESSAGE = "课程资料中未找到相关依据。建议：更换问法、确认课程范围，或联系教师补充资料。"
LOW_CONFIDENCE_PREFIX = "以下内容可能相关，但未能形成确定结论："


_SENT_SPLIT = re.compile(r"(?<=[。！？!?])")


def _clip(text, max_len):
    """按句子边界截断文本，避免截出半句话。"""
    text = (text or "").strip()
    if len(text) <= max_len:
        return text
    out = ""
    for sent in _SENT_SPLIT.split(text):
        if len(out) + len(sent) > max_len:
            break
        out += sent
    return out or text[:max_len]


class QaError(Exception):
    """提问被拒绝（非课程成员、知识库未启用、超长、超每日上限等）。"""


def _classify(best_score, threshold):
    if best_score <= 0:
        return "拒答"
    if best_score < threshold:
        return "低置信"
    return "生成"


def ask(conn, user_id, course_id, question, retriever=None):
    """提交一次提问，返回 {qa_id, status, answer, citations, best_score}。

    retriever 默认使用 M2 的混合检索；测试时可传入替身函数。
    """
    question = (question or "").strip()
    if not question:
        raise QaError("提问不能为空")

    max_len = int(config.get_param(conn, "max_question_len"))
    if len(question) > max_len:
        raise QaError("提问过长，最多 %d 字" % max_len)

    course = conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if course is None:
        raise QaError("课程不存在")
    if not conn.execute(
        "SELECT 1 FROM course_members WHERE course_id = ? AND user_id = ?",
        (course_id, user_id),
    ).fetchone():
        raise QaError("你不是该课程成员，无法提问")
    if course["kb_status"] != "启用":
        raise QaError("该课程知识库尚未启用")

    limit = int(config.get_param(conn, "daily_question_limit"))
    used_today = conn.execute(
        "SELECT COUNT(*) AS c FROM qa_records "
        "WHERE user_id = ? AND date(created_at) = date('now', 'localtime')",
        (user_id,),
    ).fetchone()["c"]
    if used_today >= limit:
        raise QaError("今日提问已达上限 %d 次" % limit)

    if retriever is None:
        from src.retrieval import ranker
        retriever = ranker.hybrid_search

    chunks = retriever(conn, course_id, question) or []
    threshold = float(config.get_param(conn, "relevance_threshold"))
    best_score = chunks[0]["score"] if chunks else 0.0
    verdict = _classify(best_score, threshold)

    used = []
    if verdict == "拒答":
        status = "已拒答"
        answer = REFUSAL_MESSAGE
        reason = "no_hit"
    else:
        max_answer_len = int(config.get_param(conn, "max_answer_len"))
        used = chunks[:2]
        lines = []
        for ch in used:
            body = _clip(ch.get("content") or "", max_answer_len)
            lines.append("《%s》第%s页：%s" % (ch.get("material_name", ""), ch.get("page_no", 1), body))
        prefix = LOW_CONFIDENCE_PREFIX + "\n" if verdict == "低置信" else "根据课程资料：\n"
        answer = prefix + "\n".join(lines)
        status = "已生成"
        reason = "low_confidence" if verdict == "低置信" else "ok"

    qa_id = conn.execute(
        "INSERT INTO qa_records(course_id, user_id, question, answer, status) VALUES (?, ?, ?, ?, ?)",
        (course_id, user_id, question, answer, status),
    ).lastrowid

    cite_list = citations.build_citations(used)
    for c in cite_list:
        conn.execute(
            "INSERT INTO citations(qa_id, chunk_id, seq) VALUES (?, ?, ?)",
            (qa_id, c["chunk_id"], c["seq"]),
        )
    conn.commit()

    return {
        "qa_id": qa_id,
        "status": status,
        "answer": answer,
        "citations": cite_list,
        "best_score": best_score,
        "reason": reason,
    }
