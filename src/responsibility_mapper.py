"""责任方规则映射器：根据服务名/接口名前缀自动归类责任方."""

from pathlib import Path
from typing import Optional

import yaml


class ResponsibilityMapper:
    """责任方规则映射器.

    根据服务名前缀自动匹配责任方，支持精确匹配和前缀匹配。
    规则优先级：精确匹配 > 前缀匹配 > 默认值
    """

    DEFAULT_RULES: dict[str, str] = {
        # HIS 相关
        "his_": "HIS系统组",
        "his_register_": "HIS系统组",
        "his_billing_": "HIS系统组",
        "his_patient_": "HIS系统组",
        # LIS 检验
        "lis_": "LIS检验组",
        "lis_lab_": "LIS检验组",
        "lis_result_": "LIS检验组",
        # PACS 影像
        "pacs_": "PACS影像组",
        "pacs_image_": "PACS影像组",
        "pacs_viewer_": "PACS影像组",
        "ris_": "PACS影像组",
        # 药房
        "pharmacy_": "药房组",
        "pharmacy_dispense_": "药房组",
        "pharmacy_stock_": "药房组",
        # 电子病历
        "emr_": "电子病历组",
        "emr_doc_": "电子病历组",
        "emr_note_": "电子病历组",
        "emr_template_": "电子病历组",
        # 护理系统
        "nursing_": "护理系统组",
        "nursing_record_": "护理系统组",
        # 挂号收费
        "registration_": "挂号收费组",
        "registration_": "挂号收费组",
        "checkout_": "挂号收费组",
        # 物资管理
        "inventory_": "物资管理组",
        "inventory_stock_": "物资管理组",
        # API 网关
        "api_": "API网关",
        "gateway_": "API网关",
        "apigw_": "API网关",
        # 消息队列
        "mq_": "中间件组",
        "kafka_": "中间件组",
        "rabbitmq_": "中间件组",
        # 数据库
        "db_": "数据库组",
        "mysql_": "数据库组",
        "oracle_": "数据库组",
        "postgresql_": "数据库组",
        # 默认
        "default": "信息科",
    }

    def __init__(
        self,
        rules: Optional[dict[str, str]] = None,
        config_file: Optional[str] = None,
    ):
        """初始化责任方映射器.

        Args:
            rules: 可选的规则字典，默认使用内置规则
            config_file: 可选的规则配置文件路径（YAML格式）
        """
        self._rules = self.DEFAULT_RULES.copy()

        # 从配置文件加载（如果提供）
        if config_file:
            self._load_from_file(config_file)

        # 用传入的规则更新（允许覆盖默认规则）
        if rules:
            self._rules.update(rules)

        # 构建前缀规则集合（排除 default）
        self._prefix_rules: list[tuple[str, str]] = []
        for prefix, party in self._rules.items():
            if prefix != "default":
                self._prefix_rules.append((prefix, party))
        # 按长度降序排列，确保更长的前缀优先匹配
        self._prefix_rules.sort(key=lambda x: len(x[0]), reverse=True)

    def _load_from_file(self, file_path: str) -> None:
        """从 YAML 文件加载规则.

        Args:
            file_path: 规则文件路径
        """
        path = Path(file_path)
        if not path.exists():
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            if "responsibility_rules" in data:
                self._rules.update(data["responsibility_rules"])
        except Exception:
            pass  # 配置文件可选，失败时使用默认规则

    def get_party(self, service_name: str) -> str:
        """根据服务名获取责任方.

        Args:
            service_name: 服务名称

        Returns:
            责任方名称
        """
        if not service_name:
            return self._rules.get("default", "信息科")

        # 精确匹配
        if service_name in self._rules:
            return self._rules[service_name]

        # 前缀匹配（按长度降序）
        for prefix, party in self._prefix_rules:
            if service_name.startswith(prefix):
                return party

        # 默认值
        return self._rules.get("default", "信息科")

    def get_party_by_interface(self, interface_name: str) -> str:
        """根据接口名获取责任方.

        与 get_party 类似，但专门用于接口名匹配。
        通常接口名包含服务名信息。

        Args:
            interface_name: 接口名称
        """
        return self.get_party(interface_name)

    def add_rule(self, prefix: str, party: str) -> None:
        """动态添加规则.

        Args:
            prefix: 服务名前缀
            party: 责任方名称
        """
        self._rules[prefix] = party
        if prefix != "default":
            self._prefix_rules.append((prefix, party))
            # 重新排序
            self._prefix_rules.sort(key=lambda x: len(x[0]), reverse=True)

    def get_all_rules(self) -> dict[str, str]:
        """获取所有规则的副本.

        Returns:
            规则字典副本
        """
        return self._rules.copy()

    def get_default_party(self) -> str:
        """获取默认责任方.

        Returns:
            默认责任方名称
        """
        return self._rules.get("default", "信息科")

    def __repr__(self) -> str:
        return f"ResponsibilityMapper(rules_count={len(self._rules)})"


def create_default_mapper() -> ResponsibilityMapper:
    """创建默认配置的责任方映射器.

    Returns:
        ResponsibilityMapper 实例
    """
    return ResponsibilityMapper()


def create_mapper_from_config(config_file: str) -> ResponsibilityMapper:
    """从配置文件创建责任方映射器.

    Args:
        config_file: 规则配置文件路径

    Returns:
        ResponsibilityMapper 实例
    """
    return ResponsibilityMapper(config_file=config_file)