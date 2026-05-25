"""
唤醒悬浮窗 UI - 简洁小巧的圆形悬浮窗，带有灵动的呼吸动画
"""
import math
import tkinter as tk
from typing import Optional, Callable

import customtkinter as ctk

from src.config import config
from src.gui.styles import Colors, Fonts, AnimParams, Sizes


class WakeRing:
    """唤醒窗的动画圆环"""

    def __init__(self, canvas: tk.Canvas, cx: int, cy: int):
        self.canvas = canvas
        self.cx = cx
        self.cy = cy

        # 画布元素引用
        self._outer_ring: Optional[int] = None
        self._inner_ring: Optional[int] = None
        self._center_dot: Optional[int] = None
        self._glow_ring: Optional[int] = None
        self._status_text: Optional[int] = None

        # 动画状态
        self._state = "idle"
        self._pulse_phase = 0.0
        self._rotation_angle = 0.0
        self._animating = False
        self._after_ids = []

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, value: str):
        if value != self._state:
            self._state = value
            self._redraw()

    def draw(self):
        """绘制初始圆环"""
        r_outer = Sizes.WAKE_RING_OUTER
        r_inner = Sizes.WAKE_RING_INNER
        color = Colors.RING_COLORS.get(self._state, Colors.WAKE_IDLE)

        # 外环 - 更粗的发光圆
        self._outer_ring = self.canvas.create_oval(
            self.cx - r_outer, self.cy - r_outer,
            self.cx + r_outer, self.cy + r_outer,
            outline=color,
            width=3,
            tags="ring",
        )

        # 内环 - 更细的内圈
        self._inner_ring = self.canvas.create_oval(
            self.cx - r_inner, self.cy - r_inner,
            self.cx + r_inner, self.cy + r_inner,
            outline=color,
            width=1.5,
            tags="ring",
        )

        # 发光外环 - 半透明大圈
        glow_r = r_outer + 8
        self._glow_ring = self.canvas.create_oval(
            self.cx - glow_r, self.cy - glow_r,
            self.cx + glow_r, self.cy + glow_r,
            outline=color,
            width=1,
            tags="glow",
        )
        self.canvas.itemconfig(self._glow_ring, stipple="gray25")

        # 中心点
        dr = Sizes.WAKE_DOT_RADIUS
        self._center_dot = self.canvas.create_oval(
            self.cx - dr, self.cy - dr,
            self.cx + dr, self.cy + dr,
            fill=color,
            outline="",
            tags="dot",
        )

        # 状态文字
        status_labels = {
            "idle": "待机中",
            "listening": "聆听中...",
            "thinking": "思考中...",
            "speaking": "回复中...",
        }
        label_text = status_labels.get(self._state, "")
        self._status_text = self.canvas.create_text(
            self.cx, self.cy + r_outer + 14,
            text=label_text,
            fill=Colors.TEXT_SECONDARY,
            font=(Fonts.FAMILY, Fonts.SIZE_XS),
            tags="text",
        )

    def _redraw(self):
        """根据状态重绘颜色"""
        color = Colors.RING_COLORS.get(self._state, Colors.WAKE_IDLE)

        if self._outer_ring:
            self.canvas.itemconfig(self._outer_ring, outline=color)
        if self._inner_ring:
            self.canvas.itemconfig(self._inner_ring, outline=color)
        if self._glow_ring:
            self.canvas.itemconfig(self._glow_ring, outline=color)
        if self._center_dot:
            self.canvas.itemconfig(self._center_dot, fill=color)

        status_labels = {
            "idle": "待机中",
            "listening": "聆听中...",
            "thinking": "思考中...",
            "speaking": "回复中...",
        }
        if self._status_text:
            self.canvas.itemconfig(
                self._status_text,
                text=status_labels.get(self._state, ""),
            )

    def start_animation(self):
        """启动脉动动画"""
        self._animating = True
        self._animate_pulse()

    def stop_animation(self):
        """停止动画"""
        self._animating = False
        for aid in self._after_ids:
            self.canvas.after_cancel(aid)
        self._after_ids.clear()

    def _animate_pulse(self):
        """脉动动画 - 呼吸灯效果"""
        if not self._animating:
            return

        self._pulse_phase += 0.08
        # 使用正弦波产生平滑脉动
        alpha = (math.sin(self._pulse_phase) + 1) / 2  # 0 ~ 1
        alpha = AnimParams.PULSE_MIN + alpha * (AnimParams.PULSE_MAX - AnimParams.PULSE_MIN)

        # 根据状态调整脉动强度
        if self._state == "listening":
            alpha = 0.6 + alpha * 0.4  # 更快更强
        elif self._state == "thinking":
            alpha = 0.3 + alpha * 0.3  # 更柔和

        # 调整外环透明度
        c = Colors.RING_COLORS.get(self._state, Colors.WAKE_IDLE)
        r, g, b = self._hex_to_rgb(c)
        dimmed = self._rgb_to_hex(
            int(r * alpha),
            int(g * alpha),
            int(b * alpha),
        )

        if self._outer_ring:
            self.canvas.itemconfig(self._outer_ring, outline=dimmed)
        if self._glow_ring:
            self.canvas.itemconfig(self._glow_ring, outline=dimmed)

        aid = self.canvas.after(AnimParams.PULSE_SPEED, self._animate_pulse)
        self._after_ids.append(aid)

    @staticmethod
    def _hex_to_rgb(hex_color: str):
        h = hex_color.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    @staticmethod
    def _rgb_to_hex(r, g, b) -> str:
        return f"#{r:02x}{g:02x}{b:02x}"


class WakeWindow(ctk.CTkToplevel):
    """唤醒词悬浮窗 - 圆形、半透明、置顶的灵动窗口"""

    def __init__(self, on_click: Callable = None, on_settings: Callable = None):
        super().__init__()

        # --- 早期初始化（防止初始化失败路径下属性缺失） ---
        self._ring = None
        self._was_dragged = False

        # --- 窗口属性 ---
        win_size = config.get("ui", "wake_window_size", default=[120, 120])
        self.geometry(f"{win_size[0]}x{win_size[1]}")
        self.overrideredirect(True)  # 无边框
        self.attributes("-topmost", True)  # 置顶
        self.attributes("-transparentcolor", "#010101")  # 透明色
        self.configure(fg_color="#010101")

        # 屏幕右下角定位
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = screen_w - win_size[0] - 30
        y = screen_h - win_size[1] - 80
        self.geometry(f"+{x}+{y}")

        # --- 回调 ---
        self._on_click = on_click
        self._on_settings = on_settings

        # --- 拖拽支持 ---
        self._drag_x = 0
        self._drag_y = 0

        # --- 创建画布 ---
        self.canvas = tk.Canvas(
            self,
            width=win_size[0],
            height=win_size[1],
            bg="#010101",
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        # --- 绘制圆环 ---
        cx, cy = win_size[0] // 2, win_size[1] // 2
        self._ring = WakeRing(self.canvas, cx, cy)
        self._ring.draw()
        self._ring.start_animation()

        # --- 事件绑定 ---
        self.canvas.bind("<Button-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
        self.canvas.bind("<Button-3>", self._on_right_click)  # 右键菜单
        self.canvas.bind("<Double-Button-1>", self._on_double_click)

        # 鼠标样式
        self.canvas.configure(cursor="hand2")

        # --- 右键菜单 ---
        self._context_menu = tk.Menu(self, tearoff=0)
        self._context_menu.add_command(label="开始对话", command=self._trigger_click)
        self._context_menu.add_command(label="⚙ 设置", command=self._trigger_settings)
        self._context_menu.add_separator()
        self._context_menu.add_command(label="退出", command=self._quit_app)

        # --- 初始状态（_ring 已在上面创建并启动动画） ---
        if self._ring is not None:
            self._ring.state = "idle"

    @property
    def ring_state(self):
        return self._ring.state if self._ring is not None else "idle"

    @ring_state.setter
    def ring_state(self, value: str):
        if self._ring is not None:
            self._ring.state = value

    # --- 鼠标事件 ---

    def _on_mouse_down(self, event):
        self._drag_x = event.x
        self._drag_y = event.y
        self._was_dragged = False

    def _on_mouse_drag(self, event):
        dx = event.x - self._drag_x
        dy = event.y - self._drag_y
        if abs(dx) > 3 or abs(dy) > 3:
            self._was_dragged = True
        x = self.winfo_x() + dx
        y = self.winfo_y() + dy
        self.geometry(f"+{x}+{y}")

    def _on_mouse_up(self, event):
        if not self._was_dragged:
            self._trigger_click()

    def _on_right_click(self, event):
        self._context_menu.tk_popup(event.x_root, event.y_root)

    def _on_double_click(self, event):
        self._trigger_settings()

    # --- 动作 ---

    def _trigger_click(self):
        if self._on_click:
            self._on_click()

    def _trigger_settings(self):
        if self._on_settings:
            self._on_settings()

    def _quit_app(self):
        if self._ring is not None:
            self._ring.stop_animation()
        self.destroy()
        # 通知主程序退出
        if self.master:
            self.master.quit()

    def destroy(self):
        if self._ring is not None:
            self._ring.stop_animation()
        super().destroy()