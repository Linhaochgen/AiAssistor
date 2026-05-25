"""
工具函数模块 - 日志、音频、文件操作等
"""
import os
import sys
import logging
import tempfile
from pathlib import Path
from datetime import datetime


# ============================================================
# 日志
# ============================================================

def setup_logger(name: str = "AiAssistor", level: int = logging.INFO) -> logging.Logger:
    """配置日志"""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level)

    # 控制台输出（UTF-8 编码，处理 Windows GBK 兼容）
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


logger = setup_logger()


# ============================================================
# 路径
# ============================================================

def get_project_root() -> Path:
    """获取项目根目录"""
    return Path(__file__).parent.parent


def get_asset_path(relative_path: str) -> str:
    """获取资源文件绝对路径"""
    return str(get_project_root() / "assets" / relative_path)


def get_temp_dir() -> str:
    """获取临时文件目录"""
    temp_dir = Path(tempfile.gettempdir()) / "AiAssistor"
    temp_dir.mkdir(parents=True, exist_ok=True)
    return str(temp_dir)


def get_temp_audio_path(prefix: str = "audio") -> str:
    """生成临时音频文件路径"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return str(Path(get_temp_dir()) / f"{prefix}_{timestamp}.wav")


def get_temp_tts_path() -> str:
    """生成临时TTS音频文件路径"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return str(Path(get_temp_dir()) / f"tts_{timestamp}.mp3")
