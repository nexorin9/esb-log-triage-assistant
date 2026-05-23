"""Rich CLI界面：ESB日志归类工单生成器命令行工具."""

import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn
from rich.table import Table

from src.classifier import create_mock_classifier, LLMClassifier
from src.config import get_config
from src.models import BusinessCategory, SeverityLevel, ESBLogEntry
from src.parsers.universal_parser import UniversalParser
from src.responsibility_mapper import ResponsibilityMapper
from src.workorder_generator import WorkOrderGenerator


# 严重级别颜色映射
SEVERITY_COLORS = {
    SeverityLevel.CRITICAL: "bold red",
    SeverityLevel.ERROR: "red",
    SeverityLevel.WARNING: "yellow",
    SeverityLevel.INFO: "green",
}


def _get_severity_style(entry: ESBLogEntry) -> str:
    """获取日志条目的严重级别颜色样式."""
    severity = entry.get_severity()
    return SEVERITY_COLORS.get(severity, "white")


console = Console()


@click.command()
@click.option(
    "--input", "-i",
    "input_file",
    required=True,
    type=click.Path(exists=True),
    help="输入日志文件路径（支持 .json、.jsonl、.csv、.log 格式）"
)
@click.option(
    "--output", "-o",
    "output_file",
    type=click.Path(),
    help="输出文件路径（可选，不指定则仅显示到终端）"
)
@click.option(
    "--api-key",
    "api_key",
    type=str,
    help="Anthropic API密钥（也可通过环境变量 ANTHROPIC_API_KEY 设置）"
)
@click.option(
    "--mock",
    "mock_mode",
    is_flag=True,
    default=False,
    help="使用Mock模式（无需API密钥）"
)
@click.option(
    "--format", "-f",
    "output_format",
    type=click.Choice(["text", "markdown", "json", "csv", "xlsx"]),
    default="text",
    help="输出格式（仅影响文件输出）"
)
@click.option(
    "--include-raw",
    "include_raw_log",
    is_flag=True,
    default=False,
    help="工单中包含原始日志摘要"
)
@click.option(
    "--config",
    "config_file",
    type=click.Path(exists=True),
    help="责任方映射规则配置文件路径"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    default=False,
    help="显示详细处理信息"
)
def main(
    input_file: str,
    output_file: str | None,
    api_key: str | None,
    mock_mode: bool,
    output_format: str,
    include_raw_log: bool,
    config_file: str | None,
    verbose: bool,
):
    """ESB接口日志智能归类工单生成器.

    读取接口错误日志，自动归类为「业务语义+可能责任方+建议排查顺序」，
    直接生成可粘贴进工单的中文描述。
    """
    console.print(Panel.fit(
        "[bold cyan]ESB Log Triage Assistant[/bold cyan]\n"
        "ESB接口日志智能归类工单生成器",
        border_style="cyan"
    ))

    # 加载配置
    config = get_config()

    # 合并 API key
    if api_key:
        config.api_key = api_key
    if mock_mode:
        config.mock_mode = True

    # 显示配置信息
    if verbose:
        console.print(f"[dim]输入文件: {input_file}[/dim]")
        console.print(f"[dim]Mock模式: {config.mock_mode}[/dim]")
        console.print(f"[dim]并发数: {config.max_concurrency}[/dim]")

    # 步骤1：解析日志
    console.print("\n[bold yellow]步骤1:[/bold yellow] 解析日志文件...")
    try:
        parser = UniversalParser()
        log_batch = parser.parse_file(input_file)
        console.print(f"[green]成功解析 {log_batch.total_count} 条日志[/green]")
    except Exception as e:
        console.print(f"[red]解析失败: {e}[/red]")
        sys.exit(1)

    if log_batch.total_count == 0:
        console.print("[yellow]日志文件为空，退出[/yellow]")
        sys.exit(0)

    # 步骤2：责任方映射
    console.print("\n[bold yellow]步骤2:[/bold yellow] 加载责任方映射规则...")
    try:
        if config_file:
            mapper = ResponsibilityMapper(config_file=config_file)
        else:
            mapper = ResponsibilityMapper()
        console.print(f"[green]已加载 {len(mapper.get_all_rules())} 条规则[/green]")
    except Exception as e:
        console.print(f"[red]加载规则失败: {e}[/red]")
        sys.exit(1)

    # 步骤3：LLM语义分类
    console.print("\n[bold yellow]步骤3:[/bold yellow] LLM语义分类...")
    if config.mock_mode:
        console.print("[dim]使用 Mock 模式（无需API密钥）[/dim]")

    try:
        if config.mock_mode or not config.api_key:
            classifier = create_mock_classifier()
        else:
            classifier = LLMClassifier(
                api_key=config.api_key,
                mock_mode=config.mock_mode,
                max_concurrency=config.max_concurrency,
            )

        # 批量分类
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage}%"),
            console=console,
        ) as progress:
            task = progress.add_task("分类中...", total=log_batch.total_count)

            categories = []
            parties = []

            for idx, entry in enumerate(log_batch.entries):
                category = classifier.classify_single(entry)
                party = mapper.get_party(entry.service_name)
                categories.append(category)
                parties.append(party)

                # 模拟进度（因为是串行）
                progress.update(task, completed=idx + 1)

        console.print(f"[green]分类完成，共处理 {len(categories)} 条[/green]")

    except Exception as e:
        console.print(f"[red]分类失败: {e}[/red]")
        sys.exit(1)

    # 步骤4：生成工单
    console.print("\n[bold yellow]步骤4:[/bold yellow] 生成工单...")
    try:
        generator = WorkOrderGenerator(include_raw_log=include_raw_log)
        result = generator.generate_batch(
            log_entries=log_batch.entries,
            categories=categories,
            responsibility_parties=parties,
        )
        console.print(f"[green]生成 {result.total_count} 条工单[/green]")
    except Exception as e:
        console.print(f"[red]工单生成失败: {e}[/red]")
        sys.exit(1)

    # 步骤5：输出结果
    console.print("\n[bold yellow]步骤5:[/bold yellow] 输出结果...")

    # 显示摘要表格
    _display_summary_table(result, console)

    # 显示工单列表表格
    _display_workorders_table(result, console)

    # 如果指定了输出文件，写入文件
    if output_file:
        try:
            _write_output_file(result, output_file, output_format, generator)
            console.print(f"[green]结果已保存到: {output_file}[/green]")
        except Exception as e:
            console.print(f"[red]写入文件失败: {e}[/red]")
            sys.exit(1)
    else:
        # 显示前10条工单详情
        _display_workorders_preview(result, console)


def _display_summary_table(result, console):
    """显示工单摘要表格."""
    table = Table(title="工单分类统计", show_header=True, header_style="bold magenta")
    table.add_column("业务分类", style="cyan")
    table.add_column("数量", justify="right", style="yellow")
    table.add_column("说明", style="dim")

    category_descriptions = {
        BusinessCategory.NETWORK: "网络连接问题",
        BusinessCategory.DATA: "数据格式问题",
        BusinessCategory.AUTH: "认证授权问题",
        BusinessCategory.PARAMETER: "参数错误问题",
        BusinessCategory.SERVICE: "服务不可用",
        BusinessCategory.TIMEOUT: "超时问题",
        BusinessCategory.UNKNOWN: "未知问题",
    }

    for cat_name, count in result.category_summary.items():
        # 查找对应的枚举
        cat_enum = None
        for ce in BusinessCategory:
            if ce.value == cat_name:
                cat_enum = ce
                break

        desc = category_descriptions.get(cat_enum, "")
        table.add_row(cat_name, str(count), desc)

    console.print(table)

    # 严重级别统计
    severity_table = Table(title="严重级别统计", show_header=True, header_style="bold magenta")
    severity_table.add_column("严重级别", style="cyan")
    severity_table.add_column("数量", justify="right", style="yellow")

    severity_counts: dict[str, int] = {}
    for wo in result.work_orders:
        sev = wo.severity.value
        severity_counts[sev] = severity_counts.get(sev, 0) + 1

    for sev in [SeverityLevel.CRITICAL.value, SeverityLevel.ERROR.value,
                SeverityLevel.WARNING.value, SeverityLevel.INFO.value]:
        count = severity_counts.get(sev, 0)
        if count > 0:
            sev_style = SEVERITY_COLORS.get(SeverityLevel(sev), "white")
            severity_table.add_row(f"[{sev_style}]{sev}[/{sev_style}]", str(count))

    console.print(severity_table)


def _display_workorders_table(result, console):
    """显示工单列表表格."""
    table = Table(
        title="工单列表",
        show_header=True,
        header_style="bold cyan",
        show_lines=True,
        box=None
    )
    table.add_column("编号", justify="right", style="cyan", width=4)
    table.add_column("业务语义", style="yellow", width=12)
    table.add_column("责任方", style="magenta", width=15)
    table.add_column("严重级别", style="white", width=10)
    table.add_column("接口名称", style="dim", width=25)
    table.add_column("错误码", style="red", width=12)
    table.add_column("时间", style="dim", width=19)

    for idx, wo in enumerate(result.work_orders, 1):
        sev_style = SEVERITY_COLORS.get(wo.severity, "white")
        timestamp_str = wo.log_entry.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        table.add_row(
            str(idx),
            wo.business_category.value,
            wo.responsibility_party,
            f"[{sev_style}]{wo.severity.value}[/{sev_style}]",
            wo.log_entry.interface_name[:25] if len(wo.log_entry.interface_name) > 25
                else wo.log_entry.interface_name,
            wo.log_entry.error_code,
            timestamp_str,
        )

    console.print(table)


def _display_workorders_preview(result, console):
    """显示工单预览（前10条）."""
    console.print("\n[bold]工单详情预览（前10条）：[/bold]")

    for idx, wo in enumerate(result.work_orders[:10], 1):
        _display_single_workorder_panel(wo, idx, console)


def _display_single_workorder_panel(wo, index: int, console: Console):
    """显示单条工单的完整信息Panel.

    展示：业务语义、责任方、排查建议、原始摘要。
    """
    sev_style = SEVERITY_COLORS.get(wo.severity, "white")
    border_style = "red" if wo.severity in (SeverityLevel.CRITICAL, SeverityLevel.ERROR) else \
                   "yellow" if wo.severity == SeverityLevel.WARNING else "green"

    # 构建详情内容
    detail_lines = [
        f"[bold cyan]接口名称:[/bold cyan] {wo.log_entry.interface_name}",
        f"[bold cyan]服务名称:[/bold cyan] {wo.log_entry.service_name}",
        f"[bold cyan]调用方:[/bold cyan] {wo.log_entry.caller}",
        f"[bold cyan]时间戳:[/bold cyan] {wo.log_entry.timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        f"[bold yellow]业务语义:[/bold yellow] [{sev_style}]{wo.business_category.value}[/{sev_style}]",
        f"[bold yellow]责任方:[/bold yellow] {wo.responsibility_party}",
        f"[bold yellow]排查顺序:[/bold yellow] 第{wo.investigation_order}优先",
        f"[bold yellow]严重级别:[/bold yellow] [{sev_style}]{wo.severity.value}[/{sev_style}]",
        "",
        f"[bold red]错误码:[/bold red] {wo.log_entry.error_code}",
        f"[bold red]错误信息:[/bold red] {wo.log_entry.error_message}",
        "",
        f"[bold green]工单描述:[/bold green]\n{wo.description}",
    ]

    # 如果有原始摘要，添加到末尾
    if wo.raw_log_summary:
        detail_lines.extend([
            "",
            f"[bold dim]原始日志摘要:[/bold dim] {wo.raw_log_summary}",
        ])

    panel = Panel(
        "\n".join(detail_lines),
        title=f"[bold]工单 #{index}[/bold] [dim]({wo.severity.value})[/dim]",
        border_style=border_style,
        width=100,
    )
    console.print(panel)


def _display_workorders_detail_all(result, console):
    """显示所有工单的完整详情（每条都详细展示）."""
    console.print(f"\n[bold]工单完整详情（共 {result.total_count} 条）：[/bold]")

    for idx, wo in enumerate(result.work_orders, 1):
        _display_single_workorder_panel(wo, idx, console)
        console.print()  # 工单之间空一行


def _write_output_file(result, output_file: str, output_format: str, generator: WorkOrderGenerator):
    """写入输出文件."""
    output_path = Path(output_file)

    if output_format == "text":
        generator.export_to_text(result, output_file)
    elif output_format == "markdown":
        generator.export_to_markdown(result, output_file)
    elif output_format == "json":
        import json
        from datetime import datetime
        data = {
            "total_count": result.total_count,
            "category_summary": result.category_summary,
            "processed_at": result.processed_at.isoformat(),
            "work_orders": [
                {
                    "interface_name": wo.log_entry.interface_name,
                    "service_name": wo.log_entry.service_name,
                    "business_category": wo.business_category.value,
                    "responsibility_party": wo.responsibility_party,
                    "investigation_order": wo.investigation_order,
                    "severity": wo.severity.value,
                    "description": wo.description,
                }
                for wo in result.work_orders
            ]
        }
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    elif output_format == "csv":
        import csv
        with open(output_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "接口名称", "服务名称", "调用方", "错误码",
                "业务分类", "责任方", "排查顺序", "严重级别", "描述"
            ])
            for wo in result.work_orders:
                writer.writerow([
                    wo.log_entry.interface_name,
                    wo.log_entry.service_name,
                    wo.log_entry.caller,
                    wo.log_entry.error_code,
                    wo.business_category.value,
                    wo.responsibility_party,
                    wo.investigation_order,
                    wo.severity.value,
                    wo.description,
                ])
    elif output_format == "xlsx":
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "ESB工单"

            # 表头
            headers = [
                "接口名称", "服务名称", "调用方", "错误码",
                "业务分类", "责任方", "排查顺序", "严重级别", "描述"
            ]
            ws.append(headers)

            # 数据行
            for wo in result.work_orders:
                ws.append([
                    wo.log_entry.interface_name,
                    wo.log_entry.service_name,
                    wo.log_entry.caller,
                    wo.log_entry.error_code,
                    wo.business_category.value,
                    wo.responsibility_party,
                    wo.investigation_order,
                    wo.severity.value,
                    wo.description,
                ])

            wb.save(output_path)
        except ImportError:
            console = Console()
            console.print("[red]请先安装 openpyxl: pip install openpyxl[/red]")
            raise


if __name__ == "__main__":
    main()