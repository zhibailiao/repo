import os
from flask import Flask, render_template, request, jsonify, Response
import asyncio
import edge_tts
from dotenv import load_dotenv
from aip import AipSpeech
from vosk_asr import recognize as vosk_recognize
from asr_tencent import recognize as tencent_recognize

load_dotenv()      # 加载 .env 配置（必须在模块导入前）

from translator import translate, detect_language, TranslationError
from furigana import get_furigana_segments, to_ruby_html
from grammar import check_grammar, correct_text, GrammarCheckError
DB_AVAILABLE = False
try:
    from db import init_db, save_vocab, list_vocab
    if init_db():
        DB_AVAILABLE = True
except Exception:
    pass

app = Flask(__name__)

# ── Baidu ASR client ──
_baidu_app_id = os.getenv("BAIDU_APP_ID")
_baidu_api_key = os.getenv("BAIDU_API_KEY")
_baidu_secret_key = os.getenv("BAIDU_SECRET_KEY")
baidu_available = all([_baidu_app_id, _baidu_api_key, _baidu_secret_key])
baidu_asr = AipSpeech(_baidu_app_id, _baidu_api_key, _baidu_secret_key) if baidu_available else None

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
            # Grammar correction for Japanese input (graceful degradation on failure)
            corrected = text
            grammar_issues = []
            try:
                result = correct_text(text)
                corrected = result.get("corrected", text)
                grammar_issues = result.get("issues", [])
            except GrammarCheckError:
                pass  # Fall back to original text

            translated = translate(corrected, "ja", "zh-CN")
            segments = get_furigana_segments(corrected)
            furigana_html = to_ruby_html(segments)
            return jsonify({
                "success": True,
                "translation": translated,
                "furigana_html": furigana_html,
                "source_lang": "ja",
                "target_lang": "zh",
                "corrected_text": corrected,
                "grammar_issues": grammar_issues,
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
    """接收浏览器录音（WAV格式），用百度语音识别转为文字。"""
    try:
        if "audio" not in request.files:
            return jsonify({"success": False, "error": "未接收到音频文件"}), 400

        audio_file = request.files["audio"]
        lang = request.form.get("lang", "zh-CN")

        # Read WAV data directly
        wav_data = audio_file.read()

        if len(wav_data) < 100:
            return jsonify({"success": False, "error": "录音为空，请重试"}), 400
        if lang == "ja-JP":
            result = tencent_recognize(wav_data, lang)
            return jsonify(result)
        else:
            # Use Baidu ASR for Chinese
            if not baidu_available:
                return jsonify({"success": False, "error": "中文语音识别未配置（缺少百度 API 凭据）"}), 503
            dev_pid = 1537
            result = baidu_asr.asr(wav_data, "wav", 16000, {"dev_pid": dev_pid})
            
            if result.get("err_no") == 0:
                text = result["result"][0]
                return jsonify({"success": True, "text": text})
            else:
                err_msg = result.get("err_msg", "未知错误")
                return jsonify({"success": False, "error": f"语音识别失败: {err_msg}"}), 500

    except Exception as e:
        return jsonify({"success": False, "error": f"语音识别服务异常: {str(e)}"}), 500


@app.route("/api/tts", methods=["POST"])
def text_to_speech():
    """服务端 TTS：用 edge-tts 朗读日语文本（返回 MP3 音频）。"""
    try:
        data = request.get_json()
        if not data or "text" not in data:
            return jsonify({"success": False, "error": "缺少 text 参数"}), 400

        text = data["text"]
        lang = data.get("lang", "ja-JP")

        if not text.strip():
            return jsonify({"success": False, "error": "文本为空"}), 400

        async def _synthesize():
            communicate = edge_tts.Communicate(text, voice="ja-JP-NanamiNeural")
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data

        audio_bytes = asyncio.run(_synthesize())

        if not audio_bytes:
            return jsonify({"success": False, "error": "TTS 生成失败"}), 500

        return Response(audio_bytes, mimetype="audio/mpeg")

    except Exception as e:
        app.logger.error(f"TTS error: {e}")
        return jsonify({"success": False, "error": f"TTS 服务异常: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=True)
