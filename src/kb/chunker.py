"""M1 资料切分：把解析后的文本按规则切成资料块，保留页码定位信息。"""
import re

_SENTENCE_RE = re.compile(r"[^。！？；!?;\n]+[。！？；!?;]?")
_WS_RE = re.compile(r"\s+")


def chunk_pages(pages, max_len=500, overlap=50):
    """把 [(page_no, text)] 切成资料块列表。

    返回 [{"seq": 序号, "page_no": 页码, "content": 文本, "char_len": 长度}, ...]
    """
    chunks = []
    seq = 0
    for page_no, text in pages:
        for content in _chunk_one_page(text, max_len, overlap):
            chunks.append({
                "seq": seq,
                "page_no": page_no,
                "content": content,
                "char_len": len(content),
            })
            seq += 1
    return chunks


def _chunk_one_page(text, max_len, overlap):
    text = _WS_RE.sub(" ", text or "").strip()
    if not text:
        return []
    if len(text) <= max_len:
        return [text]

    sentences = [s.strip() for s in _SENTENCE_RE.findall(text) if s.strip()]
    chunks = []
    buf = ""
    for sent in sentences:
        if buf and len(buf) + len(sent) > max_len:
            chunks.append(buf.strip())
            tail = buf[-overlap:] if overlap > 0 else ""
            buf = (tail + " " + sent).strip() if tail else sent
        else:
            buf = (buf + " " + sent).strip() if buf else sent
    if buf:
        chunks.append(buf.strip())
    return [c for c in chunks if c]
