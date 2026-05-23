# ESB日志智能归类工单生成器

读取医院ESB（企业服务总线）接口错误日志，自动归类为「业务语义 + 可能责任方 + 建议排查顺序」，直接生成可粘贴进工单的中文描述。

## 功能特性

- **多格式日志解析**：支持 JSON Lines、CSV、LOG 等多种格式
- **智能语义分类**：基于 LLM 的零样本分类，自动识别业务语义
- **责任方映射**：基于服务名/接口名前缀的规则映射，快速定位责任方
- **Rich CLI 界面**：彩色输出、进度显示、表格展示
- **多格式输出**：支持 TXT、Markdown、JSON、CSV、Excel 格式导出

## 安装

```bash
# 克隆项目
git clone <repository-url>
cd esb-log-triage-assistant

# 安装依赖
pip install -r requirements.txt

# 配置 API Key
cp .env.example .env
# 编辑 .env 填入您的 ANTHROPIC_API_KEY
```

## 使用方法

```bash
# 基本用法
python -m esb_log_triage_assistant --input data/sample_logs.jsonl --output workorders.md

# 指定 API Key
python -m esb_log_triage_assistant --input logs/esb.jsonl --api-key sk-ant-xxxxx

# 指定输出格式
python -m esb_log_triage_assistant --input logs/esb.jsonl --format json --output workorders.json

# 批量处理
python -m esb_log_triage_assistant --input data/ --recursive
```

## 命令行参数

| 参数 | 说明 |
|------|------|
| `--input`, `-i` | 输入日志文件路径或目录 |
| `--output`, `-o` | 输出文件路径（默认输出到终端） |
| `--format`, `-f` | 输出格式：`text`（默认）、`markdown`、`json`、`csv`、`xlsx` |
| `--api-key` | Anthropic API Key（也可通过 .env 配置） |
| `--config` | 配置文件路径（默认 `config/responsibility_rules.yaml`） |
| `--mock` | 使用 Mock 模式（无需 API Key） |
| `--verbose`, `-v` | 输出详细日志 |

## 示例输出

```
╔══════════════════════════════════════════════════════════════════╗
║  ESB接口日志工单 #001                                              ║
╠══════════════════════════════════════════════════════════════════╣
║  业务语义：网络超时 - 第三方服务响应超时                          ║
║  可能责任方：第三方HIS厂商 / 网络小组                            ║
║  建议排查顺序：                                                    ║
║    1. 检查第三方HIS服务状态（电话：400-xxx）                      ║
║    2. 检查网络连通性（telnet his.example.com 8080）              ║
║    3. 查看ESB网关超时配置                                         ║
║  原始日志摘要：Call timeout on POST /api/his/patients            ║
╚══════════════════════════════════════════════════════════════════╝
```

## 项目结构

```
esb-log-triage-assistant/
├── src/
│   ├── __init__.py
│   ├── __main__.py
│   ├── models.py          # 数据模型
│   ├── config.py          # 配置管理
│   ├── cli.py             # CLI 主入口
│   ├── parsers/           # 日志解析器
│   ├── classifier.py     # LLM 语义分类器
│   ├── responsibility_mapper.py  # 责任方映射
│   └── workorder_generator.py    # 工单生成器
├── config/
│   ├── responsibility_rules.yaml  # 责任方规则
│   └── categories.yaml             # 业务分类字典
├── data/
│   └── sample_logs.jsonl  # 示例日志
├── tests/                 # 测试套件
├── .env.example           # 环境变量示例
├── requirements.txt       # 依赖清单
└── README.md
```

## 开发

```bash
# 运行测试
pytest tests/ -v

# 覆盖率报告
pytest tests/ --cov=src --cov-report=term-missing

# 格式检查
ruff check src/
```

## 故障排查

**Q: 提示 "API Key not found"**
- 检查 `.env` 文件是否包含 `ANTHROPIC_API_KEY`
- 或使用 `--api-key` 参数直接传入

**Q: 分类结果不准确**
- 检查 `config/categories.yaml` 是否符合您的业务分类
- 可以调整 `config/responsibility_rules.yaml` 中的责任方映射规则

**Q: 解析失败**
- 确认日志格式为支持的格式（JSON Lines / CSV / LOG）
- 查看 `--verbose` 输出中的详细错误信息

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |