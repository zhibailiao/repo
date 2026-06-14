"""腾讯云 ASR 封装 — SentenceRecognition (一句话识别)"""
import os
import base64
import logging

logger = logging.getLogger(__name__)

# 模块级单例 client（延迟初始化）
_client = None


def _get_client():
    global _client
    if _client is not None:
        return _client
    secret_id = os.getenv("TENCENTCLOUD_SECRET_ID")
    secret_key = os.getenv("TENCENTCLOUD_SECRET_KEY")
    if not secret_id or not secret_key:
        return None
    from tencentcloud.common import credential
    from tencentcloud.asr.v20190614 import asr_client
    cred = credential.Credential(secret_id, secret_key)
    _client = asr_client.AsrClient(cred, "ap-shanghai")
    return _client


def recognize(wav_data: bytes, lang: str = "ja-JP") -> dict:
    """使用腾讯云 ASR 识别语音。

    Args:
        wav_data: WAV 音频数据 (16kHz, 16-bit, mono)
        lang: 语言代码 (仅 ja-JP 有效，忽略其他值)

    Returns:
        {"success": True, "text": "..."} 或 {"success": False, "error": "..."}
    """
    client = _get_client()
    if client is None:
        return {"success": False, "error": "语音识别未配置（缺少腾讯云 API 凭据）"}

    try:
        from tencentcloud.asr.v20190614 import models
        from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException

        req = models.SentenceRecognitionRequest()
        req.EngSerViceType = "16k_ja"
        req.SourceType = 1
        req.VoiceFormat = "wav"
        req.Data = base64.b64encode(wav_data).decode("utf-8")
        req.DataLen = len(wav_data)
        req.ProjectId = 0
        req.SubServiceType = 2

        resp = client.SentenceRecognition(req)
        text = resp.Result.strip()

        if not text:
            return {"success": False, "error": "未能识别出语音内容，请重试"}

        return {"success": True, "text": text}

    except TencentCloudSDKException as e:
        logger.error("Tencent ASR error: %s", e)
        return {"success": False, "error": f"语音识别服务异常: {e.message}"}
    except Exception as e:
        logger.error("Tencent ASR unexpected error: %s", e)
        return {"success": False, "error": f"语音识别服务异常: {str(e)}"}
