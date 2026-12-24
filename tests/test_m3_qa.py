"""M3 问答测试：生成/低置信/拒答、引用、成员校验。"""
import unittest

from src.common.db import connect
from src.qa import pipeline


def _setup(conn):
    conn.execute("INSERT INTO users(username, password_hash, role, display_name) VALUES ('stu1','x','student','学生甲')")
    conn.execute("INSERT INTO users(username, password_hash, role, display_name) VALUES ('stu2','x','student','学生乙')")
    conn.execute("INSERT INTO courses(code, name, teacher_id, kb_status) VALUES ('CS101','深度学习',NULL,'启用')")
    conn.execute("INSERT INTO course_members(course_id, user_id) VALUES (1, 1)")
    conn.commit()


def _fake_hit(conn, course_id, query):
    return [{
        "chunk_id": 1,
        "content": "梯度消失是深度网络训练中的常见问题，可用残差连接缓解。",
        "page_no": 3,
        "material_id": 1,
        "material_name": "深度学习课件.pdf",
        "score": 0.8,
    }]


def _fake_low(conn, course_id, query):
    return [{
        "chunk_id": 2,
        "content": "相关内容片段。",
        "page_no": 5,
        "material_id": 1,
        "material_name": "深度学习课件.pdf",
        "score": 0.1,
    }]


def _fake_empty(conn, course_id, query):
    return []


class TestQaPipeline(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        _setup(self.conn)

    def test_answer_with_citations(self):
        res = pipeline.ask(self.conn, 1, 1, "梯度消失怎么办", retriever=_fake_hit)
        self.assertEqual("已生成", res["status"])
        self.assertGreaterEqual(len(res["citations"]), 1)
        self.assertEqual("深度学习课件.pdf", res["citations"][0]["material_name"])
        self.assertEqual(3, res["citations"][0]["page_no"])

    def test_refusal_when_no_hit(self):
        res = pipeline.ask(self.conn, 1, 1, "今天食堂吃什么", retriever=_fake_empty)
        self.assertEqual("已拒答", res["status"])
        self.assertEqual([], res["citations"])
        self.assertIn("未找到", res["answer"])

    def test_low_confidence_marks_excerpt(self):
        res = pipeline.ask(self.conn, 1, 1, "梯度", retriever=_fake_low)
        self.assertEqual("已生成", res["status"])
        self.assertIn(pipeline.LOW_CONFIDENCE_PREFIX, res["answer"])

    def test_non_member_rejected(self):
        with self.assertRaises(pipeline.QaError):
            pipeline.ask(self.conn, 2, 1, "梯度消失", retriever=_fake_hit)

    def test_kb_disabled_rejected(self):
        self.conn.execute("UPDATE courses SET kb_status = '停用' WHERE id = 1")
        self.conn.commit()
        with self.assertRaises(pipeline.QaError):
            pipeline.ask(self.conn, 1, 1, "梯度消失", retriever=_fake_hit)


    def test_clip_stops_at_sentence_boundary(self):
        from src.qa.pipeline import _clip
        self.assertEqual("第一句话。", _clip("第一句话。第二句话。第三句话。", 6))

    def test_refusal_reports_no_hit(self):
        res = pipeline.ask(self.conn, 1, 1, "今天食堂吃什么", retriever=_fake_empty)
        self.assertEqual("no_hit", res["reason"])


if __name__ == "__main__":
    unittest.main()
