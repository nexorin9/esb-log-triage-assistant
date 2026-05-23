"""CSV格式日志解析器."""

import csv
from pathlib import Path
from typing import Optional

from src.models import ESBLogEntry, LogBatch


class CsvParser:
    """CSV格式日志解析器.

    支持带有表头的CSV日志文件。
    """

    def __init__(self, encoding: str = "utf-8"):
        """初始化解析器.

        Args:
            encoding: 文件编码，默认 utf-8
        """
        self.encoding = encoding

    def parse_file(self, file_path: str) -> LogBatch:
        """解析CSV日志文件.

        Args:
            file_path: 日志文件路径

        Returns:
            LogBatch: 包含解析后的日志条目

        Raises:
            FileNotFoundError: 文件不存在
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"日志文件不存在: {file_path}")

        entries: list[ESBLogEntry] = []

        with open(path, "r", encoding=self.encoding, newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = reader.fieldnames or []

            for row in reader:
                try:
                    # 字段名映射
                    mapped = self._map_fields(row, fieldnames)
                    entry = ESBLogEntry(**mapped)
                    entry.raw_log = ",".join(row.values())
                    entries.append(entry)
                except Exception:
                    continue

        batch = LogBatch(
            entries=entries,
            total_count=len(entries),
            source_file=str(path),
        )

        return batch

    def _map_fields(self, row: dict, fieldnames: list[str]) -> dict:
        """字段名标准化映射.

        Args:
            row: CSV行数据
            fieldnames: CSV表头

        Returns:
            标准化后的字段字典
        """
        field_mappings = {
            # interface_name
            "interface": "interface_name",
            "interfaceName": "interface_name",
            "interface_name": "interface_name",
            "api_name": "interface_name",
            "apiName": "interface_name",
            "endpoint": "interface_name",
            # error_code
            "code": "error_code",
            "errorCode": "error_code",
            "error_code": "error_code",
            "status": "error_code",
            "statusCode": "error_code",
            # error_message
            "message": "error_message",
            "errorMessage": "error_message",
            "error_message": "error_message",
            "msg": "error_message",
            "reason": "error_message",
            # timestamp
            "time": "timestamp",
            "datetime": "timestamp",
            "dateTime": "timestamp",
            "timestamp": "timestamp",
            "ts": "timestamp",
            "created_at": "timestamp",
            # service_name
            "service": "service_name",
            "serviceName": "service_name",
            "service_name": "service_name",
            "server": "service_name",
            "module": "service_name",
            # caller
            "caller": "caller",
            "call": "caller",
            "invoke": "caller",
            "client": "caller",
            "source": "caller",
        }

        result = {}
        for key, value in row.items():
            mapped_key = field_mappings.get(key, key)
            result[mapped_key] = value.strip() if value else value

        return result