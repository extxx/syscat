
<p align="center">
  <img src="src/assets/github_logo.png" width="140" alt="SysCat Logo">
</p>

<h1 align="center">SysCat</h1>

<p align="center">
  Modern, open-source system monitoring for macOS.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-macOS-333333?logo=apple&logoColor=white" alt="macOS">
  <img src="https://img.shields.io/badge/Architecture-Apple%20Silicon-333333" alt="Apple Silicon">
  <img src="https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Release-v1.0.0-blue" alt="Version">
  <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="MIT License">
</p>

<p align="center">
  <a href="https://github.com/extxx/syscat/releases/latest"><strong>Download SysCat</strong></a>
  ·
  <a href="#features">Features</a>
  ·
  <a href="#installation">Installation</a>
</p>


<p align="center">
  <img src="src/assets/showcase/dashboard.png" width="95%" alt="SysCat Performance Dashboard">
</p>

<p align="center">
  <img src="src/assets/showcase/overlay_vertical.png" width="47%" alt="Vertical Overlay">
  <img src="src/assets/showcase/overlay_horizontal.png" width="47%" alt="Horizontal Overlay">
</p>

<p align="center">
  <sub>Real-time performance dashboard and customizable vertical and horizontal Liquid Glass overlays.</sub>
</p>

---

## Overview

**SysCat** is an open-source system performance monitor
designed for macOS, with a focus on simplicity, native
desktop integration, and efficient resource monitoring.

From a customizable Liquid Glass desktop overlay to a
dedicated performance dashboard, SysCat provides insight
into your system without unnecessarily getting in your way.

SysCat is built around an on-demand monitoring architecture,
collecting metrics only when they are required by an active
interface or recording session.

## Features

### Desktop overlay

- Native Liquid Glass effects on supported macOS versions.
- Always-on-top, click-through overlay.
- Customizable metrics and metric ordering.
- Horizontal and vertical layouts.
- Adjustable scale and positioning.
- Free Drag Mode for custom placement.
- Multi-display selection.
- Real-Time FPS Monitoring.

### Performance dashboard

- Responsive metric cards and real-time graphs.
- Up to one hour of in-memory metric history.
- System, light, and dark appearance modes.
- Dedicated hardware monitoring pages.
- Adaptive network speed units.
- Configurable RAM usage display.
- Read-only process monitoring.

### Performance recording

- Record selected system metrics into persistent sessions.
- Export recorded statistics as CSV or JSON.
- Local SQLite storage.
- Configurable recording metrics.
- Local data management.

### macOS integration

- Dedicated menu bar controls.
- Background operation without a permanent Dock icon.
- Launch at login support for packaged application builds.
- Persistent application preferences.

## Supported metrics

| Category      | Metrics                                                                      |
|---------------|------------------------------------------------------------------------------|
| CPU           | Utilization, per-core utilization, temperature, frequency, power consumption |
| GPU           | Utilization, temperature, frequency, power consumption                       |
| Memory        | RAM usage, swap usage, memory pressure                                       |
| Network       | Upload and download throughput                                               |
| Storage       | Disk capacity, read and write throughput                                     |
| Battery       | Charge, health, temperature, wattage                                         |
| Neural Engine | Power consumption                                                            |
| Processes     | CPU, memory and GPU usage                                                    |
| System        | FPS, Uptime                                                                  |

Metric availability depends on the hardware, operating
system version, and available monitoring providers.

## Compatibility

SysCat currently targets Apple Silicon Macs.

| Platform              | Status                  |
|-----------------------|-------------------------|
| macOS — Apple Silicon | Supported               |
| macOS — Intel         | Planned                 |
| Windows               | Not currently supported |
| Linux                 | Not currently supported |

SysCat is initially developed and tested on Apple M1 hardware.
Compatibility with additional Apple Silicon generations
will be expanded through further testing.

Liquid Glass effects require a compatible version of macOS.
Alternative window rendering is available when glass effects
are unavailable.


## Installation

### Download SysCat

SysCat is available as a standalone macOS application.
No Python installation or additional dependencies are required.

1. Navigate to the [GitHub Releases](https://github.com/extxx/syscat/releases/latest) page.
2. Download the latest macOS Apple Silicon release.
3. Open the downloaded archive or disk image.
4. Move `SysCat.app` into your Applications folder.
5. Launch SysCat from Finder or Launchpad.

Once launched, SysCat can be accessed through its menu bar icon.

### macOS security notice

SysCat is distributed without Apple notarization.

If macOS prevents the application from opening:

1. Attempt to launch SysCat.
2. Open **System Settings → Privacy & Security**.
3. Scroll down to the Security section.
4. Click **Open Anyway** next to the SysCat warning.
5. Confirm that you want to open the application.

Only download SysCat from the official GitHub repository.

### Running from source

If you prefer to run SysCat directly from its source code,
follow the instructions below.

#### Requirements

- An Apple Silicon Mac
- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
- Git

#### Setup

Clone the repository:

```bash
git clone https://github.com/fwextx/syscat.git
cd syscat
```

Install the locked project dependencies:

```bash
uv sync --locked
```

Launch SysCat:

```bash
uv run syscat
```

SysCat will run in the background and can be accessed
through its macOS menu bar icon.

### Updating

For packaged installations, download the latest release
and replace the existing `SysCat.app` in your Applications
folder.

For source installations:

```bash
git pull
uv sync --locked
```

Application preferences and recorded statistics are stored
separately from the application and are normally preserved
when updating.


## Architecture

SysCat uses a modular, provider-based monitoring architecture.

Hardware monitoring, application services, data persistence,
and user interfaces are separated into independent components.

```mermaid
flowchart TD
    A[Hardware Monitoring Providers] --> B[Provider Registry]
    B --> C[Monitoring Service]
    C --> D[Desktop Overlay]
    C --> E[Dashboard]
    C --> F[Recording Service]
    C --> G[Metric History]
    G --> E
    F --> H[(SQLite Database)]
    H --> I[CSV / JSON Export]
    J[Configuration Service] --> D
    J --> E
    J --> F
```

The monitoring service shares collected readings across
active consumers, avoiding unnecessary duplicate sampling.

Hardware collection runs independently of the user
interface, while recording operations are handled through
a dedicated background executor.

### Project structure

```text
src/syscat/
├── assets/          Application resources
├── database/        Database models and repositories
├── models/          Configuration and metric models
├── monitoring/      Hardware providers and metric history
├── native/          Native operating system integration
├── services/        Application services
├── ui/              Dashboard, overlay and settings
└── application.py   Application lifecycle
```

## Technology

SysCat is built using:

- **Python** — Core application logic.
- **PySide6** — Desktop user interface.
- **PyQtGraph** — Real-time performance visualization.
- **PyObjC** — Native macOS integration.
- **pyqt-liquidglass** — Liquid Glass window effects.
- **psutil** — System resource monitoring.
- **actop** — Apple Silicon hardware monitoring.
- **darwin-perf** — Additional hardware performance metrics.
- **Pydantic** — Configuration and data validation.
- **SQLAlchemy** — Database persistence.
- **SQLite** — Local recording storage.

## Development

Install the development dependencies:

```bash
uv sync --dev
```

### Linting

```bash
uv run ruff check .
```

### Formatting

```bash
uv run ruff format .
```

### Static type checking

```bash
uv run pyright
```

### Testing

```bash
uv run pytest
```

Before submitting changes, ensure that all linting,
formatting, type checking, and automated tests pass.

## Privacy

SysCat is designed to operate locally.

Application preferences, performance history, and recorded
statistics are managed on your device. SysCat does not
require an account or a remote monitoring service.

On macOS, persistent application data is stored under:

```text
~/Library/Application Support/syscat/
```

Application data and saved recordings can be managed
through the Settings interface.

## Known limitations

- Some hardware metrics may be unavailable depending
  on the device and operating system version.
- Hardware monitoring relies in part on undocumented
  macOS interfaces that may change between OS releases.
- Currently, only Apple Silicon is supported. 

## Contributing

Contributions, bug reports, and suggestions are welcome.

When reporting an issue, please include:

- SysCat version
- macOS version
- Mac model and processor
- Steps to reproduce the issue
- Relevant application logs, if available

Please avoid including sensitive personal information
in submitted logs.

## Acknowledgements

SysCat is made possible by the open-source libraries
and contributors behind its technology stack.

## License

SysCat is licensed under the [MIT License](LICENSE).

Third-party dependencies are subject to their respective licenses.

---

<p align="center">
  <strong>SysCat</strong><br>
  System monitoring, without the clutter.
</p>
