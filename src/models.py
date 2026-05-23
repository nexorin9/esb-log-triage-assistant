"""数据模型模块：ESB日志条目与工单数据结构."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class SeverityLevel(str, Enum):
    """日志严重级别枚举."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class BusinessCategory(str, Enum):
    """业务语义分类枚举."""

    NETWORK = "网络类"
    DATA = "数据类"
    AUTH = "认证类"
    PARAMETER = "参数类"
    SERVICE = "服务类"
    TIMEOUT = "超时类"
    UNKNOWN = "未知类"


class ESBLogEntry(BaseModel):
    """ESB日志条目数据模型."""

    interface_name: str = Field(..., description="接口名称")
    error_code: str = Field(..., description="错误码")
    error_message: str = Field(..., description="错误信息")
    timestamp: datetime = Field(..., description="日志时间戳")
    service_name: str = Field(..., description="服务名称")
    caller: str = Field(..., description="调用方")
    raw_log: Optional[str] = Field(None, description="原始日志文本")

    @field_validator("timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, v):
        """解析时间戳，支持多种格式."""
        if isinstance(v, datetime):
            return v
        if isinstance(v, str):
            # 尝试多种时间格式
            formats = [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S",
                "%Y/%m/%d %H:%M:%S",
                "%Y-%m-%d %H:%M:%S.%f",
            ]
            for fmt in formats:
                try:
                    return datetime.strptime(v, fmt)
                except ValueError:
                    continue
            # 如果都无法解析，返回当前时间
            return datetime.now()
        return datetime.now()

    @field_validator("error_code", mode="before")
    @classmethod
    def parse_error_code(cls, v):
        """确保错误码是字符串."""
        return str(v) if v is not None else "UNKNOWN"

    def get_severity(self) -> SeverityLevel:
        """根据错误码判断严重级别."""
        code = self.error_code.upper()
        if code.startswith("CRITICAL") or "FATAL" in code:
            return SeverityLevel.CRITICAL
        if code.startswith("ERR") or "ERROR" in code:
            return SeverityLevel.ERROR
        if code.startswith("WARN") or "WARNING" in code:
            return SeverityLevel.WARNING
        return SeverityLevel.INFO

    def get_business_category_hint(self) -> Optional[BusinessCategory]:
        """根据错误信息关键词判断业务分类提示."""
        msg = self.error_message.lower()
        if any(k in msg for k in ["timeout", "超时", "timed out"]):
            return BusinessCategory.TIMEOUT
        if any(k in msg for k in ["auth", "认证", "credential", "权限", "token"]):
            return BusinessCategory.AUTH
        if any(k in msg for k in ["network", "网络", "connection", "连接", "refused"]):
            return BusinessCategory.NETWORK
        if any(k in msg for k in ["parameter", "参数", "invalid", "非法", "格式"]):
            return BusinessCategory.PARAMETER
        if any(k in msg for k in ["data", "数据", "null", "空", "schema"]):
            return BusinessCategory.DATA
        if any(k in msg for k in ["service", "服务", "unavailable", "不可用"]):
            return BusinessCategory.SERVICE
        return BusinessCategory.UNKNOWN


class LogBatch(BaseModel):
    """批量日志模型."""

    entries: list[ESBLogEntry] = Field(default_factory=list, description="日志条目列表")
    total_count: int = Field(0, description="总条目数")
    source_file: Optional[str] = Field(None, description="来源文件路径")

    @field_validator("total_count", mode="before")
    @classmethod
    def calc_total(cls, v, info):
        """自动计算总数."""
        entries = info.data.get("entries", [])
        return len(entries) if entries else (v or 0)

    def get_entries_by_severity(self, severity: SeverityLevel) -> list[ESBLogEntry]:
        """按严重级别筛选日志."""
        return [e for e in self.entries if e.get_severity() == severity]

    def get_error_summary(self) -> dict[str, int]:
        """获取错误级别统计."""
        summary: dict[str, int] = {s.value: 0 for s in SeverityLevel}
        for entry in self.entries:
            summary[entry.get_severity().value] += 1
        return summary


class WorkOrderEntry(BaseModel):
    """工单条目数据模型."""

    log_entry: ESBLogEntry = Field(..., description="原始日志条目")
    business_category: BusinessCategory = Field(..., description="业务语义分类")
    responsibility_party: str = Field(..., description="可能责任方")
    investigation_order: int = Field(..., description="建议排查顺序（1=优先）")
    description: str = Field(..., description="工单描述文本")
    severity: SeverityLevel = Field(..., description="严重级别")
    raw_log_summary: Optional[str] = Field(None, description="原始日志摘要")


class WorkOrderResult(BaseModel):
    """工单结果模型."""

    work_orders: list[WorkOrderEntry] = Field(default_factory=list, description="工单列表")
    total_count: int = Field(0, description="总工单数")
    category_summary: dict[str, int] = Field(default_factory=dict, description="分类统计")
    processed_at: datetime = Field(default_factory=datetime.now, description="处理时间")

    @field_validator("total_count", mode="before")
    @classmethod
    def calc_total(cls, v, info):
        """自动计算总数."""
        orders = info.data.get("work_orders", [])
        return len(orders) if orders else (v or 0)

    def get_by_category(self, category: BusinessCategory) -> list[WorkOrderEntry]:
        """按业务分类筛选工单."""
        return [wo for wo in self.work_orders if wo.business_category == category]

    def get_by_party(self, party: str) -> list[WorkOrderEntry]:
        """按责任方筛选工单."""
        return [wo for wo in self.work_orders if wo.responsibility_party == party]