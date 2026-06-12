"""Vosk offline ASR wrapper for Japanese speech recognition."""
import os
import json
import wave
import logging

logger = logging.getLogger(__name__)

# Module-level singleton
_model = None
MODEL_PATH = os.path.join(os.path.dirname(__file__), "vosk-model")


def _load_model():
    """Lazy-load the Vosk model (singleton)."""
    global _model
    if _model is not None:
        return _model
    if not os.path.exists(MODEL_PATH):
        logger.warning("Vosk model not found at %s", MODEL_PATH)
        return None
    try:
        from vosk import Model, KaldiRecognizer
        _model = Model(MODEL_PATH)
        logger.info("Vosk model loaded from %s", MODEL_PATH)
        return _model
    except Exception as e:
        logger.error("Failed to load Vosk model: %s", e)
        return None


def vosk_available():
    """Check if Vosk model is available."""
    return _load_model() is not None


def recognize(wav_data: bytes, lang: str = "ja-JP") -> dict:
    """
    Recognize speech from WAV data using Vosk.
    
    Args:
        wav_data: Raw WAV file bytes (16kHz, 16-bit, mono)
        lang: Language code (only 'ja-JP' is supported)
        
    Returns:
        dict with {"success": True, "text": "..."} or {"success": False, "error": "..."}
    """
    model = _load_model()
    if model is None:
        return {"success": False, "error": "Vosk模型未加载，请检查模型文件是否存在"}
    
    try:
        from vosk import KaldiRecognizer
        
        # Parse WAV header to validate
        if len(wav_data) < 44:
            return {"success": False, "error": "无效的WAV文件"}
        
        # Get sample rate from WAV header
        sample_rate = int.from_bytes(wav_data[24:28], 'little')
        
        # Get PCM data (skip 44-byte WAV header)
        pcm_data = wav_data[44:]
        
        if len(pcm_data) == 0:
            return {"success": False, "error": "空的音频数据"}
        
        rec = KaldiRecognizer(model, sample_rate)
        rec.SetWords(False)
        
        # Feed PCM data in chunks
        rec.AcceptWaveform(pcm_data)
        
        # Get final result
        result_json = rec.FinalResult()
        result = json.loads(result_json)
        
        text = result.get("text", "").strip()
        if not text:
            return {"success": False, "error": "未能识别出语音内容，请重试"}
        
        return {"success": True, "text": text}
        
    except Exception as e:
        logger.error("Vosk recognition error: %s", e)
        return {"success": False, "error": f"语音识别失败: {str(e)}"}
