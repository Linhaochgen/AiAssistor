"""
语音识别 (ASR) 模块 - 使用 faster-whisper 本地识别
"""
import os
import tempfile
import threading
import wave
import numpy as np
from typing import Optional, Callable

from src.config import config
from src.utils import logger, get_temp_audio_path


class WhisperASR:
    """基于 faster-whisper 的语音识别"""

    def __init__(self):
        self._model = None
        self._model_name: Optional[str] = None
        self._lock = threading.Lock()

    def _get_model(self):
        """懒加载模型"""
        model_name = config.get("asr", "model", default="base")
        device = config.get("asr", "device", default="auto")
        language = config.get("asr", "language", default="zh")

        if self._model is not None and self._model_name == model_name:
            return self._model

        with self._lock:
            if self._model is not None and self._model_name == model_name:
                return self._model

            from faster_whisper import WhisperModel

            # 自动选择设备和计算类型
            if device == "auto":
                try:
                    import torch
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                except ImportError:
                    device = "cpu"

            compute_type = "float16" if device == "cuda" else "int8"

            logger.info(f"加载 Whisper 模型: {model_name}, device={device}, compute={compute_type}")
            self._model = WhisperModel(
                model_name,
                device=device,
                compute_type=compute_type,
            )
            self._model_name = model_name
            return self._model

    def transcribe_file(self, audio_file: str) -> str:
        """识别音频文件，返回文本"""
        model = self._get_model()
        language = config.get("asr", "language", default="zh")

        try:
            segments, info = model.transcribe(
                audio_file,
                language=language,
                beam_size=5,
                vad_filter=True,
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                ),
            )

            text = " ".join(seg.text for seg in segments)
            logger.info(f"ASR 识别结果: {text}")
            return text.strip()

        except Exception as e:
            logger.error(f"Whisper 识别失败: {e}")
            return ""

    def transcribe_audio_data(self, audio_data: np.ndarray, sample_rate: int = 16000) -> str:
        """识别 numpy 音频数据"""
        # 写入临时文件
        temp_path = get_temp_audio_path("asr_temp")
        try:
            self._save_wav(temp_path, audio_data, sample_rate)
            return self.transcribe_file(temp_path)
        finally:
            try:
                os.remove(temp_path)
            except OSError:
                pass

    @staticmethod
    def _save_wav(file_path: str, audio_data: np.ndarray, sample_rate: int):
        """保存 numpy 数组为 WAV 文件"""
        # 确保是 int16 格式
        if audio_data.dtype != np.int16:
            audio_data = (audio_data * 32767).astype(np.int16)

        with wave.open(file_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(audio_data.tobytes())


class ASREngine:
    """ASR 引擎统一接口"""

    def __init__(self):
        self._whisper = WhisperASR()
        self._engine = config.get("asr", "engine", default="whisper")

    def transcribe(self, audio_file_or_data, sample_rate: int = 16000) -> str:
        """统一的识别接口"""
        if isinstance(audio_file_or_data, str):
            return self._whisper.transcribe_file(audio_file_or_data)
        else:
            return self._whisper.transcribe_audio_data(audio_file_or_data, sample_rate)

    def reload_model(self):
        """重新加载模型（切换模型后调用）"""
        self._whisper._model = None
        self._whisper._model_name = None


# 全局实例
asr_engine = ASREngine()
