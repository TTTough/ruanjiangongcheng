"""M4 治理测试：账号、参数、日志、统计。"""
import unittest

from src.common.db import connect
from src.governance import audit, auth, params, stats


class TestGovernance(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")

    def test_create_and_authenticate(self):
        uid = auth.create_user(self.conn, "teacher1", "secret", "teacher", "王老师")
        user = auth.authenticate(self.conn, "teacher1", "secret")
        self.assertEqual(uid, user["id"])
        self.assertEqual("teacher", user["role"])
        with self.assertRaises(auth.AuthError):
            auth.authenticate(self.conn, "teacher1", "wrong")

    def test_duplicate_username_rejected(self):
        auth.create_user(self.conn, "u1", "secret", "student")
        with self.assertRaises(auth.AuthError):
            auth.create_user(self.conn, "u1", "secret", "student")

    def test_param_range_validation_and_audit(self):
        params.set_param(self.conn, "relevance_threshold", 0.2, actor_id=1, role="admin")
        row = self.conn.execute("SELECT value FROM params WHERE key='relevance_threshold'").fetchone()
        self.assertEqual("0.2", row["value"])
        with self.assertRaises(params.ParamError):
            params.set_param(self.conn, "relevance_threshold", 99, actor_id=1, role="admin")
        logs = audit.query(self.conn, action="参数变更")
        self.assertEqual(1, len(logs))
        self.assertEqual("0.35", logs[0]["before_val"])
        self.assertEqual("0.2", logs[0]["after_val"])

    def test_feedback_and_stats(self):
        self.conn.execute("INSERT INTO qa_records(course_id, user_id, question, answer, status) VALUES (1, 1, '什么叫梯度消失', '', '已拒答')")
        self.conn.execute("INSERT INTO qa_records(course_id, user_id, question, answer, status) VALUES (1, 1, '卷积是什么', '答案', '已生成')")
        self.conn.commit()
        rows = stats.unanswered(self.conn, 1)
        self.assertEqual(1, len(rows))
        self.assertIn("梯度消失", rows[0]["question"])

        fb_id = stats.submit_feedback(self.conn, 2, 1, "答案有用")
        self.assertGreater(fb_id, 0)
        summary = stats.feedback_summary(self.conn, 1)
        self.assertEqual(1, summary.get("答案有用"))

        with self.assertRaises(ValueError):
            stats.submit_feedback(self.conn, 2, 1, "引用有误")  # 必须指定 citation_id


    def test_daily_counts(self):
        self.conn.execute("INSERT INTO qa_records(course_id, user_id, question, answer, status) VALUES (1, 1, 'q1', '', '已生成')")
        self.conn.execute("INSERT INTO qa_records(course_id, user_id, question, answer, status) VALUES (1, 1, 'q2', '', '已拒答')")
        self.conn.commit()
        rows = stats.daily_counts(self.conn, 1)
        self.assertEqual(1, len(rows))
        self.assertEqual(2, rows[0]["total"])
        self.assertEqual(1, rows[0]["refused"])


if __name__ == "__main__":
    unittest.main()
