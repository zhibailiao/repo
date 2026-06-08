# 中日互译工具 / Chinese-Japanese Translator

Flask Web 应用，支持中日双向翻译、语音输入/输出、语法检查与假名标注（furigana）。

## 功能

- **中日双向翻译** — 使用阿里巴巴翻译引擎，自动检测语言方向
- **假名标注（Furigana）** — 日文文本自动标注读音（HTML `<ruby>` 标签）
- **语法检查** — 基础日文语法校对
- **生词本** — PostgreSQL 存储，支持收藏与回顾
- **语音输入/输出** — 浏览器语音识别与 TTS 朗读

## 快速开始

```bash
source .venv/bin/activate
python app.py
```

浏览器打开 `http://localhost:5000`

## 技术栈

- **后端**: Flask (Python 3.12)
- **翻译**: `translators` 库（阿里巴巴引擎）
- **分词**: fugashi + unidic-lite
- **数据库**: PostgreSQL
- **前端**: Jinja2 模板 + 原生 CSS
