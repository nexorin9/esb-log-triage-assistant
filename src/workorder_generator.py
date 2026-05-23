"""工单描述生成器：将分类结果组装为可粘贴的中文工单描述文本."""

from datetime import datetime
from typing import Optional

from src.models import (
    BusinessCategory,
    ESBLogEntry,
    SeverityLevel,
    WorkOrderEntry,
    WorkOrderResult,
)


# 排查顺序建议模板
INVESTIGATION_ORDER_TEMPLATES: dict[BusinessCategory, list[str]] = {
    BusinessCategory.NETWORK: [
        "检查网络连接是否正常（ping/telnet）",
        "检查防火墙规则是否放行对应端口",
        "检查DNS解析是否正确",
        "检查目标服务是否启动",
        "检查网络带宽和延迟情况",
    ],
    BusinessCategory.DATA: [
        "检查数据格式是否符合Schema定义",
        "检查必填字段是否完整",
        "检查数据编码是否正确（UTF-8/GBK）",
        "检查数据长度是否超出限制",
        "检查特殊字符是否正确转义",
    ],
    BusinessCategory.AUTH: [
        "检查Token是否有效且未过期",
        "检查认证凭证是否正确配置",
        "检查用户权限是否足够",
        "检查认证服务是否正常运行",
        "检查密钥/证书是否在有效期内",
    ],
    BusinessCategory.PARAMETER: [
        "核对接口文档，确认参数名称是否正确",
        "检查参数类型是否匹配（字符串/数字/布尔）",
        "检查参数值是否在允许范围内",
        "检查必填参数是否全部传递",
        "检查参数格式（如日期、邮箱等）",
    ],
    BusinessCategory.SERVICE: [
        "检查目标服务进程是否存活",
        "检查服务健康状态和指标",
        "查看服务日志定位具体错误",
        "检查服务资源使用情况（CPU/内存/磁盘）",
        "如服务异常重启，排查重启原因",
    ],
    BusinessCategory.TIMEOUT: [
        "检查网络延迟和带宽",
        "检查目标服务响应时间",
        "检查是否涉及慢查询或锁等待",
        "适当增加超时时间配置",
        "检查是否需要优化业务流程",
    ],
    BusinessCategory.UNKNOWN: [
        "收集完整错误上下文信息",
        "查询相关系统健康状态",
        "联系信息科技术支持",
        "记录问题复现步骤",
    ],
}

# 严重级别对应优先级
SEVERITY_PRIORITY: dict[SeverityLevel, int] = {
    SeverityLevel.CRITICAL: 1,
    SeverityLevel.ERROR: 2,
    SeverityLevel.WARNING: 3,
    SeverityLevel.INFO: 4,
}


class WorkOrderGenerator:
    """工单描述生成器.

    将ESB日志分类结果、责任方、排查建议组装为可粘贴的中文工单描述文本。
    支持多种输出格式：纯文本、Markdown。
    """

    def __init__(self, include_raw_log: bool = False, max_raw_log_length: int = 500):
        """初始化工单生成器.

        Args:
            include_raw_log: 是否在工单中包含原始日志摘要",
            max_raw_log_length: 原始日志最大截取长度",
        """
        self.include_raw_log = include_raw_log
        self.max_raw_log_length = max_raw_log_length

    def _get_investigation_steps(self, category: BusinessCategory) -> list[str]:
        """获取某分类的排查步骤建议.

        Args:
            category: 业务分类

        Returns:
            排查步骤列表
        """
        return INVESTIGATION_ORDER_TEMPLATES.get(category, ["待确认问题分类后补充排查步骤"])

    def _truncate_raw_log(self, raw_log: Optional[str]) -> str:
        """截断原始日志.

        Args:
            raw_log: 原始日志

        Returns:
            截断后的日志
        """
        if not raw_log:
            return ""
        if len(raw_log) <= self.max_raw_log_length:
            return raw_log
        return raw_log[: self.max_raw_log_length] + "..."

    def generate_single(
        self,
        log_entry: ESBLogEntry,
        business_category: BusinessCategory,
        responsibility_party: str,
        investigation_order: int = 1,
    ) -> WorkOrderEntry:
        """生成单条工单.

        Args:
            log_entry: 原始日志条目
            business_category: 业务分类
            responsibility_party: 责任方
            investigation_order: 建议排查顺序（1=优先）

        Returns:
            WorkOrderEntry 工单条目
        """
        severity = log_entry.get_severity()
        description = self._build_description(
            log_entry=log_entry,
            business_category=business_category,
            responsibility_party=responsibility_party,
            severity=severity,
        )

        return WorkOrderEntry(
            log_entry=log_entry,
            business_category=business_category,
            responsibility_party=responsibility_party,
            investigation_order=investigation_order,
            description=description,
            severity=severity,
        )

    def _build_description(
        self,
        log_entry: ESBLogEntry,
        business_category: BusinessCategory,
        responsibility_party: str,
        severity: SeverityLevel,
    ) -> str:
        """构建工单描述文本（纯文本格式）.

        Args:
            log_entry: 日志条目
            business_category: 业务分类
            responsibility_party: 责任方
            severity: 严重级别

        Returns:
            工单描述文本
        """
        lines = []
        lines.append("=" * 60)
        lines.append("【ESB接口故障工单】")
        lines.append("=" * 60)
        lines.append("")
        lines.append(f"故障时间：{log_entry.timestamp.strftime('%Y-%m-%d %H:%M:%S') if log_entry.timestamp else '未知'}")
        lines.append(f"严重级别：{severity.value}（{self._get_severity_description(severity)}）")
        lines.append(f"接口名称：{log_entry.interface_name}")
        lines.append(f"服务名称：{log_entry.service_name}")
        lines.append(f"调用方：{log_entry.caller}")
        lines.append(f"错误码：{log_entry.error_code}")
        lines.append("")
        lines.append("【故障描述】")
        lines.append(log_entry.error_message)
        lines.append("")
        lines.append(f"【业务分类】{business_category.value}")
        lines.append(f"【可能责任方】{responsibility_party}")
        lines.append("")
        lines.append("【建议排查步骤】（按顺序执行）")

        investigation_steps = self._get_investigation_steps(business_category)
        for i, step in enumerate(investigation_steps, 1):
            lines.append(f"  {i}. {step}")

        lines.append("")
        lines.append("【原始日志摘要】")
        if self.include_raw_log and log_entry.raw_log:
            lines.append(self._truncate_raw_log(log_entry.raw_log))
        else:
            # 构造简短摘要
            summary = f"{log_entry.interface_name} | {log_entry.error_code} | {log_entry.error_message[:100]}"
            lines.append(summary)

        lines.append("")
        lines.append("=" * 60)
        lines.append("本工单由 ESB Log Triage Assistant 自动生成")
        lines.append(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        return "\n".join(lines)

    def _get_severity_description(self, severity: SeverityLevel) -> str:
        """获取严重级别描述.

        Args:
            severity: 严重级别

        Returns:
            描述文本
        """
        descriptions = {
            SeverityLevel.CRITICAL: "需要立即处理",
            SeverityLevel.ERROR: "需要尽快处理",
            SeverityLevel.WARNING: "建议关注",
            SeverityLevel.INFO: "信息记录",
        }
        return descriptions.get(severity, "未知")

    def generate_markdown(
        self,
        log_entry: ESBLogEntry,
        business_category: BusinessCategory,
        responsibility_party: str,
        investigation_order: int = 1,
    ) -> str:
        """生成Markdown格式工单.

        Args:
            log_entry: 日志条目
            business_category: 业务分类
            responsibility_party: 责任方
            investigation_order: 建议排查顺序

        Returns:
            Markdown格式工单
        """
        severity = log_entry.get_severity()
        investigation_steps = self._get_investigation_steps(business_category)

        md_lines = []
        md_lines.append("# ESB接口故障工单\n")
        md_lines.append("| 属性 | 值 |")
        md_lines.append("|------|-----|")
        md_lines.append(f"| 故障时间 | {log_entry.timestamp.strftime('%Y-%m-%d %H:%M:%S') if log_entry.timestamp else '未知'} |")
        md_lines.append(f"| 严重级别 | {severity.value} |")
        md_lines.append(f"| 接口名称 | `{log_entry.interface_name}` |")
        md_lines.append(f"| 服务名称 | `{log_entry.service_name}` |")
        md_lines.append(f"| 调用方 | {log_entry.caller} |")
        md_lines.append(f"| 错误码 | `{log_entry.error_code}` |")
        md_lines.append(f"| 业务分类 | {business_category.value} |")
        md_lines.append(f"| 可能责任方 | **{responsibility_party}** |")
        md_lines.append(f"| 排查顺序 | 第{investigation_order}优先 |")
        md_lines.append("\n## 故障描述\n")
        md_lines.append(f"```\n{log_entry.error_message}\n```\n")
        md_lines.append("\n## 建议排查步骤\n")

        for i, step in enumerate(investigation_steps, 1):
            md_lines.append(f"{i}. {step}")

        md_lines.append("\n## 原始日志摘要\n")
        if self.include_raw_log and log_entry.raw_log:
            md_lines.append(f"```\n{self._truncate_raw_log(log_entry.raw_log)}\n```\n")
        else:
            summary = f"{log_entry.interface_name} | {log_entry.error_code} | {log_entry.error_message[:100]}"
            md_lines.append(f"```\n{summary}\n```\n")

        md_lines.append("\n---\n")
        md_lines.append(f"*本工单由 ESB Log Triage Assistant 自动生成 | 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n")

        return "".join(md_lines)

    def generate_batch(
        self,
        log_entries: list[ESBLogEntry],
        categories: list[BusinessCategory],
        responsibility_parties: list[str],
    ) -> WorkOrderResult:
        """批量生成工单.

        Args:
            log_entries: 日志条目列表
            categories: 分类结果列表
            responsibility_parties: 责任方列表

        Returns:
            WorkOrderResult 工单结果
        """
        if len(log_entries) != len(categories) or len(log_entries) != len(responsibility_parties):
            raise ValueError("log_entries、categories、responsibility_parties 长度必须一致")

        # 按严重级别和分类统计
        category_summary: dict[str, int] = {}
        work_orders: list[WorkOrderEntry] = []

        # 用于优先级排序的列表
        sortable_orders: list[tuple[int, WorkOrderEntry]] = []

        for i, (log_entry, category, party) in enumerate(
            zip(log_entries, categories, responsibility_parties)
        ):
            # 计算优先级
            severity = log_entry.get_severity()
            priority = SEVERITY_PRIORITY.get(severity, 999)

            order = self.generate_single(
                log_entry=log_entry,
                business_category=category,
                responsibility_party=party,
                investigation_order=i + 1,
            )

            sortable_orders.append((priority, order))

            # 统计
            cat_key = category.value
            category_summary[cat_key] = category_summary.get(cat_key, 0) + 1

        # 按优先级排序（严重级别高的在前）
        sortable_orders.sort(key=lambda x: x[0])
        work_orders = [order for _, order in sortable_orders]

        # 更新排查顺序
        for idx, wo in enumerate(work_orders, 1):
            wo.investigation_order = idx

        return WorkOrderResult(
            work_orders=work_orders,
            total_count=len(work_orders),
            category_summary=category_summary,
            processed_at=datetime.now(),
        )

    def export_to_text(self, result: WorkOrderResult, output_path: str) -> None:
        """导出工单结果为纯文本文件.

        Args:
            result: 工单结果
            output_path: 输出文件路径
        """
        with open(output_path, "w", encoding="utf-8") as f:
            for wo in result.work_orders:
                f.write(wo.description)
                f.write("\n\n")

    def export_to_markdown(self, result: WorkOrderResult, output_path: str) -> None:
        """导出工单结果为Markdown文件.

        Args:
            result: 工单结果
            output_path: 输出文件路径
        """
        lines = []
        lines.append("# ESB接口故障工单汇总\n")
        lines.append(f"生成时间：{result.processed_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append(f"工单总数：{result.total_count}\n")
        lines.append("\n## 分类统计\n")

        for cat, count in result.category_summary.items():
            lines.append(f"- {cat}：{count}条\n")

        lines.append("\n---\n\n")

        for i, wo in enumerate(result.work_orders, 1):
            lines.append(self.generate_markdown(
                log_entry=wo.log_entry,
                business_category=wo.business_category,
                responsibility_party=wo.responsibility_party,
                investigation_order=wo.investigation_order,
            ))
            if i < len(result.work_orders):
                lines.append("\n---\n\n")

        with open(output_path, "w", encoding="utf-8") as f:
            f.write("".join(lines))


def create_generator(
    include_raw_log: bool = False,
    max_raw_log_length: int = 500,
) -> WorkOrderGenerator:
    """创建工单生成器的工厂函数.

    Args:
        include_raw_log: 是否包含原始日志
        max_raw_log_length: 原始日志最大长度

    Returns:
        WorkOrderGenerator实例
    """
    return WorkOrderGenerator(
        include_raw_log=include_raw_log,
        max_raw_log_length=max_raw_log_length,
    )