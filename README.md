# LocalVibeCoding AI

[![Lab CI](https://github.com/farah-ben-harb/localvibecoding/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/farah-ben-harb/localvibecoding/actions/workflows/ci.yml)
[Published release v1.0.0](https://github.com/farah-ben-harb/localvibecoding/releases/tag/v1.0.0)

**Run two coding agents on the same local model and see which tasks each one solves.**

Claude Code CLI is the primary agent, with OpenCode as an experimental alternative and Claude Desktop as a companion for text chat. The [Desktop qualification](docs/agents/claude-desktop.md) verified a read-only MCP round trip. Both file-read attempts returned JSON text without executing the tool. The experimental Code profile is inactive.

LocalVibeCoding AI runs OpenCode and Claude Code on your own hardware. Both agents use LiteLLM to reach Qwen3 models served by Ollama. For each task, the agents start in separate workspaces with identical input files and tool permissions. An [independent evaluator](benchmarks/agents/evaluator.py) checks the files, tool calls, and final answers.

[Quick start](#quick-start) · [Architecture](#architecture) · [Benchmark results](#benchmark-results) · [Documentation](#documentation)

## ESIGELEC deployment

**Candidate v1.1.0-rc.1 · Review pending.** The seven integration PRs are merged. See the [preparation report](docs/esigelec-final-report.md), [candidate notes](docs/release-notes-v1.1.0-rc.1.md) and [changelog](CHANGELOG.md).

The [deployment dossier](docs/esigelec-readiness.md) brings together the
[Ubuntu installation guide](docs/ubuntu-deployment.md), [architecture and ports](docs/esigelec-architecture.md),
[student and administrator guide](docs/esigelec-usage.md), [acceptance tests](docs/esigelec-acceptance.md)
and [30-student campaign](docs/esigelec-load.md).

Claude Code CLI passed the Ubuntu CPU exercise with Qwen3 1.7B. OpenCode
returned HTTP 200 twice and failed both content checks in the final run.
The [full report](docs/portal-e2e-ubuntu.md) preserves these results.
Campus OIDC, the target GPU configuration and the student capacity
require on-site approval and testing.

## What the benchmarks reveal

With Qwen3 1.7B, both agents wrote a correct Python function on all three attempts. When asked to read a file and predict the function’s output, Claude Code passed **3 out of 3** attempts and OpenCode passed **0 out of 3**. Across all eight tasks, the agents finished just one success apart.

The [task breakdown](docs/phase6-validation.md) shows where each agent succeeded. You can also inspect the [48 individual attempts](benchmarks/agents/results/campaign/results.csv) and [reproduce the comparison](benchmarks/agents/README.md).

## Quick start

Follow the [installation guide](docs/installation-guide.md) to set up PowerShell 7.4+, Python 3.12.10, uv, Git Bash, Node.js, Ollama, and PostgreSQL. Make sure Ollama has both `qwen3:1.7b` and `qwen3:4b` available. The startup scripts check for at least 3 GiB of free RAM.

From the repository root in PowerShell, start the core services and check their health. These commands do not load a model.

```powershell
.\scripts\Start-Stack.ps1 -Light
.\scripts\Test-Stack.ps1
```

With both agent clients installed, run a streaming inference check. Each agent then calls the `get_project_summary` tool and returns the revision of an approved document. The test checks the returned revision against the expected value.

```powershell
.\scripts\Test-Stack.ps1 -Inference -Agents
.\scripts\Stop-Stack.ps1
```

For the full stack, omit `-Light` to start Prometheus, Grafana, and the metrics exporter. The [user guide](docs/user-guide.md) covers GitHub reads, quota tests, and individual agent sessions.

## Architecture

The Windows laboratory below uses Ollama. The proposed Ubuntu deployment uses two HTTPS names on port 443, private services and a locally selected vLLM model. [See the institutional architecture](docs/esigelec-architecture.md).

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

- **Inference.** The default OpenCode profile uses Qwen3 1.7B. Claude Code uses Qwen3 4B. The benchmark and the agent checks use 1.7B for both clients.
- **Access control.** Each agent has a virtual key with model restrictions and request and token quotas. PostgreSQL stores usage records. Windows DPAPI protects local secrets.
- **Tools.** The Model Context Protocol (MCP) server exposes seven read-only tools. Two read approved project documents. Five retrieve repository, issue, and pull request metadata from GitHub.
- **Monitoring.** Prometheus collects service and resource metrics. Grafana displays three dashboards. Six alert rules track service health and resource pressure.

Services listen on `127.0.0.1`. Inference stays local. Optional GitHub reads require an internet connection. See the [architecture and ports](docs/architecture.md) and [security policy](security/SECURITY.md).

## Benchmark results

| Experiment | Observed result |
| --- | --- |
| [Model generation](benchmarks/models/results/benchmark_report.md) | Median output speed was **15.75 tokens/s** for Qwen3 1.7B and **5.44 tokens/s** for Qwen3 4B across 12 runs per model. |
| [Agent tasks](docs/phase6-validation.md) | OpenCode passed **13 of 24** attempts and Claude Code passed **14 of 24**. Each agent ran eight tasks three times. |
| [Concurrent requests](docs/phase9-validation.md) | All 15 requests passed after warm-up. Total throughput rose from **10.68 tokens/s** with one user to **11.75 tokens/s** with two. Each of the two users averaged **5.87 tokens/s**. |

**What changes with a second user?** Total throughput increased by about 10%, while throughput per user fell by 45%. Median time to the first visible response fragment rose from 0.17 to 3.28 seconds. The load test repeated one prompt and included queueing and request overhead. The model benchmark measured generation inside Ollama.

[Agent comparison](benchmarks/agents/results/campaign/comparison.png) · [Load chart](benchmarks/load/results/comparison.png) · [Raw load data (CSV)](benchmarks/load/results/results.csv) · [Load data (JSON)](benchmarks/load/results/results.json)

### Test environment and limits

The [validated setup](docs/final-validation.md) ran on Windows 11 with an Intel Core i7-1165G7, 24 GiB of RAM, and an NVIDIA MX350 with 2 GiB of VRAM. Three attempts per task give a limited picture of agent performance. The four-user test was suspended before it began because less than 4 GiB of RAM was available. The [Ubuntu GPU deployment and 30-user load test](docs/gpu-deployment-guide.md) are planned.

The [machine 5 agent protocol](docs/machine5-agent-benchmark.md) defines a future comparison of larger models with vLLM. The [Linux runner](benchmarks/agents/README.md#linux--préparation-hors-ligne) prepares the trial plan offline and supports configurable local ports. GPU qualification is pending.

## Self-Service AI Portal

The [local demo](docs/portal-guide.md) provides student and administrator dashboards, a model catalog, virtual key management and an agent setup wizard. It runs with SQLite and a simulated LiteLLM client. The catalog reads historical benchmark results. See the [architecture decision](docs/adr/0009-self-service-portal.md), [validation report](docs/portal-validation.md) and [approval-dependent acceptance protocol](docs/portal-acceptance.md).

The [LiteLLM client](docs/portal-litellm-client.md) passed [offline validation](docs/portal-integration-validation.md) and [isolated administrative acceptance](docs/portal-admin-recipe-report.md) without inference. The [Ubuntu quota qualification](docs/portal-quota-ci.md) identified a rate-counter reset after a proxy restart. The [Redis qualification](docs/portal-redis-validation.md) verified shared limits across two workers, key rotation, a Redis crash and worker restarts.

The [Windows preflight](docs/portal-e2e-validation.md) documented the local resource limits. The [Ubuntu CPU acceptance report](docs/portal-e2e-ubuntu.md) records the real Qwen3 1.7B sessions with Claude Code and OpenCode, the shared key, the quota tests and the remaining response-format observations.

The [HTTPS profile](docs/portal-https.md) defines separate portal and agent origins, private administration and a sandboxed Ubuntu acceptance workflow.

The [OIDC profile](docs/portal-oidc.md) uses Authorization Code with PKCE and local role assignments. The test issuer runs in memory. Institutional SSO requires separate configuration and acceptance.

The [ESIGELEC deployment dossier](docs/esigelec-readiness.md) includes the on-site checklist and 30-student campaign.

[Continuous qualification](docs/portal-devsecops.md) covers HTTPS, quotas and recovery on Ubuntu.

The [Ubuntu deployment guide](docs/ubuntu-deployment.md) covers offline installation, systemd and recovery on synthetic data.

The [observability guide](docs/portal-observability.md) covers the Grafana dashboard, private collectors and Prometheus alerts.

## Tests and verification

Run the unit tests from the project root after preparing the locked Python environment.

```powershell
uv pip check --python .venv312\Scripts\python.exe
.venv312\Scripts\python.exe -m unittest discover -s tests
```

[GitHub Actions](.github/workflows/ci.yml) runs the full suite on Windows and the portable subset on Ubuntu using fixtures and mocks. It also checks PowerShell scripts, Prometheus rules, configuration files, Python code, dependencies, and secrets. The [local acceptance report](docs/final-validation.md) covers live services, agent calls, key revocation, and recovery after restart.
