"""JSON格式日志解析器：支持 JSON Lines 格式."""

import json
from pathlib import Path
from typing import Optional

from src.models import ESBLogEntry, LogBatch


class JSONLinesParser:
    """JSON Lines格式日志解析器.

    每行一个JSON对象的日志格式，常见于结构化日志输出。
    """

    def __init__(self, encoding: str = "utf-8"):
        """初始化解析器.

        Args:
            encoding: 文件编码，默认 utf-8
        """
        self.encoding = encoding

    def parse_file(self, file_path: str) -> LogBatch:
        """解析JSON Lines日志文件.

        Args:
            file_path: 日志文件路径

        Returns:
            LogBatch: 包含解析后的日志条目

        Raises:
            FileNotFoundError: 文件不存在
            json.JSONDecodeError: JSON格式错误
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"日志文件不存在: {file_path}")

        entries: list[ESBLogEntry] = []
        errors: list[str] = []

        with open(path, "r", encoding=self.encoding) as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue  # 跳过空行

                try:
                    data = json.loads(line)
                    entry = self._parse_entry(data)
                    if entry:
                        entry.raw_log = line  # 保存原始日志
                        entries.append(entry)
                except json.JSONDecodeError as e:
                    errors.append(f"第{line_num}行JSON解析失败: {e}")
                except Exception as e:
                    errors.append(f"第{line_num}行处理失败: {e}")

        batch = LogBatch(
            entries=entries,
            total_count=len(entries),
            source_file=str(path),
        )

        return batch

    def parse_line(self, line: str) -> Optional[ESBLogEntry]:
        """解析单行JSON日志.

        Args:
            line: JSON格式日志行

        Returns:
            ESBLogEntry 或 None（解析失败时）
        """
        try:
            data = json.loads(line.strip())
            entry = self._parse_entry(data)
            if entry:
                entry.raw_log = line.strip()
            return entry
        except json.JSONDecodeError:
            return None
        except Exception:
            return None

    def _parse_entry(self, data: dict) -> Optional[ESBLogEntry]:
        """将字典数据解析为ESBLogEntry.

        Args:
            data: 解析后的字典

        Returns:
            ESBLogEntry 或 None（数据不完整时）
        """
        # 处理字段名映射（支持多种命名习惯）
        mapped = self._map_fields(data)

        # 检查必需字段
        required_fields = ["interface_name", "error_code", "error_message", "timestamp", "service_name", "caller"]
        for field in required_fields:
            if field not in mapped or not mapped[field]:
                # 尝试别名
                if field == "interface_name" and "interface" in mapped:
                    mapped["interface_name"] = mapped["interface"]
                elif field == "error_code" and "code" in mapped:
                    mapped["error_code"] = mapped["code"]
                elif field == "error_message" and "message" in mapped:
                    mapped["error_message"] = mapped["message"]
                elif field == "service_name" and "service" in mapped:
                    mapped["service_name"] = mapped["service"]
                elif field == "caller" and "caller" not in mapped and "call" in mapped:
                    mapped["caller"] = mapped["call"]

        try:
            return ESBLogEntry(**mapped)
        except Exception:
            return None

    def _map_fields(self, data: dict) -> dict:
        """字段名标准化映射.

        支持多种常见字段命名习惯。
        """
        field_mappings = {
            # interface_name 别名
            "interface": "interface_name",
            "interfaceName": "interface_name",
            "interface_name": "interface_name",
            "api_name": "interface_name",
            "apiName": "interface_name",
            "endpoint": "interface_name",
            # error_code 别名
            "code": "error_code",
            "errorCode": "error_code",
            "error_code": "error_code",
            "status": "error_code",
            "statusCode": "error_code",
            # error_message 别名
            "message": "error_message",
            "errorMessage": "error_message",
            "error_message": "error_message",
            "msg": "error_message",
            "reason": "error_message",
            # timestamp 别名
            "time": "timestamp",
            "datetime": "timestamp",
            "dateTime": "timestamp",
            "timestamp": "timestamp",
            "@timestamp": "timestamp",
            "ts": "timestamp",
            "created_at": "timestamp",
            # service_name 别名
            "service": "service_name",
            "serviceName": "service_name",
            "service_name": "service_name",
            "server": "service_name",
            "module": "service_name",
            # caller 别名
            "caller": "caller",
            "call": "caller",
            "invoke": "caller",
            "client": "caller",
            "source": "caller",
        }

        result = {}
        for key, value in data.items():
            mapped_key = field_mappings.get(key, key)
            result[mapped_key] = value

        return result