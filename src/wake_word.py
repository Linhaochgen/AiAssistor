"""
语音唤醒模块 - 使用 openwakeword 进行关键词检测
"""
import time
import threading
import queue
import numpy as np
from typing import Optional, Callable

import pyaudio

from src.config import config
from src.utils import logger


class WakeWordDetector:
    """语音唤醒检测器"""

    SAMPLE_RATE = 16000
    CHUNK_SIZE = 1280  # 80ms @ 16kHz
    FORMAT = pyaudio.paInt16
    CHANNELS = 1

    def __init__(self):
        self._running = False
        self._model = None
        self._audio: Optional[pyaudio.PyAudio] = None
        self._stream = None
        self._thread: Optional[threading.Thread] = None
        self._callback: Optional[Callable] = None
        self._audio_queue: queue.Queue = queue.Queue()
        self._detected = False

    def on_wake(self, callback: Callable):
        self._callback = callback

    def _load_model(self):
        if self._model is not None:
            return
        try:
            from openwakeword.model import Model
            wake_model = config.get("wake_word", "model", default="hey_jarvis")
            logger.info(f"加载唤醒词模型: {wake_model}")
            self._model = Model(
                wakeword_models=[wake_model],
                inference_framework="onnx",
            )
            logger.info("唤醒词模型加载完成")
        except Exception as e:
            logger.warning(f"唤醒词模型加载失败 ({e})，语音唤醒已禁用")
            logger.warning("请从 https://github.com/dscripka/openWakeWord/releases 下载模型文件")
            self._model = None

    def _audio_callback(self, in_data, frame_count, time_info, status):
        if self._running:
            audio_data = np.frombuffer(in_data, dtype=np.int16)
            self._audio_queue.put(audio_data)
        return (None, pyaudio.paContinue)

    def _detection_loop(self):
        self._load_model()
        if self._model is None:
            logger.warning("唤醒模型不可用，检测线程退出")
            return
        sensitivity = config.get("wake_word", "sensitivity", default=0.5)
        logger.info("唤醒检测已启动，等待唤醒词...")

        while self._running:
            try:
                frames = []
                for _ in range(4):
                    try:
                        frame = self._audio_queue.get(timeout=0.1)
                        frames.append(frame)
                    except queue.Empty:
                        break
                if not frames:
                    time.sleep(0.01)
                    continue
                audio_chunk = np.concatenate(frames)
                prediction = self._model.predict(audio_chunk)
                for model_name, score in prediction.items():
                    if score > sensitivity:
                        logger.info(f"检测到唤醒词! 模型={model_name}, 置信度={score:.3f}")
                        self._detected = True
                        if self._callback:
                            threading.Thread(target=self._callback, daemon=True).start()
                        time.sleep(1.5)
                        self._detected = False
            except Exception as e:
                logger.error(f"检测循环异常: {e}")
                time.sleep(0.1)

    def start(self):
        if self._running:
            return
        self._running = True
        self._audio = pyaudio.PyAudio()
        self._stream = self._audio.open(
            format=self.FORMAT, channels=self.CHANNELS,
            rate=self.SAMPLE_RATE, input=True,
            frames_per_buffer=self.CHUNK_SIZE,
            stream_callback=self._audio_callback,
        )
        self._thread = threading.Thread(
            target=self._detection_loop, daemon=True, name="wake-word-detector",
        )
        self._thread.start()
        logger.info("语音唤醒已启动")

    def stop(self):
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None
        if self._audio:
            self._audio.terminate()
            self._audio = None
        self._model = None
        logger.info("语音唤醒已停止")

    def is_running(self) -> bool:
        return self._running

    def consume_audio_queue(self) -> Optional[np.ndarray]:
        frames = []
        try:
            while True:
                frames.append(self._audio_queue.get_nowait())
        except queue.Empty:
            pass
        if frames:
            return np.concatenate(frames)
        return None


class AudioRecorder:
    """音频录制器 - 使用 silero-vad 神经网络进行语音活动检测"""

    SAMPLE_RATE = 16000
    CHUNK_SIZE = 512   # 32ms @ 16kHz (silero-vad 推荐)
    FORMAT = pyaudio.paInt16
    CHANNELS = 1

    def __init__(self):
        self._audio: Optional[pyaudio.PyAudio] = None
        self._vad_model = None

    def _get_vad(self):
        if self._vad_model is None:
            from silero_vad import load_silero_vad
            logger.info("加载 silero-vad 模型...")
            self._vad_model = load_silero_vad()
            logger.info("silero-vad 就绪")
        return self._vad_model

    def record(self, duration: float = 10.0, max_silence: float = 5.0,
               on_progress: Callable = None) -> np.ndarray:
        """
        录制音频，使用神经网络 VAD 检测语音结束。
        - duration: 最大录制时长（秒）
        - max_silence: 最长静音时间（秒），超过后自动停止
        - on_progress(level, elapsed, speaking): 进度回调
            level: 0.0-1.0 音量
            elapsed: 已录制秒数
            speaking: 是否在说话
        """
        vad = self._get_vad()
        self._audio = pyaudio.PyAudio()
        stream = self._audio.open(
            format=self.FORMAT, channels=self.CHANNELS,
            rate=self.SAMPLE_RATE, input=True,
            frames_per_buffer=self.CHUNK_SIZE,
        )

        logger.info(f"开始录音 (最长 {duration}s, 静音超时 {max_silence}s)...")
        frames = []
        silent_frames = 0
        max_silent_frames = int(max_silence * self.SAMPLE_RATE / self.CHUNK_SIZE)
        max_frames = int(duration * self.SAMPLE_RATE / self.CHUNK_SIZE)
        has_speech = False  # 是否检测到过语音
        speech_start_frame = 0
        min_speech_frames = int(0.3 * self.SAMPLE_RATE / self.CHUNK_SIZE)  # 最少 0.3 秒语音

        for i in range(max_frames):
            data = stream.read(self.CHUNK_SIZE, exception_on_overflow=False)
            frames.append(data)

            # 计算音量
            chunk = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
            rms = np.sqrt(np.mean(chunk ** 2))
            level = min(1.0, rms * 10)

            # silero-vad 语音检测
            try:
                speech_prob = vad(chunk, self.SAMPLE_RATE).item()
            except Exception:
                speech_prob = 0.5 if rms > 0.02 else 0.0

            is_speaking = speech_prob > 0.5
            elapsed = (i + 1) * self.CHUNK_SIZE / self.SAMPLE_RATE

            if on_progress:
                on_progress(level, elapsed, is_speaking)

            if is_speaking:
                silent_frames = 0
                if not has_speech:
                    has_speech = True
                    speech_start_frame = i
            else:
                silent_frames += 1

            # 检测到语音后，连续静音超过阈值则停止
            if has_speech and silent_frames > max_silent_frames:
                logger.info(f"静音 {max_silence}s，停止录音")
                break

        stream.stop_stream()
        stream.close()
        self._audio.terminate()
        self._audio = None

        # 裁剪掉开头和结尾的静音
        audio_data = np.frombuffer(b"".join(frames), dtype=np.int16)
        if has_speech and speech_start_frame > 0:
            audio_data = audio_data[speech_start_frame * self.CHUNK_SIZE:]

        duration_actual = len(audio_data) / self.SAMPLE_RATE
        logger.info(f"录音完成: {duration_actual:.1f}s")

        return audio_data

    def record_streaming(self, duration=10.0, max_silence=5.0,
                         on_progress=None, on_chunk=None):
        """流式录制 + 实时回调（用于增量 ASR），on_chunk(audio, is_speech)"""
        vad = self._get_vad()
        self._audio = pyaudio.PyAudio()
        stream = self._audio.open(
            format=self.FORMAT, channels=self.CHANNELS,
            rate=self.SAMPLE_RATE, input=True,
            frames_per_buffer=self.CHUNK_SIZE,
        )
        logger.info(f"流式录音 (最长 {duration}s)...")
        frames, silent_frames = [], 0
        max_silent = int(max_silence * self.SAMPLE_RATE / self.CHUNK_SIZE)
        max_frames = int(duration * self.SAMPLE_RATE / self.CHUNK_SIZE)
        has_speech, speech_start, last_cb = False, 0, 0
        cb_interval = int(1.0 * self.SAMPLE_RATE / self.CHUNK_SIZE)

        for i in range(max_frames):
            data = stream.read(self.CHUNK_SIZE, exception_on_overflow=False)
            frames.append(data)
            chunk = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
            rms = np.sqrt(np.mean(chunk ** 2))
            level = min(1.0, rms * 10)
            try:
                sp = vad(chunk, self.SAMPLE_RATE).item()
            except Exception:
                sp = 0.5 if rms > 0.02 else 0.0
            speaking = sp > 0.5
            if on_progress:
                on_progress(level, (i + 1) * self.CHUNK_SIZE / self.SAMPLE_RATE, speaking)
            if speaking:
                silent_frames = 0
                if not has_speech:
                    has_speech, speech_start = True, i
            else:
                silent_frames += 1
            if on_chunk and has_speech and (i - last_cb) >= cb_interval:
                on_chunk(np.frombuffer(b"".join(frames), dtype=np.int16), True)
                last_cb = i
            if has_speech and silent_frames > max_silent:
                break

        stream.stop_stream(); stream.close()
        self._audio.terminate(); self._audio = None
        audio_data = np.frombuffer(b"".join(frames), dtype=np.int16)
        if on_chunk and has_speech:
            on_chunk(audio_data, False)
        logger.info(f"流式录音完成: {len(audio_data) / self.SAMPLE_RATE:.1f}s")
        return audio_data

    def record_fixed(self, duration: float = 5.0) -> np.ndarray:
        self._audio = pyaudio.PyAudio()
        stream = self._audio.open(
            format=self.FORMAT, channels=self.CHANNELS,
            rate=self.SAMPLE_RATE, input=True,
            frames_per_buffer=self.CHUNK_SIZE,
        )
        logger.info(f"固定录音 {duration}s...")
        frames = []
        num_chunks = int(duration * self.SAMPLE_RATE / self.CHUNK_SIZE)
        for _ in range(num_chunks):
            data = stream.read(self.CHUNK_SIZE, exception_on_overflow=False)
            frames.append(data)
        stream.stop_stream()
        stream.close()
        self._audio.terminate()
        self._audio = None
        return np.frombuffer(b"".join(frames), dtype=np.int16)


wake_detector = WakeWordDetector()
audio_recorder = AudioRecorder()
