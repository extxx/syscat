from typing import Literal

from pydantic import BaseModel, Field

from .metrics import Metric


class OverlayConfig(BaseModel):
    enabled: bool = True
    glass: bool = True
    layout: Literal["vertical", "horizontal"] = "vertical"
    position: Literal[
        "top_left", "top_right", "bottom_left", "bottom_right", "custom"
    ] = "top_right"
    custom_xy: tuple[int, int] = (0, 0)
    screen: str = ""
    scale: float = Field(default=1.0, ge=0.7, le=2.0)
    metrics: list[Metric] = Field(
        default_factory=lambda: [
            Metric.CPU,
            Metric.GPU,
            Metric.RAM,
            Metric.CPU_TEMP,
            Metric.DOWNLOAD,
            Metric.UPLOAD,
        ]
    )


class AppConfig(BaseModel):
    overlay: OverlayConfig = Field(default_factory=OverlayConfig)
    theme: Literal["system", "light", "dark"] = "system"
    ram_display: Literal["capacity", "percentage"] = "capacity"
    interval: float = Field(default=1.0, ge=0.5, le=10)
    launch_at_login: bool = False
    recording_metrics: list[Metric] = Field(
        default_factory=lambda: [
            m
            for m in Metric
            if m not in {Metric.FPS, Metric.PROCESSES, Metric.PROCESS_GPU}
        ]
    )
