"""Match a selected Stage77 Startup-report exit against the pinned unsigned 9095 ELF."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

APK_SHA256 = "590fc009e412e894edaecbc8cb4e965ddecfd564950e8106eb178fb3704b20df"
LIB = "lib/arm64-v8a/libgame.so"
REPORT_HEADER = "Recent process exits (system history, may include earlier builds)"
EXIT = re.compile(r"(\d+) reason=(\d+) \([^()\n]+\) status=(-?\d+)")
FRAME = re.compile(r"#(\d+) (.+?) rel_pc=0x([0-9a-fA-F]{1,16}) .+ \+0x[0-9a-fA-F]+")
DYNSYM = re.compile(r"\s*\d+:\s+([0-9a-fA-F]+)\s+(\d+|0x[0-9a-fA-F]+)\s+"
                    r"FUNC\s+\S+\s+\S+\s+\d+\s+(.+)")


def read_exits(report):
    with report.open("rb") as stream:
        raw = stream.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("Startup report exceeds 2 MiB")
    lines = raw.decode("utf-8-sig").splitlines()
    if lines.count(REPORT_HEADER) != 1:
        raise ValueError("Expected one Stage77 system-history section")
    exits = []
    frame_heading = "Crashing thread frames (up to 16):"
    in_frames = False
    for line in lines[lines.index(REPORT_HEADER) + 1:]:
        if not line.strip() or line.startswith("Persistent startup events"):
            break
        header = EXIT.fullmatch(line)
        if header:
            timestamp, reason, status = map(int, header.groups())
            exits.append({"exit_ms": timestamp, "reason": reason, "status": status, "frames": []})
            in_frames = False
        elif line == frame_heading:
            if not exits or exits[-1]["reason"] != 5 or in_frames:
                raise ValueError("Misplaced frame section")
            in_frames = True
        elif line.startswith("#"):
            frame = FRAME.fullmatch(line)
            if not in_frames or not frame:
                raise ValueError("Invalid frame section")
            index, module, pc = frame.groups()
            frames = exits[-1]["frames"]
            if int(index) != len(frames) or len(frames) >= 16:
                raise ValueError("Unexpected Stage77 frame sequence")
            frames.append((int(index), module == "libgame.so", int(pc, 16)))
        elif line == "No frames retained.":
            if not in_frames or exits[-1]["frames"]:
                raise ValueError("Misplaced empty-frame marker")
            in_frames = False
        elif in_frames or not exits or not line.startswith((
                "Signal: ", "Signal unavailable", "Abort category: ", "Cause categories: ",
                "Native trace unavailable", "Native trace unreadable", "Crashing thread unavailable")):
            raise ValueError("Unrecognized Stage77 history record")
    return exits


def select_exit(exits, timestamp):
    matches = [item for item in exits if item["exit_ms"] == timestamp]
    if len(matches) != 1:
        raise ValueError("Exit timestamp is missing or ambiguous")
    entry = matches[0]
    if entry["reason"] != 5:
        raise ValueError("Selected exit is not an Android native crash (reason 5)")
    return entry


def functions(table):
    result = []
    for line in table.splitlines():
        match = DYNSYM.fullmatch(line)
        if match:
            value, size, name = match.groups()
            start, length = int(value, 16), int(size, 0)
            if length:
                result.append((start, start + length, name))
    return result


def symbolicate(frames, symbols):
    result = []
    for index, game, pc in frames:
        if game:
            matches = sorted({(name, pc - start) for start, end, name in symbols if start <= pc < end})
            result.append({"frame": index, "rel_pc": hex(pc), "covering_exports": [
                {"name": name, "offset": hex(offset)} for name, offset in matches]})
    return result


def file_digest(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def load_symbols(apk):
    with apk.open("rb") as stream:
        if file_digest(stream) != APK_SHA256:
            raise ValueError("Input SHA-256 differs from the exact unsigned 9095 checkpoint")
        with zipfile.ZipFile(stream) as archive, tempfile.TemporaryDirectory() as scratch:
            dll = Path(scratch) / "libgame.so"
            with archive.open(LIB) as src, dll.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            with dll.open("rb") as src:
                elf_hash = file_digest(src)
            table = subprocess.check_output(["readelf", "--dyn-syms", "--wide", "--demangle",
                                             str(dll)], text=True)
    return elf_hash, functions(table)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--exit-ms", type=int, help="selected historical exit, in epoch milliseconds")
    parser.add_argument("--apk", type=Path, help="exact unsigned 9095 reference for symbolication")
    args = parser.parse_args()
    if (args.exit_ms is None) != (args.apk is None):
        parser.error("supply both --exit-ms and --apk, or neither to list retained exits")
    try:
        exits = read_exits(args.report)
        if args.exit_ms is None:
            output = [{k: v for k, v in item.items() if k != "frames"} |
                      {"retained_frames": len(item["frames"])} for item in exits]
        else:
            event = select_exit(exits, args.exit_ms)
            elf_hash, symbols = load_symbols(args.apk)
            output = {"exit_ms": args.exit_ms, "reference_apk_sha256": APK_SHA256,
                      "reference_elf_sha256": elf_hash, "retained_frames": len(event["frames"]),
                      "device_build_match": "unverified by Stage77 report",
                      "libgame_frames": symbolicate(event["frames"], symbols)}
    except (ValueError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile):
        parser.exit(1, "Could not verify the selected report, exit, APK, or symbol table.\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
