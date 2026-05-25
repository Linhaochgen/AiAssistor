"""
配置管理模块 - 读取和管理 config.yaml 配置
"""
import os
import yaml
from pathlib import Path
from typing import Any, Dict


class Config:
    """全局配置管理器（单例）"""

    _instance = None
    _config: Dict[str, Any] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def load(cls, config_path: str = None) -> Dict[str, Any]:
        """加载配置文件"""
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config.yaml"

        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                cls._config = yaml.safe_load(f) or {}
        else:
            cls._config = {}

        # 环境变量覆盖
        cls._apply_env_overrides()
        return cls._config

    @classmethod
    def _apply_env_overrides(cls):
        """允许通过环境变量覆盖配置"""
        env_map = {
            "DEEPSEEK_API_KEY": ("deepseek", "api_key"),
            "DOUBAO_APP_ID": ("doubao", "app_id"),
            "DOUBAO_ACCESS_TOKEN": ("doubao", "access_token"),
        }
        for env_var, (section, key) in env_map.items():
            value = os.getenv(env_var)
            if value:
                cls._config.setdefault(section, {})[key] = value

    @classmethod
    def get(cls, *keys: str, default: Any = None) -> Any:
        """按路径获取配置值，如 Config.get('deepseek', 'api_key')"""
        value = cls._config
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return default
            if value is None:
                return default
        return value

    @classmethod
    def set(cls, *keys: str, value: Any):
        """按路径设置配置值"""
        config = cls._config
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        config[keys[-1]] = value

    @classmethod
    def save(cls, config_path: str = None):
        """保存配置到文件"""
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(cls._config, f, allow_unicode=True, default_flow_style=False)

    @classmethod
    def all(cls) -> Dict[str, Any]:
        """返回全部配置"""
        return cls._config


# 便捷全局访问
config = Config()
