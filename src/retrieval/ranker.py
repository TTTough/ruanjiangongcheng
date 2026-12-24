"""M2 混合检索：关键词 + TF-IDF 语义，两路合并排序。"""
import math
from collections import Counter

from src.common import config
from src.common.text import tokenize
from src.retrieval.keyword import keyword_score, matched_terms


def _load_course_chunks(conn, course_id):
    rows = conn.execute(
        """
        SELECT ck.id AS chunk_id, ck.content, ck.page_no,
               ck.material_id, m.filename AS material_name
        FROM chunks ck JOIN materials m ON m.id = ck.material_id
        WHERE m.course_id = ? AND m.parse_status = '已索引' AND ck.indexed = 1
        """,
        (course_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _idf(conn, course_id):
    total = conn.execute(
        """
        SELECT COUNT(*) AS c
        FROM chunks ck JOIN materials m ON m.id = ck.material_id
        WHERE m.course_id = ? AND m.parse_status = '已索引'
        """,
        (course_id,),
    ).fetchone()["c"]
    rows = conn.execute(
        """
        SELECT ct.term AS term, COUNT(DISTINCT ct.chunk_id) AS df
        FROM chunk_terms ct
        JOIN chunks ck ON ck.id = ct.chunk_id
        JOIN materials m ON m.id = ck.material_id
        WHERE m.course_id = ?
        GROUP BY ct.term
        """,
        (course_id,),
    ).fetchall()
    return {r["term"]: math.log(1 + total / (r["df"] + 1)) for r in rows}


def _term_map(conn, course_id):
    rows = conn.execute(
        """
        SELECT ct.chunk_id AS chunk_id, ct.term AS term, ct.tf AS tf
        FROM chunk_terms ct
        JOIN chunks ck ON ck.id = ct.chunk_id
        JOIN materials m ON m.id = ck.material_id
        WHERE m.course_id = ?
        """,
        (course_id,),
    ).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r["chunk_id"], {})[r["term"]] = r["tf"]
    return out


def _cosine(q_tokens, terms, idf):
    if not q_tokens or not terms:
        return 0.0
    qc = Counter(q_tokens)
    dot = qn = dn = 0.0
    for term, qf in qc.items():
        w = idf.get(term, 0.0)
        qn += (qf * w) ** 2
        if term in terms:
            dot += qf * w * (terms[term] * w)
    for term, tf in terms.items():
        w = idf.get(term, 0.0)
        dn += (tf * w) ** 2
    if qn <= 0 or dn <= 0:
        return 0.0
    return dot / (math.sqrt(qn) * math.sqrt(dn))


def hybrid_search(conn, course_id, query, top_k=None, min_score=0.0):
    """返回按相关度降序的候选资料块列表。

    每项：chunk_id / content / page_no / material_id / material_name / score
    """
    if top_k is None:
        top_k = int(config.get_param(conn, "retrieval_top_k"))
    q_tokens = tokenize(query)
    if not q_tokens:
        return []
    chunks = _load_course_chunks(conn, course_id)
    if not chunks:
        return []

    idf = _idf(conn, course_id)
    term_map = _term_map(conn, course_id)

    results = []
    for ch in chunks:
        kw = keyword_score(q_tokens, ch["content"])
        sem = _cosine(q_tokens, term_map.get(ch["chunk_id"], {}), idf)
        score = round(0.5 * kw + 0.5 * sem, 4)
        if score > 0 and score >= min_score:
            ch["score"] = score
            ch["matched_terms"] = matched_terms(q_tokens, ch["content"])
            results.append(ch)

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]
