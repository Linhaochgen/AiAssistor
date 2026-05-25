"""
样式定义模块 - 全局颜色、字体、动画参数
"""
import customtkinter as ctk


# ============================================================
# 颜色方案 - 暗色主题
# ============================================================

class Colors:
    """全局颜色常量"""

    # --- 背景 ---
    BG_DARK = "#0F0F14"           # 最深背景
    BG_CARD = "#1A1A24"           # 卡片背景
    BG_INPUT = "#242436"          # 输入区背景
    BG_HOVER = "#2A2A3C"          # 悬停高亮

    # --- 强调色 ---
    ACCENT = "#6C5CE7"            # 主色调 - 紫罗兰
    ACCENT_LIGHT = "#A29BFE"      # 浅紫色
    ACCENT_GLOW = "#8B7CF6"       # 发光紫
    ACCENT_DIM = "#4A3F8F"        # 暗紫

    # --- 文字 ---
    TEXT_PRIMARY = "#EAEAEF"      # 主文字
    TEXT_SECONDARY = "#9898A8"    # 次要文字
    TEXT_MUTED = "#606078"        # 弱化文字

    # --- 状态 ---
    SUCCESS = "#00C853"           # 成功/活跃
    WARNING = "#FFB300"           # 警告
    ERROR = "#FF5252"             # 错误

    # --- 唤醒窗专用 ---
    WAKE_IDLE = "#3D3D5C"        # 待机环颜色
    WAKE_LISTEN = "#6C5CE7"      # 聆听环颜色
    WAKE_THINK = "#F9A825"       # 思考环颜色
    WAKE_SPEAK = "#00E676"       # 说话环颜色

    # 环颜色（按状态）
    RING_COLORS = {
        "idle": WAKE_IDLE,
        "listening": WAKE_LISTEN,
        "thinking": WAKE_THINK,
        "speaking": WAKE_SPEAK,
    }


# ============================================================
# 字体
# ============================================================

class Fonts:
    """字体常量"""
    FAMILY = "Microsoft YaHei" if ctk.ThemeManager is not None else "Segoe UI"
    SIZE_XS = 10
    SIZE_SM = 12
    SIZE_MD = 14
    SIZE_LG = 16
    SIZE_XL = 20
    SIZE_TITLE = 24


# ============================================================
# 动画参数
# ============================================================

class AnimParams:
    """动画参数"""
    PULSE_SPEED = 80          # 脉动速度（ms/步）
    PULSE_MIN = 0.3           # 脉动最小不透明度
    PULSE_MAX = 1.0           # 脉动最大不透明度
    ROTATION_SPEED = 50       # 旋转速度（ms/步）
    FADE_SPEED = 30           # 淡入淡出速度
    STATE_TRANSITION = 200    # 状态切换过渡（ms）


# ============================================================
# 尺寸
# ============================================================

class Sizes:
    """尺寸常量"""
    WAKE_WINDOW = 120         # 唤醒窗大小（直径）
    WAKE_RING_OUTER = 56      # 外环半径
    WAKE_RING_INNER = 44      # 内环半径
    WAKE_DOT_RADIUS = 4       # 中心点半径
    CHAT_BUBBLE_RADIUS = 12   # 聊天气泡圆角
    INPUT_HEIGHT = 44         # 输入框高度
    BUTTON_RADIUS = 8         # 按钮圆角
