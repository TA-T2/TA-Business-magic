"""Mount the configured data volume before a user service starts."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        return 2
    target = Path(sys.argv[1])
    uuid = sys.argv[2]
    if target.is_dir():
        return 0
    device = f"/dev/disk/by-uuid/{uuid}"
    result = subprocess.run(["udisksctl", "mount", "-b", device], capture_output=True, text=True)
    if result.returncode and not target.is_dir():
        print(result.stderr.strip(), file=sys.stderr)
        return result.returncode
    for _ in range(20):
        if target.is_dir():
            return 0
        time.sleep(0.5)
    print(f"data directory did not appear after mounting {device}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
