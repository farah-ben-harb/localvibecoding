"""Static validation on the checked-out files. No services, secrets or network required."""
import configparser
import json
import subprocess
from pathlib import Path

import yaml


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = value
    return result


class Loader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        return unique(self.construct_pairs(node, deep=deep))


def parse_yaml(source):
    loader = Loader(source)
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


def check(condition, name):
    if not condition:
        raise ValueError(name)


def main():
    files = subprocess.check_output(["git", "ls-files", "-z"]).decode("utf-8").split("\0")
    configs = {}
    for name in files:
        path = Path(name)
        if path.suffix not in (".yaml", ".yml", ".json"):
            continue
        source = path.read_text(encoding="utf-8")
        try:
            configs[name] = (json.loads(source, object_pairs_hook=unique) if path.suffix == ".json"
                             else parse_yaml(source))
        except (ValueError, yaml.YAMLError):
            raise SystemExit("Invalid configuration: " + name) from None

    gateway = configs["config/litellm.yaml"]
    models = {m["model_name"]: m["litellm_params"] for m in gateway["model_list"]}
    check(set(models) == {"local-qwen-1.7b", "local-qwen-4b"}, "Models")
    for alias, params in models.items():
        check(params["api_base"] == "http://127.0.0.1:11434" and
              params["model"] == "ollama_chat/" + alias.removeprefix("local-").replace("qwen-", "qwen3:"),
              "Local backend")
    settings = gateway["litellm_settings"]
    check(settings["telemetry"] is False and settings["turn_off_message_logging"] is True and
          settings["require_auth_for_metrics_endpoint"] is True, "Gateway privacy")
    check(gateway["general_settings"]["master_key"] == "os.environ/LITELLM_MASTER_KEY", "Key source")
    check(all(group["include_labels"] == ["requested_model"] for group in settings["prometheus_metrics_config"]),
          "Metric labels")
    check(configs["config/agents/opencode.json"]["providers"]["lab"]["settings"]["baseURL"]
          == "http://127.0.0.1:4000/v1", "OpenCode")
    prometheus = configs["monitoring/prometheus/prometheus.yml"]
    targets = {target for job in prometheus["scrape_configs"] for group in job["static_configs"]
               for target in group["targets"]}
    check(targets == {"127.0.0.1:9108", "127.0.0.1:9090"} and "remote_write" not in prometheus, "Scraping")
    grafana = configparser.ConfigParser(interpolation=None)
    grafana.read("monitoring/grafana/grafana.ini", encoding="utf-8")
    check(grafana["server"]["http_addr"] == "127.0.0.1" and not grafana.getboolean("auth.anonymous", "enabled"),
          "Grafana")
    panels = [c for path, c in configs.items() if path.startswith("monitoring/grafana/dashboards/")]
    check({d["uid"] for d in panels} == {"lab-infra", "lab-gateway", "lab-mcp"}, "Dashboards")
    print(len(configs), "JSON/YAML files checked")


if __name__ == "__main__":
    main()
