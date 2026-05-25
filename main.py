"""
AiAssistor - 桌面AI助手 主程序入口

功能流程:
  语音唤醒 → 录音 → ASR识别 → codewhale CLI 处理 → 豆包TTS朗读
  文本输入 → codewhale CLI 处理 → TTS朗读

UI 组件:
  - WakeWindow: 圆形呼吸灯悬浮窗（待机/聆听/思考/说话四种状态）
  - ChatWindow: 完整对话窗口
  - SettingsWindow: API/音色/唤醒词配置
"""
import os
import sys
import subprocess
import threading
import time
import tkinter as tk

import customtkinter as ctk

from src.config import config
from src.gui.styles import Colors, Fonts
from src.gui.wake_ui import WakeWindow
from src.gui.main_window import ChatWindow
from src.gui.settings import SettingsWindow
from src.tts import tts
from src.asr import asr_engine
from src.wake_word import wake_detector, audio_recorder
from src.utils import logger


# ============================================================
# 主应用类
# ============================================================

class AiAssistorApp:
    """应用主控制器 - 协调所有模块和UI"""

    def __init__(self):
        # --- 加载配置 ---
        config.load()
        logger.info("AiAssistor 启动中...")

        # --- 自定义主题 ---
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # --- 创建隐藏根窗口 ---
        self._root = ctk.CTk()
        self._root.withdraw()
        self._root.title("AiAssistor")

        # --- 状态 ---
        self._is_processing = False
        self._lock = threading.Lock()

        # --- 创建UI ---
        self._wake_window: WakeWindow = None
        self._chat_window: ChatWindow = None
        self._settings_window: SettingsWindow = None

        self._create_windows()

        # --- 设置TTS回调 ---
        tts.on_speak_start(self._on_tts_start)
        tts.on_speak_end(self._on_tts_end)

        # --- 启动语音唤醒 ---
        self._start_wake_detection()

        # --- 注册快捷键 ---
        self._register_hotkeys()

        logger.info("AiAssistor 就绪")

    # ============================================================
    # 窗口管理
    # ============================================================

    def _create_windows(self):
        """创建所有窗口"""
        self._wake_window = WakeWindow(
            on_click=self._on_wake_window_click,
            on_settings=self.show_settings,
        )

        self._chat_window = ChatWindow(
            on_send_text=self.handle_text_input,
            on_start_voice=self.handle_voice_input,
        )
        self._chat_window.withdraw()

    def show_chat(self):
        """显示对话窗口"""
        self._chat_window.deiconify()
        self._chat_window.lift()
        self._chat_window.focus_force()

    def show_settings(self):
        """显示设置窗口"""
        if self._settings_window is not None and self._settings_window.winfo_exists():
            self._settings_window.lift()
            self._settings_window.focus_force()
            return

        self._settings_window = SettingsWindow(on_save=self._on_settings_saved)

    def _on_settings_saved(self):
        """设置保存后的回调"""
        logger.info("设置已更新")
        # 如果唤醒模型变更，重启检测器
        # (简化处理：需要手动重启应用)

    # ============================================================
    # 交互入口
    # ============================================================

    def _on_wake_window_click(self):
        """点击唤醒悬浮窗 → 显示对话窗口"""
        self.show_chat()

    def _on_wake_word_detected(self):
        """语音唤醒检测到 → 自动语音对话"""
        if not self._acquire_processing():
            return

        try:
            # 更新状态
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'listening'))
            self.show_chat()

            # 录音（silero-vad + 5s 静音超时）
            audio = audio_recorder.record(duration=10.0, max_silence=5.0)

            # 检查是否录到有效语音
            if audio is None or len(audio) < 16000:  # 少于1秒
                logger.info("未检测到有效语音")
                self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))
                return

            # ASR
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'thinking'))
            text = asr_engine.transcribe(audio, 16000)

            if not text or not text.strip():
                logger.info("语音识别为空")
                self._chat_window.set_ai_reply("抱歉，我没有听清，可以再说一遍吗？")
                self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))
                return

            logger.info(f"识别结果: {text}")

            # 显示用户消息
            self._chat_window.add_user_message(text)

            # codewhale 处理
            self._process_codewhale(text)

        except Exception as e:
            logger.error(f"语音对话流程异常: {e}")
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))
        finally:
            self._release_processing()

    def handle_text_input(self, text: str):
        """处理文本输入（从对话窗口发送按钮触发）"""
        if not text or not text.strip():
            return
        if not self._acquire_processing():
            return

        try:
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'thinking'))
            self._process_codewhale(text)
        except Exception as e:
            logger.error(f"文本对话异常: {e}")
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))
        finally:
            self._release_processing()

    def handle_voice_input(self):
        """处理语音输入（流式 ASR + 实时转录）"""
        if not self._acquire_processing():
            self._chat_window.show_voice_idle()
            return

        try:
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'listening'))
            self._chat_window.show_listening()
            # 开始转录气泡
            self._chat_window.start_transcription()

            last_text = ""
            def record_progress(level, elapsed, speaking):
                self._chat_window.update_recording(elapsed, level, speaking)

            def on_chunk(audio_data, is_speech):
                nonlocal last_text
                if len(audio_data) < 8000:
                    return
                text = asr_engine.transcribe(audio_data, 16000)
                if text and text.strip() and text != last_text:
                    last_text = text
                    self._chat_window.update_transcription(text)

            audio = audio_recorder.record_streaming(
                duration=10.0, max_silence=5.0,
                on_progress=record_progress, on_chunk=on_chunk,
            )

            self._chat_window.show_recording()
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'thinking'))

            # 最终识别
            if len(audio) < 8000:
                self._chat_window.set_ai_reply("我没有听到声音，请再试一次。")
                self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))
                self._chat_window.show_voice_idle()
                return

            text = asr_engine.transcribe(audio, 16000)
            self._chat_window.finish_transcription()

            if not text or not text.strip():
                self._chat_window.set_ai_reply("抱歉，我没有听清。")
                self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))
                self._chat_window.show_voice_idle()
                return

            self._chat_window.add_user_message(text)
            self._process_codewhale(text)

        except Exception as e:
            logger.error(f"语音输入异常: {e}")
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))
            self._chat_window.show_voice_idle()
        finally:
            self._release_processing()

    # ============================================================
    # codewhale CLI 处理
    # ============================================================

    def _process_codewhale(self, message: str):
        """调用 codewhale CLI 处理消息，流式更新UI，完成后 TTS 朗读"""
        self._chat_window.start_ai_message()
        full_reply = ""
        workspace = os.path.dirname(os.path.abspath(__file__))

        # 自动查找 codewhale 路径
        import shutil
        codewhale_bin = shutil.which("codewhale")
        if not codewhale_bin:
            common_paths = [
                r"D:\node\codewhale.cmd",
                r"C:\Program Files\codewhale\codewhale.exe",
            ]
            for p in common_paths:
                if os.path.exists(p):
                    codewhale_bin = p
                    break
        if not codewhale_bin:
            full_reply = "错误: 找不到 codewhale，请确认已安装并加入 PATH"
            self._chat_window.finish_ai_message()
            return

        try:
            proc = subprocess.Popen(
                [codewhale_bin, "exec", "--auto", message, "--output-format", "text"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                encoding="utf-8",
                errors="replace",
                cwd=workspace,
                bufsize=0,
            )

            # 逐行读取 stdout，实时更新 UI
            for line in proc.stdout:
                full_reply += line
                self._chat_window.append_ai_text(line)

            proc.wait(timeout=120)

            if proc.returncode != 0:
                stderr = proc.stderr.read() if proc.stderr else ""
                if stderr.strip():
                    full_reply += f"\n\n[stderr: {stderr[:500]}]"
                    self._chat_window.append_ai_text(f"\n\n[错误] {stderr[:200]}")

        except subprocess.TimeoutExpired:
            proc.kill()
            full_reply = "抱歉，codewhale 处理超时（2分钟）"
        except FileNotFoundError:
            full_reply = "错误: 找不到 codewhale 命令，请确认已安装"
        except Exception as e:
            logger.error(f"codewhale 调用失败: {e}")
            full_reply = f"抱歉，处理出错: {e}"

        # 完成消息显示
        self._chat_window.finish_ai_message()

        # TTS 朗读
        if full_reply and full_reply.strip():
            self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'speaking'))
            ok = tts.speak(full_reply, block=False)
            if not ok:
                err = getattr(tts, 'last_error', '未知错误')
                self._chat_window.append_ai_text(f"\n\n[语音合成失败: {err}]")

    # ============================================================
    # 状态管理
    # ============================================================

    def _acquire_processing(self) -> bool:
        """获取处理锁，防止重复触发"""
        if self._is_processing:
            logger.debug("正在处理中，忽略重复请求")
            return False
        with self._lock:
            if self._is_processing:
                return False
            self._is_processing = True
            return True

    def _release_processing(self):
        """释放处理锁"""
        with self._lock:
            self._is_processing = False

    def _on_tts_start(self):
        """TTS 开始朗读"""
        self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'speaking'))

    def _on_tts_end(self):
        """TTS 朗读结束"""
        self._root.after(0, lambda: setattr(self._wake_window, 'ring_state', 'idle'))

    # ============================================================
    # 语音唤醒
    # ============================================================

    def _start_wake_detection(self):
        """启动语音唤醒检测"""
        if not config.get("wake_word", "enabled", default=True):
            logger.info("语音唤醒已禁用")
            return

        try:
            wake_detector.on_wake(self._on_wake_word_detected)
            wake_detector.start()
            logger.info("语音唤醒已启动")
        except Exception as e:
            logger.error(f"启动语音唤醒失败: {e}")
            logger.warning("语音唤醒不可用，请检查麦克风和依赖")

    # ============================================================
    # 快捷键
    # ============================================================

    def _register_hotkeys(self):
        """注册全局快捷键"""
        try:
            # Ctrl+Alt+C 显示对话窗口
            self._root.bind_all("<Control-Alt-c>", lambda e: self.show_chat())
            self._root.bind_all("<Control-Alt-C>", lambda e: self.show_chat())
        except Exception:
            pass  # 快捷键非关键功能

    # ============================================================
    # 生命周期
    # ============================================================

    def run(self):
        """启动应用主循环"""
        try:
            self._root.mainloop()
        except KeyboardInterrupt:
            logger.info("收到中断信号")
        finally:
            self.shutdown()

    def shutdown(self):
        """清理资源"""
        logger.info("正在关闭...")
        wake_detector.stop()
        if self._wake_window:
            try:
                self._wake_window.destroy()
            except Exception:
                pass
        if self._chat_window:
            try:
                self._chat_window.destroy()
            except Exception:
                pass
        if self._root:
            try:
                self._root.destroy()
            except Exception:
                pass
        logger.info("AiAssistor 已关闭")


# ============================================================
# 入口
# ============================================================

def main():
    """程序入口"""
    app = AiAssistorApp()
    app.run()


if __name__ == "__main__":
    main()