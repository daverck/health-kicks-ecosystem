"""Verify the 28-feature IMU golden-vector contract fixture stays synced across repos."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "contracts" / "imu_features_golden_vectors.json"
MIRRORS = [
    ROOT / "health-kicks" / "tests" / "fixtures" / "imu_features_golden_vectors.json",
    ROOT
    / "health-kicks-esp32-s3"
    / "test"
    / "test_imu_feature_parity"
    / "imu_features_golden_vectors.json",
]


def main() -> int:
    if not CANONICAL.exists():
        print(f"ERROR: Canonical golden-vector contract missing: {CANONICAL}", file=sys.stderr)
        return 1

    canonical_data = json.loads(CANONICAL.read_text(encoding="utf-8"))
    errors: list[str] = []

    for mirror in MIRRORS:
        if not mirror.exists():
            errors.append(f"Missing mirror fixture: {mirror.relative_to(ROOT)}")
            continue
        mirror_data = json.loads(mirror.read_text(encoding="utf-8"))
        if mirror_data != canonical_data:
            errors.append(
                f"Drift detected between {CANONICAL.relative_to(ROOT)} and {mirror.relative_to(ROOT)}"
            )

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        f"OK: IMU feature golden vectors synced across contracts/ and {len(MIRRORS)} submodules "
        f"({len(canonical_data['feature_names'])} features, {len(canonical_data['cases'])} cases)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
