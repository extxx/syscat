from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Metric(StrEnum):
    CPU = "CPU utilization"
    CORES = "Per-core CPU utilization"
    CPU_TEMP = "CPU temperature"
    CPU_FREQ = "CPU frequency (E/P clusters)"
    CPU_POWER = "CPU power"
    GPU = "GPU utilization"
    GPU_TEMP = "GPU temperature"
    GPU_FREQ = "GPU frequency"
    GPU_POWER = "GPU power"
    RAM = "RAM usage"
    SWAP = "Swap usage"
    PRESSURE = "Memory pressure"
    DOWNLOAD = "Download"
    UPLOAD = "Upload"
    READ = "Disk read"
    WRITE = "Disk write"
    DISK = "Disk capacity"
    BATTERY = "Battery percentage"
    BATTERY_TEMP = "Battery temperature"
    BATTERY_POWER = "Battery wattage (signed)"
    BATTERY_HEALTH = "Battery health"
    ANE = "Neural Engine power"
    UPTIME = "System uptime"
    PROCESSES = "Processes"
    PROCESS_GPU = "Per-process GPU usage"
    FPS = "FPS (experimental)"


class ProcessInfo(BaseModel):
    model_config = ConfigDict(frozen=True)
    pid: int
    name: str = ""
    cpu: float | None = None
    memory_mb: float | None = None
    gpu: float | None = None


class Reading(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    metric: Metric
    timestamp: float
    value: float | str | tuple[float, ...] | tuple[ProcessInfo, ...] | None = None
    provider: str = ""


PAGES = {
    "Overview": [
        Metric.CPU,
        Metric.GPU,
        Metric.RAM,
        Metric.CPU_TEMP,
        Metric.BATTERY,
        Metric.DOWNLOAD,
        Metric.UPLOAD,
    ],
    "CPU": [
        Metric.CPU,
        Metric.CORES,
        Metric.CPU_FREQ,
        Metric.CPU_TEMP,
        Metric.CPU_POWER,
    ],
    "GPU": [Metric.GPU, Metric.GPU_TEMP, Metric.GPU_FREQ, Metric.GPU_POWER, Metric.FPS],
    "Memory": [Metric.RAM, Metric.SWAP, Metric.PRESSURE],
    "Neural Engine": [Metric.ANE],
    "Network": [Metric.DOWNLOAD, Metric.UPLOAD],
    "Storage": [Metric.DISK, Metric.READ, Metric.WRITE],
    "Battery": [
        Metric.BATTERY,
        Metric.BATTERY_HEALTH,
        Metric.BATTERY_TEMP,
        Metric.BATTERY_POWER,
    ],
    "Processes": [Metric.PROCESSES, Metric.PROCESS_GPU],
    "System": [Metric.UPTIME],
}
PERCENT = {
    Metric.CPU,
    Metric.CORES,
    Metric.GPU,
    Metric.RAM,
    Metric.SWAP,
    Metric.BATTERY,
    Metric.BATTERY_HEALTH,
    Metric.DISK,
}
UNITS = {
    **dict.fromkeys(PERCENT, "%"),
    **dict.fromkeys([Metric.CPU_TEMP, Metric.GPU_TEMP, Metric.BATTERY_TEMP], "°C"),
    **dict.fromkeys(
        [Metric.CPU_POWER, Metric.GPU_POWER, Metric.BATTERY_POWER, Metric.ANE], "W"
    ),
    **dict.fromkeys(
        [Metric.DOWNLOAD, Metric.UPLOAD, Metric.READ, Metric.WRITE], "MB/s"
    ),
    Metric.CPU_FREQ: "MHz",
    Metric.GPU_FREQ: "MHz",
    Metric.UPTIME: "s",
    Metric.FPS: "fps",
}


NETWORK_METRICS = frozenset(
    {
        Metric.DOWNLOAD,
        Metric.UPLOAD,
    }
)


def display(
    reading: Reading | None,
    *,
    unit: str | None = None,
) -> str:
    if reading is None or reading.value is None:
        return "N/A"
    value = reading.value
    if unit is None:
        unit = UNITS.get(reading.metric, "")
    if isinstance(value, (int, float)):
        if reading.metric == Metric.UPTIME:
            seconds = int(value)
            return f"{seconds // 86400}d {seconds // 3600 % 24}h {seconds // 60 % 60}m"
        if reading.metric in NETWORK_METRICS and unit == "KB/s":
            value *= 1000

        return f"{value:.1f} {unit}".strip()
    if isinstance(value, str):
        return value
    if value and isinstance(value[0], ProcessInfo):
        return f"{len(value)} processes"
    if not value:
        return "—"
    return " / ".join(f"{x:.0f}" for x in value) + f" {unit}"
