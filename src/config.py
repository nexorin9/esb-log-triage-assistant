"""配置管理模块：支持从 .env 和 config.yaml 读取配置."""

import os
from pathlib import Path
from typing import Optional

import yaml
from dotenv import load_dotenv


class Config:
    """配置管理类，支持多来源配置优先级：.env > config.yaml > 默认值."""

    DEFAULT_RESPONSIBILITY_RULES: dict[str, str] = {
        "his_": "HIS系统组",
        "lis_": "LIS检验组",
        "pacs_": "PACS影像组",
        "pharmacy_": "药房组",
        "emr_": "电子病历组",
        "nursing_": "护理系统组",
        "registration_": "挂号收费组",
        "inventory_": "物资管理组",
        "api_": "API网关",
        "default": "信息科",
    }

    def __init__(
        self,
        env_file: Optional[str] = None,
        config_yaml: Optional[str] = None,
    ):
        """初始化配置管理.

        Args:
            env_file: .env 文件路径，默认从项目根目录加载
            config_yaml: config.yaml 文件路径，默认从项目根目录加载
        """
        self.project_root = Path(__file__).parent.parent
        self.env_file = env_file or str(self.project_root / ".env")
        self.config_yaml = config_yaml or str(self.project_root / "config" / "responsibility_rules.yaml")

        # 从 .env 加载
        self._load_env()

        # 配置值
        self.api_key: Optional[str] = None
        self.api_base_url: Optional[str] = "https://api.anthropic.com"
        self.responsibility_rules: dict[str, str] = self.DEFAULT_RESPONSIBILITY_RULES.copy()
        self.max_concurrency: int = 5
        self.mock_mode: bool = False

        # 从 config.yaml 加载（优先级低于 .env）
        self._load_config_yaml()

        # 从环境变量覆盖
        self._load_from_envvars()

    def _load_env(self) -> None:
        """从 .env 文件加载环境变量."""
        if Path(self.env_file).exists():
            load_dotenv(self.env_file)
        # 也尝试从项目根目录加载
        if not Path(self.env_file).exists():
            default_env = self.project_root / ".env"
            if default_env.exists():
                load_dotenv(default_env)

    def _load_config_yaml(self) -> None:
        """从 config.yaml 加载责任方映射规则."""
        config_path = Path(self.config_yaml)
        if config_path.exists():
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                if "responsibility_rules" in data:
                    self.responsibility_rules.update(data["responsibility_rules"])
                if "max_concurrency" in data:
                    self.max_concurrency = data["max_concurrency"]
                if "api_base_url" in data:
                    self.api_base_url = data["api_base_url"]
            except Exception:
                pass  # 配置文件可选，使用默认值

    def _load_from_envvars(self) -> None:
        """从环境变量加载配置（最高优先级）."""
        # API Key
        env_api_key = os.getenv("ANTHROPIC_API_KEY")
        if env_api_key:
            self.api_key = env_api_key

        # API Base URL
        env_api_base = os.getenv("ANTHROPIC_API_BASE_URL")
        if env_api_base:
            self.api_base_url = env_api_base

        # 最大并发数
        env_concurrency = os.getenv("MAX_CONCURRENCY")
        if env_concurrency:
            try:
                self.max_concurrency = int(env_concurrency)
            except ValueError:
                pass

        # Mock 模式
        env_mock = os.getenv("MOCK_MODE", "false").lower()
        self.mock_mode = env_mock in ("true", "1", "yes")

    def get_responsibility_party(self, service_name: str) -> str:
        """根据服务名获取责任方.

        Args:
            service_name: 服务名称

        Returns:
            责任方名称
        """
        # 精确匹配
        if service_name in self.responsibility_rules:
            return self.responsibility_rules[service_name]

        # 前缀匹配
        for prefix, party in self.responsibility_rules.items():
            if prefix != "default" and service_name.startswith(prefix):
                return party

        # 默认值
        return self.responsibility_rules.get("default", "信息科")

    def is_configured(self) -> bool:
        """检查是否已配置 API Key.

        Returns:
            True if API key is available or mock mode is enabled
        """
        return self.mock_mode or bool(self.api_key)

    def __repr__(self) -> str:
        return (
            f"Config(api_key={'***' if self.api_key else 'None'}, "
            f"mock_mode={self.mock_mode}, "
            f"max_concurrency={self.max_concurrency})"
        )


# 全局单例
_config: Optional[Config] = None


def get_config() -> Config:
    """获取全局配置单例."""
    global _config
    if _config is None:
        _config = Config()
    return _config


def reset_config() -> None:
    """重置全局配置（用于测试）。"""
    global _config
    _config = None