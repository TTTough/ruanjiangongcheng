"""M1 文档解析：把上传的课程资料转成 [(页码, 文本), ...]。"""
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SUPPORTED_TYPES = {".txt": "txt", ".md": "md", ".docx": "docx", ".pdf": "pdf"}


class ParseError(Exception):
    """解析失败（类型不支持、文件损坏、无文本层等）。"""


def detect_type(filename):
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_TYPES:
        raise ParseError("不支持的文件类型：%s（支持 txt / md / docx / pdf）" % (suffix or "无扩展名"))
    return SUPPORTED_TYPES[suffix]


def parse_file(path):
    """解析文件，返回 [(page_no, text), ...]。"""
    p = Path(path)
    file_type = detect_type(p.name)
    if file_type in ("txt", "md"):
        return [(1, p.read_text(encoding="utf-8", errors="ignore"))]
    if file_type == "docx":
        return _parse_docx(p)
    return _parse_pdf(p)


def _parse_docx(p):
    try:
        with zipfile.ZipFile(p) as z:
            xml_bytes = z.read("word/document.xml")
    except Exception as exc:
        raise ParseError("文件损坏或不是有效的 docx") from exc
    root = ET.fromstring(xml_bytes)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paras = []
    for para in root.findall(".//w:p", ns):
        texts = [t.text or "" for t in para.findall(".//w:t", ns)]
        if texts:
            paras.append("".join(texts))
    text = "\n".join(paras).strip()
    if not text:
        raise ParseError("docx 中没有可提取的文本")
    return [(1, text)]


def _parse_pdf(p):
    try:
        import pymupdf
    except ImportError:
        raise ParseError("未安装 PDF 解析组件 pymupdf")
    try:
        doc = pymupdf.open(str(p))
    except Exception as exc:
        raise ParseError("文件损坏或不是有效的 PDF") from exc
    pages = []
    for page_no, page in enumerate(doc, start=1):
        pages.append((page_no, page.get_text() or ""))
    doc.close()
    if not any(text.strip() for _, text in pages):
        raise ParseError("无文本层（可能是扫描版 PDF），本系统不处理扫描版")
    return pages
