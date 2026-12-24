"""M1 知识库服务：课程/成员/资料管理，解析、切分、建立索引。"""
from pathlib import Path

from src.common import config
from src.common.text import tokenize
from src.kb import chunker, parser


class KbError(Exception):
    """知识库操作失败（编号重复、知识库为空、越权等）。"""


def create_course(conn, code, name, teacher_id=None):
    if conn.execute("SELECT 1 FROM courses WHERE code = ?", (code,)).fetchone():
        raise KbError("课程编号已存在：%s" % code)
    cur = conn.execute(
        "INSERT INTO courses(code, name, teacher_id) VALUES (?, ?, ?)",
        (code, name, teacher_id),
    )
    conn.commit()
    return cur.lastrowid


def add_member(conn, course_id, user_id):
    conn.execute(
        "INSERT OR IGNORE INTO course_members(course_id, user_id) VALUES (?, ?)",
        (course_id, user_id),
    )
    conn.commit()


def is_member(conn, course_id, user_id):
    row = conn.execute(
        "SELECT 1 FROM course_members WHERE course_id = ? AND user_id = ?",
        (course_id, user_id),
    ).fetchone()
    return row is not None


def set_kb_status(conn, course_id, status):
    """启用/停用知识库。无已索引资料时不允许启用（BR-03）。"""
    if status not in ("启用", "停用"):
        raise KbError("知识库状态只能是「启用」或「停用」")
    if status == "启用":
        indexed = conn.execute(
            """
            SELECT COUNT(*) AS c
            FROM chunks ck JOIN materials m ON m.id = ck.material_id
            WHERE m.course_id = ? AND m.parse_status = '已索引' AND ck.indexed = 1
            """,
            (course_id,),
        ).fetchone()["c"]
        if indexed == 0:
            raise KbError("知识库为空，无法启用")
    conn.execute("UPDATE courses SET kb_status = ? WHERE id = ?", (status, course_id))
    conn.commit()


def upload_material(conn, course_id, file_path, uploader_id=None):
    """上传一份资料：解析 → 切分 → 建索引。

    返回 (material_id, parse_status, error_message)。
    """
    p = Path(file_path)
    file_type = parser.detect_type(p.name)  # 不支持的类型直接抛 ParseError

    # BR-05：同一课程内不允许重名资料
    if conn.execute(
        "SELECT 1 FROM materials WHERE course_id = ? AND filename = ?",
        (course_id, p.name),
    ).fetchone():
        raise KbError("该课程已存在同名资料：%s" % p.name)

    cur = conn.execute(
        "INSERT INTO materials(course_id, filename, file_type, uploader_id, size, parse_status, content_path) "
        "VALUES (?, ?, ?, ?, ?, '待解析', ?)",
        (course_id, p.name, file_type, uploader_id, p.stat().st_size, str(p)),
    )
    material_id = cur.lastrowid
    conn.execute("UPDATE materials SET parse_status = '解析中' WHERE id = ?", (material_id,))
    conn.commit()

    try:
        pages = parser.parse_file(p)
    except parser.ParseError as exc:
        conn.execute("UPDATE materials SET parse_status = '解析失败' WHERE id = ?", (material_id,))
        conn.commit()
        return material_id, "解析失败", str(exc)

    page_count = max((page_no for page_no, _ in pages), default=0)
    conn.execute(
        "UPDATE materials SET parse_status = '已解析', page_count = ? WHERE id = ?",
        (page_count, material_id),
    )
    conn.commit()

    max_len = int(config.get_param(conn, "chunk_size"))
    overlap = int(config.get_param(conn, "chunk_overlap"))
    chunks = chunker.chunk_pages(pages, max_len=max_len, overlap=overlap)
    for chunk in chunks:
        conn.execute(
            "INSERT INTO chunks(material_id, seq, content, page_no, char_len, indexed) "
            "VALUES (?, ?, ?, ?, ?, 0)",
            (material_id, chunk["seq"], chunk["content"], chunk["page_no"], chunk["char_len"]),
        )
    conn.commit()

    _index_material(conn, material_id)
    conn.execute("UPDATE materials SET parse_status = '已索引' WHERE id = ?", (material_id,))
    conn.commit()
    return material_id, "已索引", None


def _index_material(conn, material_id):
    """为某份资料的资料块建立词项索引（chunk_terms），返回索引的块数。"""
    conn.execute(
        "DELETE FROM chunk_terms WHERE chunk_id IN (SELECT id FROM chunks WHERE material_id = ?)",
        (material_id,),
    )
    rows = conn.execute(
        "SELECT id, content FROM chunks WHERE material_id = ?", (material_id,)
    ).fetchall()
    for row in rows:
        counts = {}
        for tok in tokenize(row["content"]):
            counts[tok] = counts.get(tok, 0) + 1
        for term, tf in counts.items():
            conn.execute(
                "INSERT INTO chunk_terms(chunk_id, term, tf) VALUES (?, ?, ?)",
                (row["id"], term, tf),
            )
        conn.execute("UPDATE chunks SET indexed = 1 WHERE id = ?", (row["id"],))
    conn.commit()
    return len(rows)
