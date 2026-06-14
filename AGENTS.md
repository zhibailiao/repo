# AGENTS.md — 中日互译工具

Compact repo instructions for OpenCode sessions. Only repo-specific, hard-to-infer facts.

## Project

Flask 单页 Web 应用：中日双向互译 + 日文假名标注（furigana）+ PostgreSQL 生词本。
项目处于早期阶段，会按需扩展功能 —— 添加新功能时先确认与现有模式的契合度。

## Quick Start

```bash
# 虚拟环境已就绪 (uv-managed, Python 3.12, .venv/)
source .venv/bin/activate
python app.py                    # http://localhost:5000  (debug=True)
```

- 依赖装在 `.venv/`，**不要** `pip install` 到系统环境。pyvenv.cfg 显示 `uv = 0.11.16`。
- 数据库连接从 `.env` 读取；缺省值见 `db.py:get_connection()`。

## Module Map

| File | 职责 | 关键导出 |
|------|------|---------|
| `app.py` | Flask 入口、路由、CORS、模板渲染 | `app` |
| `translator.py` | 翻译 + Unicode 区块语言检测 | `translate`, `detect_language`, `TranslationError` |
| `furigana.py` | fugashi 分词 + katakana→hiragana + ruby HTML | `get_furigana_segments`, `to_ruby_html` |
| `asr_tencent.py` | 腾讯云 ASR 封装（日文语音识别） | `recognize` |
| `db.py` | PostgreSQL 连接、表初始化、生词 CRUD | `init_db`, `save_vocab`, `list_vocab` |
| `templates/*.html` | Jinja2 模板（`index.html` / `vocab.html`） | — |
| `static/style.css` | 全局样式 | — |
| `miniprogram/` | 微信小程序前端（WXML+WXSS+JS） | `pages/index/`, `pages/vocab/`, `utils/api.js` |

## HTTP API

| Method | Path | 说明 |
|--------|------|------|
| GET | `/` | 翻译主页 |
| POST | `/translate` | body `{text}`；返回 `translation` + `furigana_html` + `source_lang`/`target_lang` |
| GET | `/vocab` | 生词本页 |
| GET | `/api/vocab` | 生词列表（按 `created_at` 倒序） |
| POST | `/api/vocab` | body `{source_lang, target_lang, source_text, translated_text, furigana_html?}`；返回 `{id}` |

- 所有 API 返回 `{success: bool, ...}`，错误用 `error` 字段。
- CORS：`Access-Control-Allow-Origin: *`（见 `add_cors_headers`）。

## Stack 注意事项（踩坑点）

- **翻译引擎**：`translator.py` 使用 `translators` 库的 `alibaba` 引擎（**不是** `deep-translator` 也不是 `googletrans` —— `.omo/plans/cn-jp-translator.md` 中的早期方案已替换，按代码实际为准）。换引擎会改变网络可达性。
- **日文语音识别**：使用腾讯云 ASR（`asr_tencent.py`），`SentenceRecognition` API，引擎类型 `16k_ja`。凭据从 `TENCENTCLOUD_SECRET_ID` / `TENCENTCLOUD_SECRET_KEY` 环境变量读取。
- **fugashi + unidic-lite**：词典约 250MB，模块级单例 `_tagger` 复用 —— 不要在请求里重新创建 `Tagger()`。
- **不要部署在 Alpine / musl libc**：fugashi 在 musl 上损坏。
- **不要给中文加拼音注音**：仅日文假名（HTML `<ruby>` 标签）。
- **语言检测**：`detect_language()` 是 Unicode 区块规则（平/片假名 → ja，CJK → zh），不是按字符计数统计。混入假名的中日混合文本会判为 ja。
- **DB 表名**：通过 `PG_TABLE_NAME` 环境变量（默认 `cn_jp_words`）。`init_db()` 是幂等的。
- **`.env` 包含明文密码**（`DB_PASSWORD=1438547`）—— 仅本地使用，不要提交到公共仓库。

## 微信小程序

微信小程序代码在 `miniprogram/` 目录下，使用 WXML+WXSS+JS 开发。

### 目录结构
```
miniprogram/
├── project.config.json      # 项目配置（appid 为占位符 wx0000000000000000）
├── app.js                   # 入口，baseUrl = http://localhost:5000
├── app.json                 # 全局配置（无 tabBar）
├── app.wxss                 # 全局样式
├── utils/
│   └── api.js               # API 封装（translate / saveVocab / getVocabList）
└── pages/
    ├── index/               # 翻译页（输入 + 翻译 + 加入生词本）
    │   └── (index.wxml/wxss/js/json)
    └── vocab/               # 生词本页（列表 + 空状态）
        └── (vocab.wxml/wxss/js/json)
```

### 开发须知
- **后端通信**：通过 `utils/api.js` 中的 `wx.request` 调用 Flask API，使用 Promise 封装
- **开发环境**：微信开发者工具中勾选「不校验合法域名、web-view、TLS 版本及 HTTPS 证书」
- **baseUrl**：在 `app.js` 的 `globalData.baseUrl` 中配置，默认 `http://localhost:5000`
- **发布前**：将 `project.config.json` 中的 `appid` 替换为真实小程序的 appid，`baseUrl` 替换为 HTTPS 域名
- **页面跳转**：使用 `wx.navigateTo`，没有 tabBar（避免需要 icon 图片）
- **生词本刷新**：`pages/vocab/vocab.js` 的 `onShow()` 中自动刷新数据

## 约束 / 不要做

无自动化测试、无 CI、无 lint/format/typecheck 配置。**不要**未经讨论就添加：
- 翻译历史记录
- 复制按钮 / TTS 朗读
- 暗色/亮色主题
- 批量翻译、文件导入、多引擎切换
- 输入防抖/实时翻译（当前是按钮提交）
- 用户认证（当前无 auth 概念）

## 添加新功能时的流程

1. 新路由加在 `app.py`；新业务逻辑放独立模块（参考 `translator.py` / `furigana.py` 的纯函数风格）。
2. 前端用 fetch + JSON；错误用 `{success: false, error: "..."}` 形态。
3. DB 改动：更新 `db.py` 表结构 + `init_db()`（保持幂等），并提供对应 API。
4. 自验证：用 `curl` 测 API + Playwright 测 UI；证据可放 `.omo/evidence/`（参考该目录的现有命名 `task-{N}-{slug}.{ext}`）。

## 关键路径

```
.env → db.py:get_connection()
translators.alibaba → translator.translate()
fugashi → furigana.get_furigana_segments() → to_ruby_html()
TENCENTCLOUD_SECRET_* → asr_tencent.recognize()  (Japanese ASR only)
app.py:translate_text() 串联三者
```
