# LocalVibeCoding AI

[![Lab CI](https://github.com/farah-ben-harb/localvibecoding/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/farah-ben-harb/localvibecoding/actions/workflows/ci.yml)
[Release v1.0.0](https://github.com/farah-ben-harb/localvibecoding/releases/tag/v1.0.0)

**LocalVibeCoding AI is a Windows lab for running and comparing AI coding agents on a single PC.** OpenCode and Claude Code send requests to LiteLLM, which routes them to local Qwen3 models served by Ollama. The lab measures task success, response time, and system memory usage.

The [Windows 11 setup](docs/final-validation.md) was validated on an Intel Core i7-1165G7 with 24 GiB of RAM and an NVIDIA MX350 with 2 GiB of VRAM. The [Ubuntu GPU deployment and 30-user load test](docs/gpu-deployment-guide.md) are planned.

## Quick start

For a first installation, follow the [Windows setup guide](docs/installation-guide.md). The validated setup uses PowerShell 7.4+, Python 3.12.10, uv, Git Bash, Node.js, Ollama, and PostgreSQL. Have both `qwen3:1.7b` and `qwen3:4b` available in Ollama. The startup scripts check for at least 3 GiB of free RAM.

From the repository root in PowerShell, start the core services and check their health. These commands do not load a model.

```powershell
.\scripts\Start-Stack.ps1 -Light
.\scripts\Test-Stack.ps1
```

With both agent clients installed, run a streaming inference check and a real tool call from each agent. The test verifies that each agent returns the expected document revision.

```powershell
.\scripts\Test-Stack.ps1 -Inference -Agents
.\scripts\Stop-Stack.ps1
```

For the full stack, omit `-Light` to start Prometheus, Grafana, and the metrics exporter. The [user guide](docs/user-guide.md) covers GitHub reads, quota tests, and individual agent sessions.

## Architecture

```mermaid
flowchart LR
    OC[OpenCode] -->|Chat Completions| GW[LiteLLM]
    CC[Claude Code] -->|Messages| GW
    GW -->|Local inference| O[Ollama / Qwen3]
    GW -->|Keys and usage| DB[(PostgreSQL)]
    OC -->|stdio| MCP[Read-only MCP server]
    CC -->|stdio| MCP
    MCP --> Docs[Approved documents]
    MCP -.->|Optional HTTPS| GH[GitHub REST API]
    GW --> Exporter[Metrics exporter]
    MCP --> Exporter
    Prometheus -->|Scrape| Exporter
    Grafana -->|PromQL| Prometheus
```

- **Inference.** The default OpenCode profile uses Qwen3 1.7B. Claude Code uses Qwen3 4B. The agent benchmark uses 1.7B for both clients to keep the model constant.
- **Access control.** Each agent has a virtual key with model restrictions and request and token quotas. PostgreSQL stores usage records. Windows DPAPI protects local secrets.
- **Tools.** The Model Context Protocol (MCP) server exposes seven read-only tools. Two read approved project documents. Five retrieve repository, issue, and pull request metadata from GitHub.
- **Monitoring.** Prometheus collects service and resource metrics. Grafana displays three dashboards. Six alert rules track service health and resource pressure.

Services listen on `127.0.0.1`. Inference stays local. Optional GitHub reads require an internet connection. See the [architecture and ports](docs/architecture.md) and [security policy](security/SECURITY.md).

## Benchmark results

| Experiment | Observed result |
| --- | --- |
| [Model generation](benchmarks/models/results/benchmark_report.md) | Median output speed was **15.75 tokens/s** for Qwen3 1.7B and **5.44 tokens/s** for Qwen3 4B across 12 runs per model. |
| [Agent tasks](docs/phase6-validation.md) | OpenCode passed **13 of 24** attempts and Claude Code passed **14 of 24**. Each agent ran eight tasks three times. |
| [Concurrent requests](docs/phase9-validation.md) | All 15 warm requests passed. Aggregate throughput rose from **10.68 tokens/s** with one user to **11.75 tokens/s** with two. Each of the two users averaged 5.87 tokens/s. |

The model benchmark measures generation time inside Ollama. The load test repeats one prompt and includes queueing and request overhead. The four-user test was suspended before it began because less than 4 GiB of RAM was available. The one-task difference between agents is too small to establish a general ranking.

[Agent comparison](benchmarks/agents/results/campaign/comparison.png) · [Load chart](benchmarks/load/results/comparison.png) · [Raw load data (CSV)](benchmarks/load/results/results.csv) · [Load data (JSON)](benchmarks/load/results/results.json)

## Tests and verification

Run the unit tests from the project root after preparing the locked Python environment.

```powershell
uv pip check --python .venv312\Scripts\python.exe
.venv312\Scripts\python.exe -m unittest discover -s tests
```

[GitHub Actions](.github/workflows/ci.yml) runs the full suite on Windows and the portable subset on Ubuntu using fixtures and mocks. It also checks PowerShell scripts, Prometheus rules, configuration files, Python code, dependencies, and secrets. The [local acceptance report](docs/final-validation.md) covers live services, agent calls, key revocation, and recovery after restart.

## Documentation

| Topic | Guides |
| --- | --- |
| Setup and operations | [Installation](docs/installation-guide.md) · [Usage](docs/user-guide.md) · [Runbook](docs/operations-runbook.md) · [Recovery](docs/resilience-testing.md) |
| Agent integration | [OpenCode](docs/agents/opencode.md) · [Claude Code](docs/agents/claude-code.md) · [MCP](docs/mcp-architecture.md) · [Troubleshooting](docs/agents/troubleshooting.md) |
| Security and monitoring | [Virtual keys](docs/iam-and-virtual-keys.md) · [Hardening](docs/hardening-checklist.md) · [Metrics](docs/monitoring-metrics.md) · [Alerts](docs/alerting-runbook.md) |
| Reproducing experiments | [Models](benchmarks/models/README.md) · [Agents](benchmarks/agents/README.md) · [Load testing](benchmarks/load/README.md) · [GPU qualification](docs/gpu-qualification-plan.md) |
| Project history | [Project summary](docs/project-summary.md) · [Requirements and evidence](docs/requirements-traceability.md) · [Changelog](CHANGELOG.md) · [Roadmap](docs/roadmap.md) · [Contribution rules](AGENTS.md) |

The detailed guides and validation reports are in French.
