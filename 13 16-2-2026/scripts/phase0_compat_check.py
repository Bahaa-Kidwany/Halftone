from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def _run(cmd: list[str]) -> int:
    proc = subprocess.run(cmd, cwd=str(ROOT))
    return int(proc.returncode)


def main() -> int:
    print("Phase 0 compatibility check")
    print("1) Running golden baseline comparison")
    rc = _run([sys.executable, "scripts/golden_compare.py"])
    if rc != 0:
        print("FAIL: golden_compare.py reported a mismatch.")
        return rc

    print("2) Running focused unit tests for config/pipeline")
    rc = _run([sys.executable, "-m", "pytest", "tests/test_units.py", "-q"])
    if rc != 0:
        print("FAIL: unit tests did not pass.")
        return rc

    print("PASS: Phase 0 compatibility checks succeeded.")
    return 0


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    raise SystemExit(main())
