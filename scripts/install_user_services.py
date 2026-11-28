"""Install and enable the project's systemd user services.

The generated units use the current repository path and Python interpreter,
so the checked-in templates remain portable across machines.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils.settings import settings


UNIT_DIR = Path.home() / ".config" / "systemd" / "user"


def mount_preflight() -> str | None:
    result = subprocess.run(
        ["findmnt", "-no", "UUID", "--target", str(settings.data_dir)],
        capture_output=True, text=True,
    )
    uuid = result.stdout.strip()
    if not uuid:
        return None
    return f'ExecStartPre={sys.executable} {ROOT / "scripts" / "ensure_data_mount.py"} "{settings.data_dir}" {uuid}'


def service(name: str, command: str, *, restart: bool = True, nice: bool = False) -> str:
    lines = [
        "[Unit]",
        f"Description=TA Options Platform - {name}",
        "After=network-online.target",
        "Wants=network-online.target",
        "",
        "[Service]",
        "Type=simple",
        f"WorkingDirectory={ROOT}",
    ]
    preflight = mount_preflight()
    if preflight:
        lines.append(preflight)
    lines.extend([f"ExecStart={sys.executable} {ROOT / 'main.py'} {command}", "Environment=PYTHONUNBUFFERED=1"])
    if restart:
        lines.extend(["Restart=always", "RestartSec=10"])
    if nice:
        lines.extend(["Nice=10", "IOSchedulingClass=best-effort", "IOSchedulingPriority=6"])
    lines.extend(["", "[Install]", "WantedBy=default.target", ""])
    return "\n".join(lines)


def oneshot(name: str, command: str, nice: bool = True) -> str:
    lines = [
        "[Unit]",
        f"Description=TA Options Platform - {name}",
        "After=network-online.target",
        "Wants=network-online.target",
        "",
        "[Service]",
        "Type=oneshot",
        f"WorkingDirectory={ROOT}",
    ]
    preflight = mount_preflight()
    if preflight:
        lines.append(preflight)
    lines.extend([f"ExecStart={sys.executable} {ROOT / 'main.py'} {command}", "Environment=PYTHONUNBUFFERED=1"])
    if nice:
        lines.extend(["Nice=10", "IOSchedulingClass=best-effort", "IOSchedulingPriority=6"])
    lines.append("")
    return "\n".join(lines)


def timer(description: str, boot: str, interval: str) -> str:
    return "\n".join(
        [
            "[Unit]",
            f"Description={description}",
            "",
            "[Timer]",
            f"OnBootSec={boot}",
            f"OnUnitInactiveSec={interval}",
            "Persistent=true",
            "RandomizedDelaySec=30",
            "",
            "[Install]",
            "WantedBy=timers.target",
            "",
        ]
    )


def main() -> None:
    UNIT_DIR.mkdir(parents=True, exist_ok=True)
    units = {
        "ta-api.service": service("API", "serve --host 0.0.0.0 --port 8002"),
        "ta-live.service": service("live MarketWatch refresh", "live-update --interval-seconds 120"),
        "ta-backfill.service": oneshot("historical crawl and clean", "sync-full --concurrency 12 --rate-limit 2"),
        "ta-backfill.timer": timer("Run TA historical backfill", "3min", "6h"),
        "ta-underlyings.service": oneshot("underlying price sync", "sync-underlyings --concurrency 5 --rate-limit 5 --force"),
        "ta-underlyings.timer": timer("Refresh TA underlying histories", "2min", "12h"),
        "ta-discovery.service": oneshot("active option discovery", "discover --concurrency 5 --rate-limit 5"),
        "ta-discovery.timer": timer("Refresh TA option registry", "5min", "12h"),
        "ta-metadata.service": oneshot("static metadata backfill", "backfill-metadata --concurrency 5 --rate-limit 5"),
        "ta-metadata.timer": timer("Complete TA option metadata", "4min", "12h"),
        "ta-daily.service": oneshot("active option daily baseline", "sync-daily --active-only --force --concurrency 20 --rate-limit 20"),
        "ta-daily.timer": timer("Refresh active TA option daily candles", "90sec", "10min"),
        "ta-clean.service": oneshot("incremental tick cleaning", "clean-all --concurrency 12"),
        "ta-clean.timer": timer("Clean newly downloaded TA ticks", "2min", "15min"),
    }
    for name, content in units.items():
        (UNIT_DIR / name).write_text(content, encoding="utf-8")

    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(
        [
            "systemctl",
            "--user",
            "enable",
            "--now",
            "ta-api.service",
            "ta-live.service",
            "ta-backfill.timer",
            "ta-underlyings.timer",
            "ta-discovery.timer",
            "ta-metadata.timer",
            "ta-daily.timer",
            "ta-clean.timer",
        ],
        check=True,
    )
    # Start long jobs now instead of waiting for the first timer tick.
    subprocess.run(
        ["systemctl", "--user", "start", "--no-block", "ta-backfill.service"],
        check=False,
    )
    subprocess.run(
        ["systemctl", "--user", "start", "--no-block", "ta-underlyings.service"],
        check=False,
    )
    subprocess.run(
        ["systemctl", "--user", "start", "--no-block", "ta-metadata.service"],
        check=False,
    )
    subprocess.run(
        ["systemctl", "--user", "start", "--no-block", "ta-discovery.service"],
        check=False,
    )
    subprocess.run(
        ["systemctl", "--user", "start", "--no-block", "ta-clean.service"],
        check=False,
    )
    print(f"Installed {len(units)} units in {UNIT_DIR}")


if __name__ == "__main__":
    main()
