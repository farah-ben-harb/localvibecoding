"""Per-GPU snapshots and stop conditions for a single reserved Linux campaign."""
import math
import statistics
import subprocess

import psutil

RAM_MIN_MIB = 4096
MIB = 1024 ** 2


def number(value):
    if value.strip() in {"N/A", "[N/A]", "[Not Supported]"}:
        return None
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError("Mesure GPU invalide")
    return result


def gpu_snapshot(indices):
    fields = "index,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw"
    response = subprocess.run(
        ["nvidia-smi", "--id=" + ",".join(map(str, indices)), "--query-gpu=" + fields,
         "--format=csv,noheader,nounits"],
        capture_output=True, text=True, timeout=4, check=True,
    )
    devices = {}
    for line in response.stdout.splitlines():
        index, total, used, utilization, temperature, power = line.split(",")
        device = int(index)
        if device in devices:
            raise ValueError("GPU dupliqué")
        devices[device] = dict(total=number(total), used=number(used), utilization=number(utilization),
                               temperature=number(temperature), power=number(power))
        if not devices[device]["total"] or devices[device]["used"] is None:
            raise ValueError("VRAM indisponible")
    if set(devices) != set(indices):
        raise ValueError("Inventaire GPU différent de la réservation")
    return devices


def engine_snapshot(api):
    response = api.get("/metrics", timeout=3)
    if response.status_code != 200:
        raise RuntimeError("Métriques vLLM indisponibles")
    values = {}
    for line in response.text.splitlines():
        name = line.partition(" ")[0].partition("{")[0]
        if name in {"vllm:kv_cache_usage_perc", "vllm:num_requests_waiting", "vllm:num_preemptions_total"}:
            values.setdefault(name, []).append(number(line.rsplit(" ", 1)[-1]))
    return dict(kv=max(values.get("vllm:kv_cache_usage_perc", []), default=None),
                waiting=sum(values["vllm:num_requests_waiting"]) if "vllm:num_requests_waiting" in values else None,
                preemptions=sum(values["vllm:num_preemptions_total"]) if "vllm:num_preemptions_total" in values else None)


class Monitor:
    def __init__(self, indices, engine, vram_limit):
        self.indices = indices
        self.engine = engine
        self.vram_limit = vram_limit
        self.samples = []
        self.high_kv = 0

    def sample(self):
        ram = psutil.virtual_memory()
        free = ram.available // MIB
        if free < RAM_MIN_MIB:
            if self.samples:
                self.samples[-1]["free"] = min(free, self.samples[-1]["free"])
                self.samples[-1]["ram"] = max((ram.total - ram.available) // MIB, self.samples[-1]["ram"])
            return "RAM"
        cards = gpu_snapshot(self.indices)
        state = engine_snapshot(self.engine)
        self.samples.append(dict(free=free, ram=(ram.total - ram.available) // MIB,
                                 cpu=psutil.cpu_percent(), cards=cards, **state))
        if any(card["used"] > self.vram_limit * card["total"] for card in cards.values()):
            return "VRAM"
        self.high_kv = self.high_kv + 1 if (state["kv"] or 0) > 0.90 else 0
        if self.high_kv >= 3:
            return "KV"
        baseline = self.samples[0]["preemptions"]
        if baseline is not None and state["preemptions"] is not None and state["preemptions"] - baseline >= 2:
            return "préemptions"
        return None

    def report(self):
        def peak(values):
            return max((value for value in values if value is not None), default=None)

        cards = {}
        for index in self.indices:
            devices = [row["cards"][index] for row in self.samples]
            cards[str(index)] = {"total": devices[0]["total"], **{
                field: peak(card[field] for card in devices)
                for field in ("used", "utilization", "temperature", "power")
            }}
        cpu = [row["cpu"] for row in self.samples]
        preemptions = [row["preemptions"] for row in self.samples]
        return dict(samples=len(self.samples), free_min=min(row["free"] for row in self.samples),
                    ram_peak=peak(row["ram"] for row in self.samples),
                    cpu_mean=round(statistics.mean(cpu), 1), cpu_peak=max(cpu), gpu=cards,
                    vram_peak=peak(card["used"] for card in cards.values()),
                    kv_peak=peak(row["kv"] for row in self.samples),
                    queue_peak=peak(row["waiting"] for row in self.samples),
                    preemptions=preemptions[-1] - preemptions[0] if None not in preemptions else None)
