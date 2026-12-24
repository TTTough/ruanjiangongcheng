"""M1 知识库测试：解析、切分、索引、知识库状态。"""
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.common.db import connect
from src.kb import chunker, parser, service

try:
    import pymupdf
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False


def _make_docx(path, text):
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>" + text + "</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


class TestParser(unittest.TestCase):
    def test_txt_parse(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "lesson.txt"
            p.write_text("梯度消失是深度网络训练中的常见问题。", encoding="utf-8")
            pages = parser.parse_file(p)
            self.assertEqual(1, len(pages))
            self.assertEqual(1, pages[0][0])
            self.assertIn("梯度消失", pages[0][1])

    def test_unsupported_type_raises(self):
        with self.assertRaises(parser.ParseError):
            parser.detect_type("slides.exe")

    def test_docx_parse(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "lesson.docx"
            _make_docx(p, "反向传播用于计算梯度。")
            pages = parser.parse_file(p)
            self.assertIn("反向传播", pages[0][1])

    @unittest.skipUnless(HAS_PYMUPDF, "未安装 pymupdf")
    def test_pdf_parse(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "lesson.pdf"
            doc = pymupdf.open()
            page = doc.new_page()
            page.insert_text((72, 72), "Gradient vanishing problem in deep networks")
            doc.save(str(p))
            doc.close()
            pages = parser.parse_file(p)
            self.assertGreaterEqual(len(pages), 1)
            self.assertIn("Gradient", pages[0][1])


class TestChunker(unittest.TestCase):
    def test_short_text_single_chunk(self):
        chunks = chunker.chunk_pages([(1, "短文本")], max_len=100, overlap=10)
        self.assertEqual(1, len(chunks))
        self.assertEqual(1, chunks[0]["page_no"])

    def test_long_text_splits(self):
        text = "。".join(["这是第%d句测试内容，用来验证切分逻辑是否正确" % i for i in range(1, 31)]) + "。"
        chunks = chunker.chunk_pages([(2, text)], max_len=60, overlap=10)
        self.assertGreater(len(chunks), 1)
        for c in chunks:
            self.assertLessEqual(c["char_len"], 60)
            self.assertEqual(2, c["page_no"])
        self.assertEqual(list(range(len(chunks))), [c["seq"] for c in chunks])


class TestService(unittest.TestCase):
    def setUp(self):
        self.conn = connect(":memory:")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_create_course_and_duplicate(self):
        cid = service.create_course(self.conn, "CS101", "机器学习")
        self.assertGreater(cid, 0)
        with self.assertRaises(service.KbError):
            service.create_course(self.conn, "CS101", "机器学习")

    def test_upload_material_indexes_chunks(self):
        cid = service.create_course(self.conn, "CS101", "机器学习")
        p = Path(self.tmp.name) / "week1.txt"
        p.write_text("梯度消失是深度网络训练中的常见问题。", encoding="utf-8")
        mid, status, err = service.upload_material(self.conn, cid, p)
        self.assertEqual("已索引", status)
        self.assertIsNone(err)
        chunk_count = self.conn.execute("SELECT COUNT(*) c FROM chunks WHERE material_id = ?", (mid,)).fetchone()["c"]
        self.assertGreater(chunk_count, 0)
        term_count = self.conn.execute("SELECT COUNT(*) c FROM chunk_terms").fetchone()["c"]
        self.assertGreater(term_count, 0)

    def test_duplicate_filename_rejected(self):
        cid = service.create_course(self.conn, "CS101", "机器学习")
        p = Path(self.tmp.name) / "week1.txt"
        p.write_text("内容", encoding="utf-8")
        service.upload_material(self.conn, cid, p)
        with self.assertRaises(service.KbError):
            service.upload_material(self.conn, cid, p)

    def test_enable_kb_requires_indexed_material(self):
        cid = service.create_course(self.conn, "CS101", "机器学习")
        with self.assertRaises(service.KbError):
            service.set_kb_status(self.conn, cid, "启用")
        p = Path(self.tmp.name) / "week1.txt"
        p.write_text("梯度消失是深度网络训练中的常见问题。", encoding="utf-8")
        service.upload_material(self.conn, cid, p)
        service.set_kb_status(self.conn, cid, "启用")
        row = self.conn.execute("SELECT kb_status FROM courses WHERE id = ?", (cid,)).fetchone()
        self.assertEqual("启用", row["kb_status"])


if __name__ == "__main__":
    unittest.main()
