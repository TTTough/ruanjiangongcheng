"""M2 关键词打分：统计提问词在资料块中的命中比例。"""


def keyword_score(query_tokens, content):
    """返回 0~1 的关键词得分：命中的不同提问词数 / 提问词总数。"""
    if not query_tokens or not content:
        return 0.0
    unique = set(query_tokens)
    hits = sum(1 for tok in unique if tok in content)
    return hits / len(unique)


def matched_terms(query_tokens, content):
    """返回命中的检索词（去重、按字典序排列），供界面展示命中依据。"""
    if not query_tokens or not content:
        return []
    return sorted({tok for tok in query_tokens if tok in content})
