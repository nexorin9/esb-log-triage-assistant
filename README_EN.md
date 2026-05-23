# ESB Log Intelligent Classification Work Order Generator

Reads hospital ESB (Enterprise Service Bus) interface error logs, automatically classifies them into "business semantics + probable responsible party + suggested troubleshooting order", and directly generates Chinese descriptions that can be pasted into work orders.

## Features

- **Multi-format Log Parsing**: Supports JSON Lines, CSV, LOG and other formats
- **Intelligent Semantic Classification**: LLM-based zero-shot classification for automatic business semantics recognition
- **Responsibility Mapping**: Rule-based mapping using service name/interface name prefixes to quickly locate responsible parties
- **Rich CLI Interface**: Colorful output, progress display, table rendering
- **Multi-format Export**: Supports TXT, Markdown, JSON, CSV, and Excel format export

## Installation

```bash
# Clone the project
git clone <repository-url>
cd esb-log-triage-assistant

# Install dependencies
pip install -r requirements.txt

# Configure API Key
cp .env.example .env
# Edit .env to add your ANTHROPIC_API_KEY
```

## Usage

```bash
# Basic usage
python -m esb_log_triage_assistant --input data/sample_logs.jsonl --output workorders.md

# Specify API Key
python -m esb_log_triage_assistant --input logs/esb.jsonl --api-key sk-ant-xxxxx

# Specify output format
python -m esb_log_triage_assistant --input logs/esb.jsonl --format json --output workorders.json

# Batch processing
python -m esb_log_triage_assistant --input data/ --recursive
```

## Command Line Arguments

| Argument | Description |
|----------|-------------|
| `--input`, `-i` | Input log file path or directory |
| `--output`, `-o` | Output file path (default: output to terminal) |
| `--format`, `-f` | Output format: `text` (default), `markdown`, `json`, `csv`, `xlsx` |
| `--api-key` | Anthropic API Key (can also be configured via .env) |
| `--config` | Config file path (default `config/responsibility_rules.yaml`) |
| `--mock` | Use Mock mode (no API Key required) |
| `--verbose`, `-v` | Output detailed logs |

## Example Output

```
╔══════════════════════════════════════════════════════════════════╗
║  ESB Interface Log Work Order #001                                ║
╠══════════════════════════════════════════════════════════════════╣
║  Business Semantics: Network Timeout - Third-party Service Response Timeout  ║
║  Probable Responsible Party: Third-party HIS Vendor / Network Team            ║
║  Suggested Troubleshooting Order:                                  ║
║    1. Check third-party HIS service status (phone: 400-xxx)        ║
║    2. Check network connectivity (telnet his.example.com 8080)     ║
║    3. Check ESB gateway timeout configuration                       ║
║  Original Log Summary: Call timeout on POST /api/his/patients      ║
╚══════════════════════════════════════════════════════════════════╝
```

## Project Structure

```
esb-log-triage-assistant/
├── src/
│   ├── __init__.py
│   ├── __main__.py
│   ├── models.py          # Data models
│   ├── config.py          # Configuration management
│   ├── cli.py             # CLI main entry
│   ├── parsers/           # Log parsers
│   ├── classifier.py     # LLM semantic classifier
│   ├── responsibility_mapper.py  # Responsibility mapping
│   └── workorder_generator.py    # Work order generator
├── config/
│   ├── responsibility_rules.yaml  # Responsibility rules
│   └── categories.yaml             # Business category dictionary
├── data/
│   └── sample_logs.jsonl  # Sample logs
├── tests/                 # Test suite
├── .env.example           # Environment variable example
├── requirements.txt       # Dependency list
└── README.md
```

## Development

```bash
# Run tests
pytest tests/ -v

# Coverage report
pytest tests/ --cov=src --cov-report=term-missing

# Format check
ruff check src/
```

## Troubleshooting

**Q: Getting "API Key not found"**
- Check if `.env` file contains `ANTHROPIC_API_KEY`
- Or use `--api-key` parameter to pass it directly

**Q: Classification results are inaccurate**
- Check if `config/categories.yaml` matches your business categories
- You can adjust the responsibility mapping rules in `config/responsibility_rules.yaml`

**Q: Parsing failures**
- Confirm the log format is supported (JSON Lines / CSV / LOG)
- Check detailed error information in `--verbose` output

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
