"""多格式自动识别解析器."""

from pathlib import Path
from typing import Optional

from src.models import ESBLogEntry, LogBatch
from src.parsers.json_parser import JSONLinesParser
from src.parsers.csv_parser import CsvParser


class UniversalParser:
    """通用日志解析器，根据文件扩展名自动选择解析器.

    支持 .json, .jsonl, .csv, .log 扩展名。
    """

    def __init__(self, encoding: str = "utf-8"):
        """初始化解析器.

        Args:
            encoding: 文件编码，默认 utf-8
        """
        self.encoding = encoding
        self.json_parser = JSONLinesParser(encoding)
        self.csv_parser = CsvParser(encoding)

    def parse_file(self, file_path: str) -> LogBatch:
        """根据文件扩展名自动选择解析器解析文件.

        Args:
            file_path: 日志文件路径

        Returns:
            LogBatch: 包含解析后的日志条目

        Raises:
            ValueError: 不支持的文件格式
        """
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix in (".json", ".jsonl"):
            return self.json_parser.parse_file(file_path)
        elif suffix == ".csv":
            return self.csv_parser.parse_file(file_path)
        elif suffix == ".log":
            # .log 文件默认当作 JSON Lines 处理
            return self.json_parser.parse_file(file_path)
        else:
            # 尝试根据内容自动判断
            return self._detect_and_parse(path)

    def _detect_and_parse(self, path: Path) -> LogBatch:
        """检测文件内容并选择合适的解析器.

        Args:
            path: 文件路径

        Returns:
            LogBatch

        Raises:
            ValueError: 无法确定文件格式
        """
        with open(path, "r", encoding=self.encoding) as f:
            first_line = f.readline().strip()

        if not first_line:
            return LogBatch(entries=[], total_count=0, source_file=str(path))

        if first_line.startswith("{"):
            return self.json_parser.parse_file(str(path))
        elif "," in first_line and '"' not in first_line[:10]:
            # 可能是 CSV（简单判断：没有引号开头的 JSON）
            return self.csv_parser.parse_file(str(path))
        else:
            # 默认当作 JSON Lines
            return self.json_parser.parse_file(str(path))

    def parse_line(self, line: str, format_hint: Optional[str] = None) -> Optional[ESBLogEntry]:
        """解析单行日志.

        Args:
            line: 日志行
            format_hint: 格式提示 ("json" 或 "csv")

        Returns:
            ESBLogEntry 或 None
        """
        if format_hint == "csv":
            return self.csv_parser.parse_file(line) if Path(line).exists() else None
        else:
            return self.json_parser.parse_line(line)