"""
设置页面 UI - API 配置、音色选择、唤醒词设置
"""
import tkinter as tk
from tkinter import ttk
from typing import Callable

import customtkinter as ctk

from src.config import config
from src.gui.styles import Colors, Fonts, Sizes


class SettingsWindow(ctk.CTkToplevel):
    """设置窗口"""

    def __init__(self, on_save: Callable = None):
        super().__init__()

        self._on_save = on_save

        # --- 窗口属性 ---
        self.geometry("600x520")
        self.title("⚙ AiAssistor - 设置")
        self.minsize(560, 480)

        # 居中
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = (screen_w - 600) // 2
        y = (screen_h - 520) // 2
        self.geometry(f"+{x}+{y}")

        self.configure(fg_color=Colors.BG_DARK)

        # --- 构建UI ---
        self._build_ui()

        # 关闭行为
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _build_ui(self):
        """构建界面"""
        # 顶部标题
        title_frame = ctk.CTkFrame(self, fg_color=Colors.BG_CARD, height=48, corner_radius=0)
        title_frame.pack(fill="x", padx=0, pady=0)
        title_frame.pack_propagate(False)

        ctk.CTkLabel(
            title_frame,
            text="⚙ 设置",
            font=(Fonts.FAMILY, Fonts.SIZE_LG, "bold"),
            text_color=Colors.ACCENT_LIGHT,
        ).pack(side="left", padx=16, pady=10)

        # --- 选项卡 ---
        self._tab_view = ctk.CTkTabview(
            self,
            fg_color=Colors.BG_DARK,
            segmented_button_fg_color=Colors.BG_CARD,
            segmented_button_selected_color=Colors.ACCENT,
            segmented_button_unselected_color=Colors.BG_CARD,
            text_color=Colors.TEXT_PRIMARY,
        )
        self._tab_view.pack(fill="both", expand=True, padx=12, pady=12)

        # 添加选项卡
        self._tab_view.add("API 配置")
        self._tab_view.add("音色选择")
        self._tab_view.add("唤醒词")
        self._tab_view.add("关于")

        self._build_api_tab()
        self._build_voice_tab()
        self._build_wake_tab()
        self._build_about_tab()

        # --- 底部按钮 ---
        btn_frame = ctk.CTkFrame(self, fg_color=Colors.BG_CARD, height=52, corner_radius=0)
        btn_frame.pack(fill="x", padx=0, pady=0)
        btn_frame.pack_propagate(False)

        ctk.CTkButton(
            btn_frame,
            text="取消",
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            fg_color="transparent",
            hover_color=Colors.BG_HOVER,
            text_color=Colors.TEXT_SECONDARY,
            width=80,
            height=34,
            command=self.destroy,
        ).pack(side="right", padx=(4, 12), pady=9)

        ctk.CTkButton(
            btn_frame,
            text="💾 保存",
            font=(Fonts.FAMILY, Fonts.SIZE_SM, "bold"),
            fg_color=Colors.ACCENT,
            hover_color=Colors.ACCENT_LIGHT,
            text_color="white",
            width=100,
            height=34,
            corner_radius=Sizes.BUTTON_RADIUS,
            command=self._save_settings,
        ).pack(side="right", padx=4, pady=9)

    # ============================================================
    # API 配置选项卡
    # ============================================================

    def _build_api_tab(self):
        tab = self._tab_view.tab("API 配置")
        tab.configure(fg_color=Colors.BG_DARK)

        container = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=12, pady=8)

        # DeepSeek API
        section_ds = self._create_section(container, "🔮 DeepSeek API")
        section_ds.pack(fill="x", padx=0, pady=(0, 12))

        self._ds_api_key = self._create_labeled_entry(
            section_ds, "API Key",
            config.get("deepseek", "api_key", default=""),
            show="*",
            placeholder="sk-...",
        )

        self._ds_base_url = self._create_labeled_entry(
            section_ds, "Base URL",
            config.get("deepseek", "base_url", default="https://api.deepseek.com"),
        )

        self._ds_model = self._create_labeled_entry(
            section_ds, "模型",
            config.get("deepseek", "model", default="deepseek-chat"),
        )

        # 豆包 API
        section_db = self._create_section(container, "🎵 豆包 TTS (火山引擎)")
        section_db.pack(fill="x", padx=0, pady=(0, 12))

        self._db_app_id = self._create_labeled_entry(
            section_db, "App ID",
            config.get("doubao", "app_id", default=""),
            placeholder="火山引擎应用ID",
        )

        self._db_token = self._create_labeled_entry(
            section_db, "Access Token",
            config.get("doubao", "access_token", default=""),
            show="*",
            placeholder="Bearer Token",
        )

    # ============================================================
    # 音色选择选项卡
    # ============================================================

    def _build_voice_tab(self):
        tab = self._tab_view.tab("音色选择")
        tab.configure(fg_color=Colors.BG_DARK)

        container = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=12, pady=8)

        section = self._create_section(container, "🎤 选择音色")
        section.pack(fill="x", padx=0, pady=(0, 12))

        # 音色说明
        ctk.CTkLabel(
            section,
            text="选择豆包 TTS 的发音人音色。不同的音色适合不同的场景。",
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            text_color=Colors.TEXT_SECONDARY,
            wraplength=500,
        ).pack(anchor="w", padx=16, pady=(8, 12))

        # 音色选择
        voice_types = {
            "BV700_streaming": "灿灿 (女) - 通用女声",
            "BV701_streaming": "炀炀 (男) - 通用男声",
            "BV001_streaming": "通用女声",
            "BV002_streaming": "通用男声",
            "BV405_streaming": "甜美少女",
            "BV406_streaming": "温暖男声",
            "BV407_streaming": "知性女声",
            "BV503_streaming": "成熟男声",
        }

        current_voice = config.get("doubao", "voice_type", default="BV700_streaming")
        self._voice_var = tk.StringVar(value=current_voice)

        # 使用 radio buttons
        voice_frame = ctk.CTkFrame(section, fg_color="transparent")
        voice_frame.pack(fill="x", padx=12, pady=8)

        for voice_id, voice_name in voice_types.items():
            rb = ctk.CTkRadioButton(
                voice_frame,
                text=voice_name,
                variable=self._voice_var,
                value=voice_id,
                font=(Fonts.FAMILY, Fonts.SIZE_SM),
                fg_color=Colors.ACCENT,
                hover_color=Colors.ACCENT_LIGHT,
                text_color=Colors.TEXT_PRIMARY,
            )
            rb.pack(anchor="w", padx=12, pady=4)

        # 语速和音量
        ctk.CTkLabel(
            section,
            text="\n语速调节",
            font=(Fonts.FAMILY, Fonts.SIZE_SM, "bold"),
            text_color=Colors.TEXT_PRIMARY,
        ).pack(anchor="w", padx=16, pady=(12, 4))

        self._speed_var = tk.DoubleVar(
            value=config.get("doubao", "speed_ratio", default=1.0)
        )
        speed_frame = ctk.CTkFrame(section, fg_color="transparent")
        speed_frame.pack(fill="x", padx=12)
        ctk.CTkSlider(
            speed_frame,
            from_=0.5,
            to=2.0,
            variable=self._speed_var,
            number_of_steps=15,
            fg_color=Colors.ACCENT_DIM,
            progress_color=Colors.ACCENT,
            button_color=Colors.ACCENT_LIGHT,
            button_hover_color=Colors.ACCENT_GLOW,
            width=200,
        ).pack(side="left", padx=12, pady=4)
        self._speed_label = ctk.CTkLabel(
            speed_frame,
            text=f"{self._speed_var.get():.1f}x",
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            text_color=Colors.TEXT_SECONDARY,
        )
        self._speed_label.pack(side="left", padx=8)
        self._speed_var.trace_add("write", lambda *a: self._speed_label.configure(
            text=f"{self._speed_var.get():.1f}x"
        ))

    # ============================================================
    # 唤醒词选项卡
    # ============================================================

    def _build_wake_tab(self):
        tab = self._tab_view.tab("唤醒词")
        tab.configure(fg_color=Colors.BG_DARK)

        container = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=12, pady=8)

        section = self._create_section(container, "🎯 语音唤醒")
        section.pack(fill="x", padx=0, pady=(0, 12))

        ctk.CTkLabel(
            section,
            text="选择唤醒词，对着麦克风说出唤醒词即可激活助手。",
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            text_color=Colors.TEXT_SECONDARY,
            wraplength=500,
        ).pack(anchor="w", padx=16, pady=(8, 12))

        # 唤醒词选择
        wake_models = {
            "hey_jarvis": "Hey Jarvis (嘿贾维斯)",
            "alexa": "Alexa (阿莱克萨)",
            "hey_mycroft": "Hey Mycroft",
            "computer": "Computer (电脑)",
            "hey_google": "Hey Google",
            "ok_google": "OK Google",
        }

        current_wake = config.get("wake_word", "model", default="hey_jarvis")
        self._wake_var = tk.StringVar(value=current_wake)

        wake_frame = ctk.CTkFrame(section, fg_color="transparent")
        wake_frame.pack(fill="x", padx=12, pady=8)

        for model_id, model_name in wake_models.items():
            rb = ctk.CTkRadioButton(
                wake_frame,
                text=model_name,
                variable=self._wake_var,
                value=model_id,
                font=(Fonts.FAMILY, Fonts.SIZE_SM),
                fg_color=Colors.ACCENT,
                hover_color=Colors.ACCENT_LIGHT,
                text_color=Colors.TEXT_PRIMARY,
            )
            rb.pack(anchor="w", padx=12, pady=4)

        # 灵敏度
        ctk.CTkLabel(
            section,
            text="\n检测灵敏度",
            font=(Fonts.FAMILY, Fonts.SIZE_SM, "bold"),
            text_color=Colors.TEXT_PRIMARY,
        ).pack(anchor="w", padx=16, pady=(12, 4))

        self._sensitivity_var = tk.DoubleVar(
            value=config.get("wake_word", "sensitivity", default=0.5)
        )
        sens_frame = ctk.CTkFrame(section, fg_color="transparent")
        sens_frame.pack(fill="x", padx=12)
        ctk.CTkSlider(
            sens_frame,
            from_=0.1,
            to=0.9,
            variable=self._sensitivity_var,
            number_of_steps=16,
            fg_color=Colors.ACCENT_DIM,
            progress_color=Colors.ACCENT,
            button_color=Colors.ACCENT_LIGHT,
            button_hover_color=Colors.ACCENT_GLOW,
            width=200,
        ).pack(side="left", padx=12, pady=4)
        self._sens_label = ctk.CTkLabel(
            sens_frame,
            text=f"{self._sensitivity_var.get():.1f}",
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            text_color=Colors.TEXT_SECONDARY,
        )
        self._sens_label.pack(side="left", padx=8)
        self._sensitivity_var.trace_add("write", lambda *a: self._sens_label.configure(
            text=f"{self._sensitivity_var.get():.1f}"
        ))

        ctk.CTkLabel(
            section,
            text="数值越低越灵敏（容易误触发），越高越严格。",
            font=(Fonts.FAMILY, Fonts.SIZE_XS),
            text_color=Colors.TEXT_MUTED,
        ).pack(anchor="w", padx=16, pady=(2, 8))

    # ============================================================
    # 关于选项卡
    # ============================================================

    def _build_about_tab(self):
        tab = self._tab_view.tab("关于")
        tab.configure(fg_color=Colors.BG_DARK)

        container = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=12, pady=8)

        section = self._create_section(container, "ℹ 关于 AiAssistor")
        section.pack(fill="x", padx=0, pady=(0, 12))

        info_text = (
            "AiAssistor v1.0.0\n\n"
            "一个桌面AI助手，使用 DeepSeek 大模型进行对话，"
            "豆包 TTS 进行语音合成，支持语音唤醒和对话。\n\n"
            "技术栈:\n"
            "  • DeepSeek API - 大语言模型\n"
            "  • 豆包 TTS - 语音合成\n"
            "  • faster-whisper - 语音识别\n"
            "  • openWakeWord - 语音唤醒\n"
            "  • CustomTkinter - 桌面GUI\n\n"
            "快捷键:\n"
            "  Ctrl+Alt+Space - 切换语音监听\n"
            "  Ctrl+Alt+C - 显示对话窗口"
        )

        ctk.CTkLabel(
            section,
            text=info_text,
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            text_color=Colors.TEXT_SECONDARY,
            justify="left",
            wraplength=500,
        ).pack(anchor="w", padx=16, pady=12)

    # ============================================================
    # 辅助方法
    # ============================================================

    def _create_section(self, parent, title: str) -> ctk.CTkFrame:
        """创建带标题的分组框"""
        frame = ctk.CTkFrame(parent, fg_color=Colors.BG_CARD, corner_radius=10)
        ctk.CTkLabel(
            frame,
            text=title,
            font=(Fonts.FAMILY, Fonts.SIZE_MD, "bold"),
            text_color=Colors.TEXT_PRIMARY,
        ).pack(anchor="w", padx=16, pady=(12, 8))
        return frame

    def _create_labeled_entry(self, parent, label: str, value: str,
                              show: str = "", placeholder: str = "") -> ctk.CTkEntry:
        """创建带标签的输入框"""
        lbl = ctk.CTkLabel(
            parent,
            text=label,
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            text_color=Colors.TEXT_SECONDARY,
        )
        lbl.pack(anchor="w", padx=16, pady=(6, 2))

        entry = ctk.CTkEntry(
            parent,
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            fg_color=Colors.BG_INPUT,
            border_color=Colors.BG_HOVER,
            text_color=Colors.TEXT_PRIMARY,
            placeholder_text=placeholder,
            placeholder_text_color=Colors.TEXT_MUTED,
            height=34,
            corner_radius=6,
        )
        entry.pack(fill="x", padx=16, pady=(0, 8))
        entry.insert(0, value)

        if show == "*":
            entry.configure(show="•")

        return entry

    def _save_settings(self):
        """保存设置"""
        # DeepSeek
        config.set("deepseek", "api_key", value=self._ds_api_key.get().strip())
        config.set("deepseek", "base_url", value=self._ds_base_url.get().strip())
        config.set("deepseek", "model", value=self._ds_model.get().strip())

        # 豆包
        config.set("doubao", "app_id", value=self._db_app_id.get().strip())
        config.set("doubao", "access_token", value=self._db_token.get().strip())
        config.set("doubao", "voice_type", value=self._voice_var.get())
        config.set("doubao", "speed_ratio", value=self._speed_var.get())

        # 唤醒词
        config.set("wake_word", "model", value=self._wake_var.get())
        config.set("wake_word", "sensitivity", value=self._sensitivity_var.get())

        config.save()

        if self._on_save:
            self._on_save()

        # 提示保存成功
        self._show_toast("✅ 设置已保存")

    def _show_toast(self, message: str):
        """显示短暂提示"""
        toast = ctk.CTkLabel(
            self,
            text=message,
            font=(Fonts.FAMILY, Fonts.SIZE_SM),
            fg_color=Colors.SUCCESS,
            text_color="white",
            corner_radius=8,
            padx=16,
            pady=8,
        )
        toast.place(relx=0.5, rely=0.92, anchor="s")
        self.after(2000, toast.destroy)
