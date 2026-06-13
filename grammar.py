"""语法检查模块 — DeepSeek API 日文语法分析"""

import os
import json
from openai import OpenAI


class GrammarCheckError(Exception):
    """语法检查过程中的自定义异常。"""


# ---- 模块级常量 ----
_DEEPSEEK_MODEL = "deepseek-v4-flash"
_MAX_INPUT_LENGTH = 4000

_SYSTEM_PROMPT = """你是一个专业的日语语法检查助手。
检查以下方面：
1. 助词使用（は/が/を/に/で/へ/と 等）是否正确
2. 动词活用是否正确
3. 形容词活用是否正确
4. です/ます体与简体混用
5. 敬语使用是否恰当
6. 格助词遗漏或多用
7. 其他常见语法错误

返回 JSON 格式（仅 JSON，无其他内容）：
{"issues": [{"type": "错误类型", "message": "问题描述", "suggestion": "修改建议"}]}

如果没有语法问题，返回 {"issues": []}
"""

_CORRECT_SYSTEM_PROMPT = """你是一个专业的日语语法校正助手。
检查并纠正日文文本中的语法错误。

检查以下方面：
1. 助词使用（は/が/を/に/で/へ/と 等）是否正确
2. 动词活用是否正确
3. 形容词活用是否正确
4. です/ます体与简体混用
5. 敬语使用是否恰当
6. 格助词遗漏或多用
7. 其他常见语法错误

返回 JSON 格式（仅 JSON，无其他内容）：
{"corrected": "校正后的完整文本", "issues": [{"type": "错误类型", "message": "问题描述", "suggestion": "修改建议"}]}

如果没有语法问题，corrected 字段返回原文，issues 返回空数组。
"""


def check_grammar(text: str) -> dict:
    """使用 DeepSeek API 检查日文文本的语法。

    Args:
        text: 待检查的日文文本。

    Returns:
        字典，格式: {"issues": [{"type": str, "message": str, "suggestion": str}, ...]}

    Raises:
        GrammarCheckError: API Key 缺失、API 错误、JSON 解析失败等。
    """
    # 1. 读取并验证 API Key（运行时读取，不依赖模块加载顺序）
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise GrammarCheckError("语法检查服务未配置（缺少 DEEPSEEK_API_KEY）")

    # 2. 文本长度截断
    if len(text) > _MAX_INPUT_LENGTH:
        text = text[:_MAX_INPUT_LENGTH]

    # 3. 调用 DeepSeek API
    try:
        client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com",
            timeout=30,
        )

        response = client.chat.completions.create(
            model=_DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0.0,
            max_tokens=1000,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        if not content:
            raise GrammarCheckError("语法检查服务返回为空")

        result = json.loads(content)

        # 验证结果结构
        if not isinstance(result, dict) or "issues" not in result:
            raise GrammarCheckError("语法检查服务返回格式异常")

        # 确保 issues 是列表
        if not isinstance(result["issues"], list):
            result["issues"] = []

        return result

    except json.JSONDecodeError:
        raise GrammarCheckError("语法检查服务返回格式异常")
    except GrammarCheckError:
        raise
    except Exception as exc:
        raise GrammarCheckError(f"语法检查服务异常: {str(exc)}")


def correct_text(text: str) -> dict:
    """使用 DeepSeek API 自动校正日文文本的语法错误。

    Args:
        text: 待校正的日文文本。

    Returns:
        字典，格式: {"corrected": str, "issues": [{"type": str, "message": str, "suggestion": str}, ...]}
        如果没有语法错误，corrected 返回原文，issues 为空列表。

    Raises:
        GrammarCheckError: API Key 缺失、API 错误、JSON 解析失败等。
    """
    # 1. 读取并验证 API Key（运行时读取，不依赖模块加载顺序）
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise GrammarCheckError("语法校正服务未配置（缺少 DEEPSEEK_API_KEY）")

    # 2. 文本长度截断
    if len(text) > _MAX_INPUT_LENGTH:
        text = text[:_MAX_INPUT_LENGTH]

    # 3. 调用 DeepSeek API
    try:
        client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com",
            timeout=30,
        )

        response = client.chat.completions.create(
            model=_DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": _CORRECT_SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0.0,
            max_tokens=1000,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        if not content:
            raise GrammarCheckError("语法校正服务返回为空")

        result = json.loads(content)

        # 验证结果结构
        if not isinstance(result, dict) or "corrected" not in result:
            raise GrammarCheckError("语法校正服务返回格式异常")

        # 确保 issues 是列表
        if not isinstance(result.get("issues"), list):
            result["issues"] = []

        return result

    except json.JSONDecodeError:
        raise GrammarCheckError("语法校正服务返回格式异常")
    except GrammarCheckError:
        raise
    except Exception as exc:
        raise GrammarCheckError(f"语法校正服务异常: {str(exc)}")
