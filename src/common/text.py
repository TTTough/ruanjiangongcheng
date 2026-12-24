"""文本处理工具：检索用的分词（英文按词，中文按相邻两字）。"""
import re

_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text):
    """返回检索词列表：英文数字按单词，中文按二元组（单字中文保留单字）。"""
    if not text:
        return []
    tokens = [m.group().lower() for m in _WORD_RE.finditer(text)]
    for m in _CJK_RE.finditer(text):
        run = m.group()
        if len(run) == 1:
            tokens.append(run)
        else:
            for i in range(len(run) - 1):
                tokens.append(run[i:i + 2])
    return tokens
