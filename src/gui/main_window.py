"""
主对话窗口 UI - 完整的聊天界面，支持文本和语音交互
"""
import threading
import tkinter as tk
from datetime import datetime
from typing import Optional, Callable

import customtkinter as ctk

from src.config import config
from src.gui.styles import Colors, Fonts, Sizes
from src.utils import logger


class ChatBubble(ctk.CTkFrame):
    """单条消息气泡"""

    def __init__(self, master, role: str, content: str, timestamp: str = None):
        super().__init__(master, fg_color="transparent")
        self.role = role  # "user" 或 "assistant"

        is_user = (role == "user")

        # 消息内容
        self.text_label = ctk.CTkLabel(
            self,
            text=content,
            font=(Fonts.FAMILY, Fonts.SIZE_MD),
            text_color=Colors.TEXT_PRIMARY if is_user else Colors.TEXT_PRIMARY,
            fg_color=Colors.ACCENT_DIM if is_user else Colors.BG_CARD,
            corner_radius=Sizes.CHAT_BUBBLE_RADIUS,
            wraplength=500,
            justify="left",
            padx=14,
            pady=10,
        )
        self.text_label.pack(anchor="e" if is_user else "w", padx=12, pady=(6, 0))

        # 时间戳
        if timestamp:
            ts_label = ctk.CTkLabel(
                self,
                text=timestamp,
                font=(Fonts.FAMILY, Fonts.SIZE_XS),
                text_color=Colors.TEXT_MUTED,
            )
            ts_label.pack(anchor="e" if is_user else "w", padx=16, pady=(2, 6))
        else:
            # 留点间距
            spacer = ctk.CTkLabel(self, text="", font=(Fonts.FAMILY, 1))
            spacer.pack()

    def append_text(self, text: str):
        """追加文本（流式输出用）"""
        current = self.text_label.cget("text")
        self.text_label.configure(text=current + text)

    def get_text(self) -> str:
        return self.text_label.cget("text")


class MessageArea(ctk.CTkScrollableFrame):
    """可滚动的消息区域"""

    def __init__(self, master):
        super().__init__(master, fg_color=Colors.BG_DARK)
        self._messages = []
        self._current_ai_bubble: Optional[ChatBubble] = None

    def add_user_message(self, text: str):
        """添加用户消息"""
        ts = datetime.now().strftime("%H:%M")
        bubble = ChatBubble(self, "user", text, ts)
        bubble.pack(fill="x", padx=0, pady=0)
        self._messages.append(bubble)
        self._scroll_to_bottom()
        return bubble

    def start_ai_message(self) -> ChatBubble:
        """开始AI消息（流式）"""
        bubble = ChatBubble(self, "assistant", "思考中...", "")
        bubble.pack(fill="x", padx=0, pady=0)
        self._current_ai_bubble = bubble
        self._messages.append(bubble)
        self._scroll_to_bottom()
        return bubble

    def append_ai_text(self, text: str):
        """追加AI消息文本"""
        if self._current_ai_bubble:
            if self._current_ai_bubble.get_text() == "思考中...":
                self._current_ai_bubble.text_label.configure(text=text)
            else:
                self._current_ai_bubble.append_text(text)
            self._scroll_to_bottom()

    def finish_ai_message(self):
        """完成AI消息"""
        if self._current_ai_bubble:
            ts = datetime.now().strftime("%H:%M")
            # 在气泡下方添加时间戳
            ts_label = ctk.CTkLabel(
                self._current_ai_bubble,
                text=ts,
                font=(Fonts.FAMILY, Fonts.SIZE_XS),
                text_color=Colors.TEXT_MUTED,
            )
            ts_label.pack(anchor="w", padx=16, pady=(2, 6))
            self._current_ai_bubble = None

    def clear(self):
        """清空消息"""
        for msg in self._messages:
            msg.destroy()
        self._messages.clear()
        self._current_ai_bubble = None

    def _scroll_to_bottom(self):
        """滚动到最底部"""
        self.after(50, lambda: self._parent_canvas.yview_moveto(1.0))


class ChatWindow(ctk.CTkToplevel):
    """主对话窗口"""

    def __init__(self, on_send_text: Callable = None, on_start_voice: Callable = None):
        super().__init__()

        self._on_send_text = on_send_text
        self._on_start_voice = on_start_voice

        # --- 窗口属性 ---
        chat_size = config.get("ui", "chat_window_size", default=[800, 600])
        self.geometry(f"{chat_size[0]}x{chat_size[1]}")
        self.title("AiAssistor - 对话")
        self.minsize(500, 400)

        # 居中
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = (screen_w - chat_size[0]) // 2
        y = (screen_h - chat_size[1]) // 2
        self.geometry(f"+{x}+{y}")

        # --- 外观 ---
        ctk.set_appearance_mode("dark")
        self.configure(fg_color=Colors.BG_DARK)

        # --- 构建UI ---
        self._build_ui()

        # --- 状态 ---
        self._is_streaming = False

        # --- 关闭行为：隐藏而非销毁 ---
        self.protocol("WM_DELETE_WINDOW", self.withdraw)

    def _build_ui(self):
        """构建界面"""
        # 顶部标题栏
        title_frame = ctk.CTkFrame(self, fg_color=Colors.BG_CARD, height=48, corner_radius=0)
        title_frame.pack(fill="x", padx=0, pady=0)
        title_frame.pack_propagate(False)

        ctk.CTkLabel(
            title_frame,
            text="✨ AiAssistor",
            font=(Fonts.FAMILY, Fonts.SIZE_LG, "bold"),
            text_color=Colors.ACCENT_LIGHT,
        ).pack(side="left", padx=16, pady=10)

        # 新对话按钮
        self._new_chat_btn = ctk.CTkButton(
            title_frame,
            text="+ 新对话",
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            fg_color="transparent",
            hover_color=Colors.BG_HOVER,
            text_color=Colors.TEXT_SECONDARY,
            width=80,
            height=30,
            command=self._on_new_chat,
        )
        self._new_chat_btn.pack(side="right", padx=8, pady=10)

        # 消息区域
        self._message_area = MessageArea(self)
        self._message_area.pack(fill="both", expand=True, padx=0, pady=(0, 0))

        # 底部输入区
        input_frame = ctk.CTkFrame(self, fg_color=Colors.BG_CARD, height=60, corner_radius=0)
        input_frame.pack(fill="x", padx=0, pady=0)
        input_frame.pack_propagate(False)

        # 语音按钮
        self._voice_btn = ctk.CTkButton(
            input_frame,
            text="🎤",
            font=(Fonts.FAMILY, Fonts.SIZE_LG),
            fg_color=Colors.BG_INPUT,
            hover_color=Colors.BG_HOVER,
            text_color=Colors.TEXT_SECONDARY,
            width=44,
            height=38,
            corner_radius=Sizes.BUTTON_RADIUS,
            command=self._on_voice_click,
        )
        self._voice_btn.pack(side="left", padx=(12, 4), pady=11)

        # 文本输入框
        self._input_entry = ctk.CTkEntry(
            input_frame,
            font=(Fonts.FAMILY, Fonts.SIZE_MD),
            fg_color=Colors.BG_INPUT,
            border_color=Colors.BG_HOVER,
            text_color=Colors.TEXT_PRIMARY,
            placeholder_text="输入消息... (Enter 发送)",
            placeholder_text_color=Colors.TEXT_MUTED,
            height=38,
            corner_radius=Sizes.BUTTON_RADIUS,
        )
        self._input_entry.pack(side="left", fill="x", expand=True, padx=(4, 4), pady=11)
        self._input_entry.bind("<Return>", self._on_enter_key)

        # 发送按钮
        self._send_btn = ctk.CTkButton(
            input_frame,
            text="发送",
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            fg_color=Colors.ACCENT,
            hover_color=Colors.ACCENT_LIGHT,
            text_color="white",
            width=64,
            height=38,
            corner_radius=Sizes.BUTTON_RADIUS,
            command=self._on_send,
        )
        self._send_btn.pack(side="right", padx=(4, 12), pady=11)

    # --- 事件处理 ---

    def _on_enter_key(self, event):
        """回车发送"""
        self._on_send()

    def _on_send(self):
        """发送消息"""
        text = self._input_entry.get().strip()
        if not text:
            return

        self._input_entry.delete(0, "end")

        # 用户消息
        self._message_area.add_user_message(text)

        # 禁用输入
        self._set_input_enabled(False)

        # 回调
        if self._on_send_text:
            threading.Thread(
                target=self._on_send_text,
                args=(text,),
                daemon=True,
            ).start()

    def _on_voice_click(self):
        """语音输入按钮点击"""
        self._voice_btn.configure(state="disabled", text="🎤")
        if self._on_start_voice:
            threading.Thread(
                target=self._on_start_voice,
                daemon=True,
            ).start()

    def _on_new_chat(self):
        """新建对话"""
        self._message_area.clear()

    # --- 公共接口 ---

    def add_user_message(self, text: str):
        """程序化添加用户消息"""
        self.after(0, lambda: self._message_area.add_user_message(text))

    def start_ai_message(self):
        """开始AI回复"""
        self.after(0, lambda: self._message_area.start_ai_message())

    def append_ai_text(self, text: str):
        """追加AI回复文本"""
        self.after(0, lambda: self._message_area.append_ai_text(text))

    def finish_ai_message(self):
        """完成AI回复"""
        self.after(0, lambda: self._message_area.finish_ai_message())
        self.after(0, lambda: self._set_input_enabled(True))
        self.after(0, lambda: self._voice_btn.configure(
            state="normal", text="🎤",
        ))

    def set_ai_reply(self, text: str):
        """一次性设置AI回复"""
        self.start_ai_message()
        self.after(50, lambda: self._message_area.append_ai_text(text))
        self.finish_ai_message()

    def show_listening(self):
        """显示聆听状态"""
        self._voice_btn.configure(text="🔴", fg_color=Colors.ERROR)

    def show_recording(self):
        """显示录音状态"""
        self._voice_btn.configure(text="⏺", fg_color=Colors.SUCCESS)

    def show_voice_idle(self):
        """恢复语音按钮常态"""
        self._voice_btn.configure(
            text="🎤",
            state="normal",
            fg_color=Colors.BG_INPUT,
        )

    def update_recording(self, elapsed: float, level: float, speaking: bool):
        """更新录音进度显示"""
        status = "🔴" if speaking else "🎙"
        self._voice_btn.configure(
            text=f"{status} {elapsed:.1f}s",
            fg_color=Colors.SUCCESS if speaking else Colors.WARNING,
        )

    # --- 实时转录 ---

    def start_transcription(self):
        """开始实时转录——创建临时气泡"""
        self._transcription_bubble = ChatBubble(
            self._message_area, "user", "🎙 聆听中...", ""
        )
        self._transcription_bubble.pack(fill="x", padx=0, pady=0)
        self._message_area._scroll_to_bottom()

    def update_transcription(self, text: str):
        """更新实时转录文字"""
        if hasattr(self, '_transcription_bubble') and self._transcription_bubble:
            self._transcription_bubble.text_label.configure(text=text)
            self._message_area._scroll_to_bottom()

    def finish_transcription(self):
        """完成转录——移除临时气泡"""
        if hasattr(self, '_transcription_bubble') and self._transcription_bubble:
            self._transcription_bubble.destroy()
            self._transcription_bubble = None

    def _set_input_enabled(self, enabled: bool):
        """启用/禁用输入"""
        state = "normal" if enabled else "disabled"
        self._input_entry.configure(state=state)
        self._send_btn.configure(state=state)
