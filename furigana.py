import fugashi

# 模块级别创建 Tagger（只创建一次，复用）
_tagger = fugashi.Tagger('-Owakati')


def _kata2hira(katakana: str) -> str:
    result = []
    for char in katakana:
        code = ord(char)
        if 0x30A1 <= code <= 0x30F6:
            result.append(chr(code - 96))
        else:
            result.append(char)
    return ''.join(result)


def get_furigana_segments(text: str) -> list[tuple[str, str | None]]:
    """
    对日语文本生成 furigana segments。
    返回 [(表面文字, 假名读音或None)] 列表。
    只有含汉字的 token 才会有读音标注。
    """
    if not text:
        return []

    segments = []
    for word in _tagger(text):
        surface = word.surface
        # 检查是否包含汉字 (CJK Unified Ideographs)
        has_kanji = any('\u4e00' <= c <= '\u9fff' for c in surface)
        if has_kanji and word.feature.kana:
            reading = _kata2hira(word.feature.kana)
            segments.append((surface, reading))
        else:
            segments.append((surface, None))
    return segments


def to_ruby_html(segments: list[tuple[str, str | None]]) -> str:
    """
    将 segments 渲染为 HTML ruby 标签字符串。
    如 <ruby>日本語<rt>にほんご</rt></ruby>
    """
    result = []
    for surface, reading in segments:
        if reading:
            result.append(f'<ruby>{surface}<rt>{reading}</rt></ruby>')
        else:
            result.append(surface)
    return ''.join(result)
