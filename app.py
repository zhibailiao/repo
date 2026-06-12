import os
import subprocess
import tempfile

from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from aip import AipSpeech

load_dotenv()      # 加载 .env 配置（必须在模块导入前）

from translator import translate, detect_language, TranslationError
from furigana import get_furigana_segments, to_ruby_html
from grammar import check_grammar, GrammarCheckError
DB_AVAILABLE = False
try:
    from db import init_db, save_vocab, list_vocab
    if init_db():
        DB_AVAILABLE = True
except Exception:
    pass

app = Flask(__name__)

# ── Baidu ASR client ──
BAIDU_APP_ID = "7844520"
BAIDU_API_KEY = "UknEcfuJwKOjXwSgypGt9kK0"
BAIDU_SECRET_KEY = "Jd16jouI2v7dtqCFIlthsBfBnkpqC6s6"
baidu_asr = AipSpeech(BAIDU_APP_ID, BAIDU_API_KEY, BAIDU_SECRET_KEY)

if not DB_AVAILABLE:
    def save_vocab(*args, **kwargs):
        return None
    def list_vocab(*args, **kwargs):
        return []


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.route("/")
def index():
    return render_template("index.html", db_available=DB_AVAILABLE)


@app.route("/translate", methods=["POST"])
def translate_text():
    try:
        data = request.get_json(force=True)
        text = (data.get("text") or "").strip()

        if not text:
            return jsonify({"success": False, "error": "请输入文本"}), 400

        source_lang = detect_language(text)
        if source_lang is None:
            return jsonify({"success": False, "error": "不支持的语言"}), 400

        if source_lang == "zh":
            translated = translate(text, "zh-CN", "ja")
            segments = get_furigana_segments(translated)
            furigana_html = to_ruby_html(segments)
            return jsonify({
                "success": True,
                "translation": translated,
                "furigana_html": furigana_html,
                "source_lang": "zh",
                "target_lang": "ja",
            })

        if source_lang == "ja":
            translated = translate(text, "ja", "zh-CN")
            segments = get_furigana_segments(text)
            furigana_html = to_ruby_html(segments)
            return jsonify({
                "success": True,
                "translation": translated,
                "furigana_html": furigana_html,
                "source_lang": "ja",
                "target_lang": "zh",
            })

        return jsonify({"success": False, "error": "不支持的语言"}), 400

    except TranslationError:
        return jsonify({"success": False, "error": "翻译服务异常，请稍后重试"}), 502
    except Exception:
        return jsonify({"success": False, "error": "翻译服务异常，请稍后重试"}), 502


@app.route("/grammar-check", methods=["POST"])
def grammar_check():
    """检查日文文本的语法问题（使用 DeepSeek API）。"""
    try:
        data = request.get_json(force=True)
        text = (data.get("text") or "").strip()

        if not text:
            return jsonify({"success": False, "error": "请输入文本"}), 400

        from translator import detect_language
        lang = detect_language(text)
        if lang != "ja":
            return jsonify({"success": False, "error": "语法检查仅支持日文文本"}), 400

        result = check_grammar(text)
        return jsonify({"success": True, **result})
    except GrammarCheckError:
        return jsonify({"success": False, "error": "语法检查服务异常，请稍后重试"}), 502
    except Exception:
        return jsonify({"success": False, "error": "语法检查服务异常，请稍后重试"}), 502


@app.route("/api/vocab", methods=["POST"])
def add_vocab():
    """保存生词到数据库。"""
    if not DB_AVAILABLE:
        return jsonify({"success": False, "error": "数据库未配置"}), 503
    try:
        data = request.get_json(force=True)
        source_lang = data.get("source_lang", "").strip()
        target_lang = data.get("target_lang", "").strip()
        source_text = data.get("source_text", "").strip()
        translated_text = data.get("translated_text", "").strip()
        furigana_html = data.get("furigana_html", "").strip() or None

        if not source_text or not translated_text:
            return jsonify({"success": False, "error": "缺少必要的字段"}), 400

        vocab_id = save_vocab(
            source_lang=source_lang,
            target_lang=target_lang,
            source_text=source_text,
            translated_text=translated_text,
            furigana_html=furigana_html,
        )
        return jsonify({"success": True, "id": vocab_id})
    except Exception:
        return jsonify({"success": False, "error": "保存失败，请检查数据库连接"}), 500


@app.route("/api/vocab", methods=["GET"])
def get_vocab():
    """获取生词列表。"""
    if not DB_AVAILABLE:
        return jsonify({"success": True, "items": []})
    try:
        items = list_vocab()
        return jsonify({"success": True, "items": items})
    except Exception:
        return jsonify({"success": False, "error": "查询失败，请检查数据库连接"}), 500


@app.route("/vocab")
def vocab_page():
    """生词本页面。"""
    return render_template("vocab.html", db_available=DB_AVAILABLE)


@app.route("/api/speech-to-text", methods=["POST"])
def speech_to_text():
    """接收浏览器录音，用百度语音识别转为文字。"""
    try:
        if "audio" not in request.files:
            return jsonify({"success": False, "error": "未接收到音频文件"}), 400

        audio_file = request.files["audio"]
        lang = request.form.get("lang", "zh-CN")

        # 保存上传的 webm 到临时文件
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp_in:
            audio_file.save(tmp_in.name)
            webm_path = tmp_in.name

        pcm_path = webm_path + ".pcm"
        try:
            # 用 ffmpeg 将 webm 转为 PCM (16kHz, 16bit, mono)
            subprocess.run(
                ["ffmpeg", "-y", "-i", webm_path,
                 "-f", "s16le", "-acodec", "pcm_s16le",
                 "-ar", "16000", "-ac", "1", pcm_path],
                capture_output=True, timeout=30, check=True
            )

            # 读取 PCM 文件
            with open(pcm_path, "rb") as f:
                pcm_data = f.read()

            if len(pcm_data) == 0:
                return jsonify({"success": False, "error": "录音为空，请重试"}), 400

            # 百度 ASR 参数
            dev_pid = 1537   # 中文普通话
            if lang == "ja-JP":
                dev_pid = 1637  # 日语

            result = baidu_asr.asr(pcm_data, "pcm", 16000, {"dev_pid": dev_pid})

            if result.get("err_no") == 0:
                text = result["result"][0]
                return jsonify({"success": True, "text": text})
            else:
                err_msg = result.get("err_msg", "未知错误")
                return jsonify({"success": False, "error": f"语音识别失败: {err_msg}"}), 500

        finally:
            # 清理临时文件
            for path in [webm_path, pcm_path]:
                try:
                    os.unlink(path)
                except Exception:
                    pass

    except subprocess.TimeoutExpired:
        return jsonify({"success": False, "error": "音频处理超时"}), 500
    except subprocess.CalledProcessError:
        return jsonify({"success": False, "error": "音频格式转换失败"}), 500
    except Exception as e:
        return jsonify({"success": False, "error": f"语音识别服务异常: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=True)
