import plistlib
import subprocess

from ...models.metrics import Metric as M
from .base import Provider


class NativeProvider(Provider):
    name = "macOS"
    metrics = frozenset({M.BATTERY_TEMP, M.BATTERY_POWER, M.BATTERY_HEALTH, M.PRESSURE})

    def collect(self, requested):
        out = {}
        if requested & {M.BATTERY_TEMP, M.BATTERY_POWER, M.BATTERY_HEALTH}:
            raw = subprocess.check_output(
                ["/usr/sbin/ioreg", "-a", "-r", "-c", "AppleSmartBattery"], timeout=3
            )
            entries = plistlib.loads(raw)
            if entries:
                b = entries[0]
                temp = b.get("Temperature")
                if isinstance(temp, (int, float)) and 0 < temp < 10000:
                    out[M.BATTERY_TEMP] = temp / 100
                amps, volts = b.get("InstantAmperage"), b.get("Voltage")
                if isinstance(amps, int) and isinstance(volts, int):
                    if amps >= 2**63:
                        amps -= 2**64
                    if -30000 < amps < 30000 and 0 < volts < 30000:
                        out[M.BATTERY_POWER] = amps * volts / 1e6
                current = b.get("AppleRawMaxCapacity", b.get("NominalChargeCapacity"))
                design = b.get("DesignCapacity")
                if (
                    isinstance(current, (int, float))
                    and isinstance(design, (int, float))
                    and design > 0
                    and current > 0
                ):
                    out[M.BATTERY_HEALTH] = current / design * 100
        if M.PRESSURE in requested:
            result = (
                subprocess.check_output(
                    ["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                    timeout=2,
                )
                .decode()
                .strip()
            )
            out[M.PRESSURE] = {"1": "Normal", "2": "Warning", "4": "Critical"}.get(
                result
            )
        return {m: v for m, v in out.items() if m in requested}
