"""M3 引用构造：把检索到的资料块转成可溯源的引用条目。"""


def build_citations(chunks):
    """返回 [{seq, chunk_id, material_name, page_no, excerpt}, ...]。"""
    out = []
    for i, ch in enumerate(chunks, start=1):
        out.append({
            "seq": i,
            "chunk_id": ch.get("chunk_id"),
            "material_name": ch.get("material_name", ""),
            "page_no": ch.get("page_no", 1),
            "excerpt": (ch.get("content") or "")[:120],
        })
    return out
