"""
豆包 TTS 语音合成模块 - 调用火山引擎豆包语音合成 API
支持 Bearer Token 和 HMAC-SHA256 签名两种认证方式
"""
import os
import json
import hashlib
import hmac
import uuid
import threading
import datetime as dt
from typing import Optional, Callable

import requests

from src.config import config
from src.utils import logger, get_temp_tts_path


class DoubaoTTS:
    """豆包（火山引擎）语音合成客户端"""

    API_HOST = "https://openspeech.bytedance.com"
    TTS_ENDPOINT = "/api/v1/tts"

    VOICE_TYPES = {
        "BV001_streaming": "通用女声",
        "BV002_streaming": "通用男声",
        "BV700_streaming": "灿灿 (女)",
        "BV701_streaming": "炀炀 (男)",
        "BV405_streaming": "甜美少女",
        "BV406_streaming": "温暖男声",
        "BV407_streaming": "知性女声",
        "BV503_streaming": "成熟男声",
    }

    def __init__(self):
        self._lock = threading.Lock()
        self._on_speak_start: Optional[Callable] = None
        self._on_speak_end: Optional[Callable] = None
        self._last_error: str = ""
        self._mixer_ready = False
        try:
            import pygame
            pygame.mixer.init()
            self._mixer_ready = True
            logger.info("音频播放器就绪")
        except Exception as e:
            logger.warning(f"音频播放器初始化失败: {e}")

    def on_speak_start(self, callback: Callable):
        self._on_speak_start = callback

    def on_speak_end(self, callback: Callable):
        self._on_speak_end = callback

    @property
    def last_error(self) -> str:
        return self._last_error

    def _build_params(self, text: str) -> dict:
        app_id = config.get("doubao", "app_id", default="")
        voice_type = config.get("doubao", "voice_type", default="BV700_streaming")
        encoding = config.get("doubao", "encoding", default="mp3")
        speed = config.get("doubao", "speed_ratio", default=1.0)
        volume = config.get("doubao", "volume_ratio", default=1.0)

        return {
            "app": {
                "appid": app_id,
                "token": "placeholder",
                "cluster": "volcano_tts",
            },
            "user": {"uid": "ai_assistor_user"},
            "audio": {
                "voice_type": voice_type,
                "encoding": encoding,
                "speed_ratio": speed,
                "volume_ratio": volume,
                "rate": 24000,
            },
            "request": {
                "reqid": str(uuid.uuid4()),
                "text": text,
                "text_type": "plain",
                "operation": "query",
            },
        }

    def synthesize(self, text: str, output_path: str = None) -> Optional[str]:
        """合成语音，返回音频文件路径"""
        if not text or not text.strip():
            return None
        if output_path is None:
            output_path = get_temp_tts_path()

        self._last_error = ""

        app_id = config.get("doubao", "app_id", default="")
        access_token = config.get("doubao", "access_token", default="")
        access_key = config.get("doubao", "access_key", default="")
        secret_key = config.get("doubao", "secret_key", default="")

        # 尝试 HMAC 签名认证
        if access_key and secret_key:
            logger.info("使用 HMAC-SHA256 签名认证")
            result = self._synthesize_signed(text, output_path, app_id, access_key, secret_key)
            if result:
                return result

        # 尝试 Bearer Token 认证
        if access_token:
            logger.info("使用 Bearer Token 认证")
            result = self._synthesize_token(text, output_path, app_id, access_token)
            if result:
                return result

        if not self._last_error:
            self._last_error = "未配置有效的 API 凭据"
            logger.error(self._last_error)
        return None

    def _synthesize_token(self, text, output_path, app_id, token):
        """Bearer Token 方式"""
        body = self._build_params(text)
        body["app"]["token"] = token

        headers = {
            "Authorization": f"Bearer;{token}",
            "X-Api-App-Key": app_id,
            "X-Api-Access-Key": token,
            "Content-Type": "application/json",
        }
        return self._do_request(body, headers, output_path)

    def _synthesize_signed(self, text, output_path, app_id, access_key, secret_key):
        """HMAC-SHA256 签名方式"""
        body = self._build_params(text)
        body["app"]["token"] = "volcano_tts_default"

        now = dt.datetime.utcnow()
        date_str = now.strftime("%Y%m%dT%H%M%SZ")

        headers = self._volc_sign(
            access_key, secret_key,
            "POST", "/api/v1/tts", "", body,
            "openspeech", "cn-beijing", date_str,
        )
        return self._do_request(body, headers, output_path)

    def _do_request(self, body, headers, output_path):
        """执行 HTTP 请求并解析响应"""
        try:
            url = f"{self.API_HOST}{self.TTS_ENDPOINT}"
            response = requests.post(
                url, json=body, headers=headers, timeout=30,
            )

            if response.status_code != 200:
                err = response.text[:500]
                logger.error(f"TTS HTTP {response.status_code}: {err}")
                try:
                    ed = response.json()
                    self._last_error = f"API Error code={ed.get('code')}: {ed.get('message')}"
                except Exception:
                    self._last_error = f"HTTP {response.status_code}: {err[:120]}"
                logger.error(f"  {self._last_error}")
                return None

            # 200 响应处理
            content_type = response.headers.get("Content-Type", "")
            if "audio" in content_type or "mpeg" in content_type:
                # 直接是二进制音频
                with open(output_path, "wb") as f:
                    f.write(response.content)
            else:
                # JSON 响应，尝试提取 base64 音频
                try:
                    data = response.json()
                    code = data.get("code", -1)
                    if code != 3000:
                        msg = data.get("message", "unknown")
                        self._last_error = f"TTS code={code}: {msg}"
                        logger.error(self._last_error)
                        return None
                    audio_b64 = data.get("data", data.get("audio", ""))
                    if not audio_b64:
                        self._last_error = "TTS 响应中无音频数据"
                        logger.error(self._last_error)
                        return None
                    import base64
                    audio_data = base64.b64decode(audio_b64)
                    with open(output_path, "wb") as f:
                        f.write(audio_data)
                except (json.JSONDecodeError, KeyError):
                    # 不是 JSON，直接保存
                    with open(output_path, "wb") as f:
                        f.write(response.content)

            logger.info(f"TTS 合成完成: {output_path}")
            return output_path

        except requests.RequestException as e:
            self._last_error = f"网络错误: {e}"
            logger.error(f"TTS 请求失败: {e}")
            return None

    def _volc_sign(self, access_key, secret_key, method, uri, query, body,
                   service, region, date_str):
        """火山引擎 V4 HMAC-SHA256 签名"""
        payload = json.dumps(body, separators=(',', ':'))
        payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

        canonical_headers = (
            f"content-type:application/json\n"
            f"host:openspeech.bytedance.com\n"
            f"x-date:{date_str}\n"
        )
        signed_headers = "content-type;host;x-date"

        canonical_request = (
            f"{method}\n{uri}\n{query}\n{canonical_headers}"
            f"\n{signed_headers}\n{payload_hash}"
        )

        now = dt.datetime.strptime(date_str, "%Y%m%dT%H%M%SZ")
        date_short = now.strftime("%Y%m%d")
        credential_scope = f"{date_short}/{region}/{service}/request"
        hashed_req = hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
        string_to_sign = (
            f"HMAC-SHA256\n{date_str}\n{credential_scope}\n{hashed_req}"
        )

        def _sign(key, msg):
            return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

        k_date = _sign(secret_key.encode("utf-8"), date_short)
        k_region = _sign(k_date, region)
        k_service = _sign(k_region, service)
        k_signing = _sign(k_service, "request")
        signature = hmac.new(
            k_signing, string_to_sign.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        auth = (
            f"HMAC-SHA256 Credential={access_key}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )

        return {
            "Content-Type": "application/json",
            "Host": "openspeech.bytedance.com",
            "X-Date": date_str,
            "Authorization": auth,
        }

    def _play_audio(self, file_path: str):
        """后台线程播放音频"""
        if not self._mixer_ready:
            logger.error("音频播放器未就绪，跳过播放")
            self._last_error = "播放器未初始化"
            if self._on_speak_end:
                self._on_speak_end()
            return

        try:
            import pygame
            if self._on_speak_start:
                self._on_speak_start()

            pygame.mixer.music.load(file_path)
            pygame.mixer.music.play()

            logger.info(f"开始播放: {os.path.basename(file_path)}")
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)
            logger.info("播放完毕")

        except Exception as e:
            logger.error(f"音频播放失败: {e}")
            self._last_error = f"播放失败: {e}"
        finally:
            if self._on_speak_end:
                self._on_speak_end()
            try:
                os.remove(file_path)
            except OSError:
                pass

    def speak(self, text: str, block: bool = False) -> bool:
        """朗读文本，返回是否成功"""
        audio_path = self.synthesize(text)
        if audio_path is None:
            logger.warning(f"TTS 合成失败: {self._last_error}")
            return False

        if block:
            self._play_audio(audio_path)
        else:
            thread = threading.Thread(
                target=self._play_audio, args=(audio_path,), daemon=True,
            )
            thread.start()
        return True

    def get_available_voices(self) -> dict:
        return dict(self.VOICE_TYPES)


tts = DoubaoTTS()