"""翻译服务模块 — translators + 阿里巴巴翻译 (国内可用)"""

import translators as ts


class TranslationError(Exception):
    """翻译过程中的自定义异常。"""


# 支持的语言代码映射
_LANG_MAP = {
    "zh": "zh",
    "zh-CN": "zh",
    "ja": "ja",
    "en": "en",
}


def translate(text: str, src: str, dest: str) -> str:
    """使用 translators 库 (阿里巴巴引擎) 翻译文本。

    Args:
        text: 待翻译的文本。
        src:  源语言代码（如 "zh", "zh-CN", "ja"）。
        dest: 目标语言代码（如 "ja", "zh-CN"）。

    Returns:
        翻译后的文本。

    Raises:
        TranslationError: 翻译失败时抛出。
    """
    try:
        src_code = _LANG_MAP.get(src, src)
        dest_code = _LANG_MAP.get(dest, dest)
        result = ts.translate_text(
            text,
            translator="alibaba",
            from_language=src_code,
            to_language=dest_code,
        )
        if not result or not result.strip():
            raise TranslationError("翻译结果为空")
        return result
    except TranslationError:
        raise
    except Exception as exc:
        raise TranslationError(str(exc)) from exc


def detect_language(text: str) -> str | None:
    """基于 Unicode 区块规则检测文本语言。

    规则（按优先级）：
    1. 空字符串 → None
    2. 包含平假名 (U+3040–U+309F) 或片假名 (U+30A0–U+30FF) → "ja"
    3. 包含 CJK 统一汉字 (U+4E00–U+9FFF) 且不含假名 → "zh"
    4. 其他情况 → None

    Args:
        text: 待检测的文本。

    Returns:
        "ja"、 "zh" 或 None。
    """
    if not text:
        return None

    has_hiragana = any("\u3040" <= ch <= "\u309F" for ch in text)
    has_katakana = any("\u30A0" <= ch <= "\u30FF" for ch in text)
    has_cjk = any("\u4E00" <= ch <= "\u9FFF" for ch in text)

    if has_hiragana or has_katakana:
        return "ja"
    if has_cjk:
        return "zh"
    return None
