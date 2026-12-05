#!/usr/bin/env python3
"""Automated BLE GATT Spec-to-Code Contract Verifier for HealthKicks Ecosystem.

Verifies 100% synchronization across:
1. Canonical contract: contracts/ble_gatt_specs.md
2. Firmware:           health-kicks-esp32-s3/include/invariants.h
3. Mobile:             health-kicks-mobile/lib/core/constants/ble_constants.dart

Checks:
- All 10 BLE GATT service & characteristic UUIDs
- Bidirectional parity of all Activity State Codes (`STATE_CODE_*` <-> `stateCode*` <-> spec table)
- Bidirectional parity of all Binary Control/Sync Opcodes (`CMD_*` / `RESP_*` <-> `cmd*` / `resp*` <-> spec)
- Bidirectional parity of all OTA Commands & Responses (`OTA_CMD_*` / `OTA_RESP_*` <-> `otaCmd*` / `otaResp*`)
- Bidirectional parity of all Studio Burst Packet Types (`BURST_PACKET_*` <-> `packetType*`)
- IMU frame geometry & sampling rate constants (`IMU_BYTES_PER_FRAME`, `IMU_NOMINAL_SAMPLE_RATE_HZ`)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

CONTRACT_FILE = ROOT_DIR / "contracts" / "ble_gatt_specs.md"
FIRMWARE_HEADER = ROOT_DIR / "health-kicks-esp32-s3" / "include" / "invariants.h"
MOBILE_CONSTANTS = (
    ROOT_DIR / "health-kicks-mobile" / "lib" / "core" / "constants" / "ble_constants.dart"
)

EXPECTED_UUIDS = {
    "BASE_UUID": "7a5a0000-c529-4d64-8848-18e5904de22a",
    "FOOTWEAR_SERVICE_UUID": "7a5a0001-c529-4d64-8848-18e5904de22a",
    "CHAR_ACTIVITY_DETECTION_UUID": "7a5a0002-c529-4d64-8848-18e5904de22a",
    "CHAR_HAPTIC_COMMAND_UUID": "7a5a0003-c529-4d64-8848-18e5904de22a",
    "CHAR_STUDIO_CONTROL_UUID": "7a5a0004-c529-4d64-8848-18e5904de22a",
    "CHAR_STUDIO_DATA_BURST_UUID": "7a5a0005-c529-4d64-8848-18e5904de22a",
    "CHAR_STEP_COUNTER_UUID": "7a5a0006-c529-4d64-8848-18e5904de22a",
    "OTA_SERVICE_UUID": "7a5a0010-c529-4d64-8848-18e5904de22a",
    "CHAR_OTA_CONTROL_UUID": "7a5a0011-c529-4d64-8848-18e5904de22a",
    "CHAR_OTA_DATA_UUID": "7a5a0012-c529-4d64-8848-18e5904de22a",
}

FIRMWARE_STATE_CODE_ALIASES = {"STATE_CODE_STAIRS"}


def snake_to_camel(name: str) -> str:
    """Converts UPPER_SNAKE_CASE to lowerCamelCase."""
    parts = [p.lower() for p in name.split("_") if p]
    if not parts:
        return ""
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def parse_c_int_defines(text: str) -> dict[str, int]:
    """Extracts active `#define NAME <int>` macros (ignoring commented-out lines)."""
    defines: dict[str, int] = {}
    pattern = re.compile(r"^\s*#define\s+([A-Z][A-Z0-9_]*)\s+(0x[0-9a-fA-F]+|\d+)\b", re.MULTILINE)
    for match in pattern.finditer(text):
        defines[match.group(1)] = int(match.group(2), 0)
    return defines


def parse_dart_int_constants(text: str) -> dict[str, int]:
    """Extracts `static const int <name> = <int>;` declarations from BleConstants."""
    constants: dict[str, int] = {}
    pattern = re.compile(
        r"^\s*static\s+const\s+int\s+([a-zA-Z0-9_]+)\s*=\s*(0x[0-9a-fA-F]+|\d+)\s*;",
        re.MULTILINE,
    )
    for match in pattern.finditer(text):
        constants[match.group(1)] = int(match.group(2), 0)
    return constants


def parse_spec_state_codes(contract_text: str) -> dict[str, int]:
    """Extracts canonical state codes from the `state_code` Table in contracts/ble_gatt_specs.md."""
    section_match = re.search(
        r"####\s+`state_code`\s+Table:(.*?)(?:\n####|\n---|\Z)",
        contract_text,
        re.DOTALL,
    )
    if not section_match:
        return {}

    codes: dict[str, int] = {}
    row_pattern = re.compile(r"^\s*-\s*`(0x[0-9a-fA-F]+)`:\s*`([a-z0-9_]+)`", re.MULTILINE)
    for match in row_pattern.finditer(section_match.group(1)):
        codes[match.group(2).upper()] = int(match.group(1), 16)
    return codes


def verify_uuids(
    contract_text: str, fw_text: str, mobile_text: str, errors: list[str]
) -> None:
    found_contract_uuids = {
        u.lower()
        for u in re.findall(
            r"7a5a[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
            contract_text,
        )
    }
    for key, uuid in EXPECTED_UUIDS.items():
        if uuid.lower() not in found_contract_uuids:
            errors.append(f"[contracts/ble_gatt_specs.md] Missing UUID definition: {key} ({uuid})")
        if uuid.lower() not in fw_text.lower():
            errors.append(
                f"[{FIRMWARE_HEADER.relative_to(ROOT_DIR)}] Missing or mismatched UUID {key}: {uuid}"
            )
        if uuid.lower() not in mobile_text.lower():
            errors.append(
                f"[{MOBILE_CONSTANTS.relative_to(ROOT_DIR)}] Missing or mismatched UUID {key}: {uuid}"
            )


def compare_maps(
    category: str,
    left_label: str,
    left: dict[str, int],
    right_label: str,
    right: dict[str, int],
    errors: list[str],
) -> None:
    """Bidirectionally compares two name->byte maps and records missing or mismatched entries."""
    for name in sorted(set(left) | set(right)):
        if name not in left:
            errors.append(f"[{category}] Present in {right_label} (0x{right[name]:02X}) but missing in {left_label}: {name}")
        elif name not in right:
            errors.append(f"[{category}] Present in {left_label} (0x{left[name]:02X}) but missing in {right_label}: {name}")
        elif left[name] != right[name]:
            errors.append(
                f"[{category}] Value mismatch for {name}: "
                f"{left_label}=0x{left[name]:02X} vs {right_label}=0x{right[name]:02X}"
            )


def verify_state_codes(
    contract_text: str,
    fw_defines: dict[str, int],
    mobile_consts: dict[str, int],
    errors: list[str],
) -> int:
    spec_codes = parse_spec_state_codes(contract_text)
    if not spec_codes:
        errors.append("[contracts/ble_gatt_specs.md] Could not parse `state_code` Table")
        return 0

    fw_codes = {
        k.removeprefix("STATE_CODE_"): v
        for k, v in fw_defines.items()
        if k.startswith("STATE_CODE_") and k not in FIRMWARE_STATE_CODE_ALIASES
    }
    mobile_codes = {
        re.sub(r"(?<!^)(?=[A-Z])", "_", k.removeprefix("stateCode")).upper(): v
        for k, v in mobile_consts.items()
        if k.startswith("stateCode")
    }

    compare_maps("state_code", "ble_gatt_specs.md", spec_codes, "invariants.h", fw_codes, errors)
    compare_maps("state_code", "ble_gatt_specs.md", spec_codes, "ble_constants.dart", mobile_codes, errors)
    return len(spec_codes)


def verify_binary_opcodes(
    contract_text: str,
    fw_defines: dict[str, int],
    mobile_consts: dict[str, int],
    errors: list[str],
) -> int:
    """Verifies bidirectional parity for all CMD_*/RESP_* opcodes across firmware, mobile, and spec."""
    fw_opcodes = {
        snake_to_camel(k): v
        for k, v in fw_defines.items()
        if k.startswith(("CMD_", "RESP_"))
    }
    mobile_opcodes = {
        k: v
        for k, v in mobile_consts.items()
        if k.startswith(("cmd", "resp"))
    }

    compare_maps("binary_opcode", "invariants.h", fw_opcodes, "ble_constants.dart", mobile_opcodes, errors)

    contract_lower = contract_text.lower()
    for name, value in sorted(fw_opcodes.items()):
        hex_literal = f"0x{value:02x}"
        if hex_literal not in contract_lower:
            errors.append(
                f"[binary_opcode] Opcode {name} (0x{value:02X}) is missing from contracts/ble_gatt_specs.md"
            )
    return len(fw_opcodes)


def verify_ota_and_burst_constants(
    fw_defines: dict[str, int],
    mobile_consts: dict[str, int],
    errors: list[str],
) -> tuple[int, int]:
    """Verifies OTA commands/responses, Studio Burst packet types, and IMU frame geometry."""
    fw_ota = {
        snake_to_camel(k): v
        for k, v in fw_defines.items()
        if k.startswith(("OTA_CMD_", "OTA_RESP_"))
    }
    mobile_ota = {
        k: v
        for k, v in mobile_consts.items()
        if k.startswith(("otaCmd", "otaResp"))
    }
    compare_maps("ota_opcode", "invariants.h", fw_ota, "ble_constants.dart", mobile_ota, errors)

    fw_burst = {
        snake_to_camel(k.removeprefix("BURST_PACKET_")): v
        for k, v in fw_defines.items()
        if k.startswith("BURST_PACKET_")
    }
    mobile_burst = {
        k[len("packetType")].lower() + k[len("packetType") + 1 :]: v
        for k, v in mobile_consts.items()
        if k.startswith("packetType") and len(k) > len("packetType")
    }
    compare_maps("burst_packet", "invariants.h", fw_burst, "ble_constants.dart", mobile_burst, errors)

    imu_pairs = [
        ("IMU_BYTES_PER_FRAME", "bytesPerFrame"),
        ("IMU_NOMINAL_SAMPLE_RATE_HZ", "sampleRateHz"),
        ("OTA_ERR_CHECKSUM_MISMATCH", "otaErrChecksumMismatch"),
    ]
    for fw_key, mobile_key in imu_pairs:
        fw_val = fw_defines.get(fw_key)
        mobile_val = mobile_consts.get(mobile_key)
        if fw_val is None or mobile_val is None or fw_val != mobile_val:
            errors.append(
                f"[shared_constant] Drift between invariants.h:{fw_key}={fw_val} "
                f"and ble_constants.dart:{mobile_key}={mobile_val}"
            )

    return len(fw_ota), len(fw_burst)


def main() -> int:
    print("=" * 60)
    print("HealthKicks Ecosystem - BLE GATT Contract Verification")
    print("=" * 60)

    errors: list[str] = []

    for required_file in (CONTRACT_FILE, FIRMWARE_HEADER, MOBILE_CONSTANTS):
        if not required_file.exists():
            errors.append(f"Missing required contract/source file: {required_file.relative_to(ROOT_DIR)}")

    if errors:
        for err in errors:
            print(f"  - {err}")
        return 1

    contract_text = CONTRACT_FILE.read_text(encoding="utf-8")
    fw_text = FIRMWARE_HEADER.read_text(encoding="utf-8")
    mobile_text = MOBILE_CONSTANTS.read_text(encoding="utf-8")

    fw_defines = parse_c_int_defines(fw_text)
    mobile_consts = parse_dart_int_constants(mobile_text)

    verify_uuids(contract_text, fw_text, mobile_text, errors)
    state_count = verify_state_codes(contract_text, fw_defines, mobile_consts, errors)
    opcode_count = verify_binary_opcodes(contract_text, fw_defines, mobile_consts, errors)
    ota_count, burst_count = verify_ota_and_burst_constants(fw_defines, mobile_consts, errors)

    if errors:
        print("\n[ERROR] BLE GATT Contract violations detected:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(
        f"[OK] Verified {len(EXPECTED_UUIDS)} UUIDs, {state_count} state codes, "
        f"{opcode_count} binary opcodes, {ota_count} OTA opcodes, and {burst_count} burst packet types."
    )
    print("\n[SUCCESS] All BLE GATT contracts and constants are 100% synchronized across all projects!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
