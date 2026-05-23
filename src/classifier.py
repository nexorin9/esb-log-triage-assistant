"""LLM语义分类器：将ESB日志归类为业务语义分类."""

import asyncio
import os
from typing import Optional

import anthropic
from pydantic import Field

from src.models import BusinessCategory, ESBLogEntry


# 业务语义分类描述字典
CATEGORY_DESCRIPTIONS: dict[BusinessCategory, str] = {
    BusinessCategory.NETWORK: "网络连接、TCP/UDP通信、网络超时、连接被拒绝、DNS解析失败等网络层问题",
    BusinessCategory.DATA: "数据格式错误、Schema不匹配、NULL值处理、数据验证失败、编码问题等数据层问题",
    BusinessCategory.AUTH: "认证失败、授权被拒、Token无效、凭证过期、权限不足等安全相关问题",
    BusinessCategory.PARAMETER: "参数错误、参数缺失、参数类型不匹配、参数值超范围等调用方参数问题",
    BusinessCategory.SERVICE: "服务不可用、服务宕机、服务重启、熔断触发等服务端问题",
    BusinessCategory.TIMEOUT: "请求超时、响应超时、连接超时等时效性问题",
    BusinessCategory.UNKNOWN: "无法明确归类的未知问题",
}

# 零样本分类Prompt模板
ZERO_SHOT_CLASSIFICATION_PROMPT = """你是一位医院信息系统ESB接口日志分析专家。请根据以下ESB接口错误日志，将其归类为最合适的业务语义分类。

## 可选分类（必须且只能选择一个）：
{category_options}

## 错误日志信息：
- 接口名称：{interface_name}
- 服务名称：{service_name}
- 调用方：{caller}
- 错误码：{error_code}
- 错误信息：{error_message}
- 时间戳：{timestamp}

## 分析要求：
1. 首先理解错误信息的内容和含义
2. 结合接口名称和服务名称的语义
3. 从上述分类中选择最合适的一个
4. 输出格式：只需输出分类名称，不需要其他解释

## 输出：
分类："""

ZERO_SHOT_BATCH_PROMPT = """你是一位医院信息系统ESB接口日志分析专家。请分析以下多条ESB接口错误日志，为每条日志归类。

## 可选分类（每条日志必须且只能选择一个）：
{category_options}

## 错误日志列表：
{log_entries}

## 输出格式（每行一条）：
序号 | 分类 | 简要归因
---|---
1 | 网络类 | 原因...
2 | 数据类 | 原因...
...

## 输出："""


class LLMClassifier:
    """LLM语义分类器.

    使用零样本分类将ESB日志归类为业务语义分类。
    支持mock模式和真实API调用。
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_base_url: str = "https://api.anthropic.com",
        model: str = "claude-sonnet-4-20250514",
        max_concurrency: int = 5,
        mock_mode: bool = False,
    ):
        """初始化LLM分类器.

        Args:
            api_key: Anthropic API密钥，若为None则使用环境变量
            api_base_url: API基础URL
            model: 使用的模型名称
            max_concurrency: 最大并发数
            mock_mode: 是否使用mock模式（返回预设分类）
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.api_base_url = api_base_url
        self.model = model
        self.max_concurrency = max_concurrency
        self.mock_mode = mock_mode or os.getenv("MOCK_MODE", "false").lower() in ("true", "1", "yes")

        self._client: Optional[anthropic.Anthropic] = None

    @property
    def client(self) -> anthropic.Anthropic:
        """获取Anthropic客户端（延迟初始化）."""
        if self._client is None:
            self._client = anthropic.Anthropic(
                api_key=self.api_key,
                base_url=self.api_base_url,
            )
        return self._client

    def _build_category_options(self) -> str:
        """构建分类选项字符串."""
        lines = []
        for cat, desc in CATEGORY_DESCRIPTIONS.items():
            lines.append(f"- {cat.value}：{desc}")
        return "\n".join(lines)

    def _classify_with_mock(self, log_entry: ESBLogEntry) -> BusinessCategory:
        """使用mock模式进行分类（无需API）.

        Args:
            log_entry: 日志条目

        Returns:
            业务分类
        """
        # 根据错误信息的关键词进行简单规则匹配
        msg = log_entry.error_message.lower()
        interface = log_entry.interface_name.lower()
        service = log_entry.service_name.lower()

        # 超时类优先
        if any(k in msg for k in ["timeout", "超时", "timed out", "connection timeout"]):
            return BusinessCategory.TIMEOUT

        # 网络类
        if any(k in msg for k in ["network", "网络", "connection", "连接", "refused", "dns"]):
            return BusinessCategory.NETWORK

        # 认证类
        if any(k in msg for k in ["auth", "认证", "credential", "权限", "token", "unauthorized", "forbidden"]):
            return BusinessCategory.AUTH

        # 参数类
        if any(k in msg for k in ["parameter", "参数", "invalid", "非法", "格式", "required"]):
            return BusinessCategory.PARAMETER

        # 数据类
        if any(k in msg for k in ["data", "数据", "null", "空", "schema", "format", "parse"]):
            return BusinessCategory.DATA

        # 服务类
        if any(k in msg for k in ["service", "服务", "unavailable", "不可用", "internal", "server error"]):
            return BusinessCategory.SERVICE

        # 如果接口名包含线索
        if any(k in interface for k in ["auth", "login", "token"]):
            return BusinessCategory.AUTH
        if any(k in interface for k in ["timeout"]):
            return BusinessCategory.TIMEOUT
        if any(k in service for k in ["network", "http", "tcp"]):
            return BusinessCategory.NETWORK

        return BusinessCategory.UNKNOWN

    def classify_single(self, log_entry: ESBLogEntry) -> BusinessCategory:
        """对单条日志进行分类.

        Args:
            log_entry: 日志条目

        Returns:
            业务分类
        """
        if self.mock_mode or not self.api_key:
            return self._classify_with_mock(log_entry)

        prompt = ZERO_SHOT_CLASSIFICATION_PROMPT.format(
            category_options=self._build_category_options(),
            interface_name=log_entry.interface_name,
            service_name=log_entry.service_name,
            caller=log_entry.caller,
            error_code=log_entry.error_code,
            error_message=log_entry.error_message,
            timestamp=log_entry.timestamp.isoformat() if log_entry.timestamp else "N/A",
        )

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=50,
                messages=[
                    {"role": "user", "content": prompt}
                ],
            )
            result = response.content[0].text.strip()

            # 解析结果
            for cat in BusinessCategory:
                if cat.value in result:
                    return cat
            return BusinessCategory.UNKNOWN

        except Exception:
            # API调用失败时降级到mock
            return self._classify_with_mock(log_entry)

    async def _classify_single_async(self, log_entry: ESBLogEntry) -> BusinessCategory:
        """异步对单条日志进行分类.

        Args:
            log_entry: 日志条目

        Returns:
            业务分类
        """
        if self.mock_mode or not self.api_key:
            return self._classify_with_mock(log_entry)

        prompt = ZERO_SHOT_CLASSIFICATION_PROMPT.format(
            category_options=self._build_category_options(),
            interface_name=log_entry.interface_name,
            service_name=log_entry.service_name,
            caller=log_entry.caller,
            error_code=log_entry.error_code,
            error_message=log_entry.error_message,
            timestamp=log_entry.timestamp.isoformat() if log_entry.timestamp else "N/A",
        )

        try:
            response = await asyncio.to_thread(
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=50,
                    messages=[
                        {"role": "user", "content": prompt}
                    ],
                )
            )
            result = response.content[0].text.strip()

            for cat in BusinessCategory:
                if cat.value in result:
                    return cat
            return BusinessCategory.UNKNOWN

        except Exception:
            return self._classify_with_mock(log_entry)

    def classify_batch(self, log_entries: list[ESBLogEntry]) -> list[BusinessCategory]:
        """批量分类日志条目（串行）.

        Args:
            log_entries: 日志条目列表

        Returns:
            分类结果列表
        """
        return [self.classify_single(entry) for entry in log_entries]

    async def classify_batch_async(
        self,
        log_entries: list[ESBLogEntry],
        progress_callback: Optional[callable] = None,
    ) -> list[BusinessCategory]:
        """批量分类日志条目（并发，带进度回调）.

        Args:
            log_entries: 日志条目列表
            progress_callback: 进度回调函数，参数为 (已完成数, 总数)

        Returns:
            分类结果列表
        """
        results: list[BusinessCategory] = []
        semaphore = asyncio.Semaphore(self.max_concurrency)

        async def classify_with_semaphore(entry: ESBLogEntry, index: int) -> tuple[int, BusinessCategory]:
            async with semaphore:
                result = await self._classify_single_async(entry)
                if progress_callback:
                    progress_callback(index + 1, len(log_entries))
                return index, result

        tasks = [
            classify_with_semaphore(entry, i)
            for i, entry in enumerate(log_entries)
        ]

        # 按顺序收集结果以保持顺序
        task_results = await asyncio.gather(*tasks)
        task_results.sort(key=lambda x: x[0])

        for _, category in task_results:
            results.append(category)

        return results

    def get_category_description(self, category: BusinessCategory) -> str:
        """获取分类的中文描述.

        Args:
            category: 业务分类

        Returns:
            分类描述
        """
        return CATEGORY_DESCRIPTIONS.get(category, "未知分类")


def create_classifier(
    api_key: Optional[str] = None,
    mock_mode: bool = False,
    max_concurrency: int = 5,
) -> LLMClassifier:
    """创建分类器的工厂函数.

    Args:
        api_key: API密钥
        mock_mode: 是否使用mock模式
        max_concurrency: 最大并发数

    Returns:
        LLMClassifier实例
    """
    return LLMClassifier(
        api_key=api_key,
        mock_mode=mock_mode,
        max_concurrency=max_concurrency,
    )


def create_mock_classifier() -> LLMClassifier:
    """创建mock模式分类器.

    Returns:
        LLMClassifier实例（mock模式）
    """
    return LLMClassifier(mock_mode=True)