"""M2 检索测试：关键词、语义、混合排序。"""
import tempfile
import unittest
from pathlib import Path

from src.common.db import connect
from src.kb import service
from src.retrieval import ranker


class TestRetrieval(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.course_id = service.create_course(self.conn, "CS101", "深度学习")
        a = Path(self.tmp.name) / "a.txt"
        a.write_text("梯度消失是深度网络训练中的常见问题，可用残差连接缓解。", encoding="utf-8")
        b = Path(self.tmp.name) / "b.txt"
        b.write_text("卷积神经网络适合处理图像分类任务。", encoding="utf-8")
        service.upload_material(self.conn, self.course_id, a)
        service.upload_material(self.conn, self.course_id, b)

    def test_relevant_chunk_ranked_first(self):
        results = ranker.hybrid_search(self.conn, self.course_id, "梯度消失怎么办")
        self.assertGreater(len(results), 0)
        self.assertIn("梯度消失", results[0]["content"])
        self.assertGreater(results[0]["score"], 0)

    def test_unrelated_query_returns_empty(self):
        results = ranker.hybrid_search(self.conn, self.course_id, "今天食堂吃什么")
        self.assertEqual([], results)

    def test_top_k_limit(self):
        results = ranker.hybrid_search(self.conn, self.course_id, "网络", top_k=1)
        self.assertLessEqual(len(results), 1)


    def test_matched_terms_included(self):
        results = ranker.hybrid_search(self.conn, self.course_id, "梯度消失")
        self.assertIn("梯度", results[0]["matched_terms"])

    def test_min_score_filters_results(self):
        results = ranker.hybrid_search(self.conn, self.course_id, "梯度消失", min_score=0.9)
        self.assertEqual([], results)


if __name__ == "__main__":
    unittest.main()
