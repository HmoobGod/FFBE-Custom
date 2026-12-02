"""Locate candidate main-process Java crash stacks in a retained epoch-format ADB crash buffer."""
import argparse
import json
import re
import sys
from pathlib import Path

PACKAGE = "com.exvius.offline.test"
# adb logcat -b crash -d -v threadtime -v epoch AndroidRuntime:E '*:S'
LINE = re.compile(r"\s*(\d+)\.(\d{3,9})\s+(\d+)\s+(\d+)\s+[EF]\s+AndroidRuntime\s*: ?(.*)")
PROCESS = re.compile(r"Process: ([\w.:]+), PID: (\d+)")
NAME = r"(?:[A-Za-z_$][\w$]*\.)+[A-Za-z_$][\w$]*"
EXCEPTION = re.compile(rf"(?:(Caused by:)\s+)?({NAME})(?::.*)?")
FRAME = re.compile(rf"at ({NAME}|{NAME}\.<(?:cl)?init>)\(.*\)")
MAX_BYTES = 32 * 1024 * 1024


def candidates(lines, exit_ms):
    # Fatal logging precedes the system exit. Retain ambiguity from rapid restarts.
    events = []
    active = {}
    total = 0
    for raw in lines:
        total += len(raw)
        if total > MAX_BYTES:
            raise ValueError("crash buffer exceeds 32 MiB")
        line = LINE.fullmatch(raw.decode("utf-8", "replace").rstrip("\r\n"))
        if not line:
            continue
        seconds, fraction, pid, tid, message = line.groups()
        time_ms = int(seconds) * 1000 + int(fraction[:3])
        thread = (pid, tid)
        if message.startswith("FATAL EXCEPTION:"):
            active.pop(thread, None)
            if exit_ms - 30000 <= time_ms <= exit_ms:
                event = {"fatal_ms": time_ms, "main_process": False, "suppressed": False, "exceptions": []}
                active[thread] = event
                events.append(event)
            continue
        event = active.get(thread)
        if event is None or time_ms > exit_ms or not 0 <= time_ms - event["fatal_ms"] <= 2000:
            continue
        is_top_level_cause = message.startswith("Caused by:")
        message = message.strip()
        if message.startswith("Process:"):
            proc = PROCESS.fullmatch(message)
            if proc and proc.groups() == (PACKAGE, pid) and not event["main_process"]:
                event["main_process"] = True
            else:
                active.pop(thread, None)
            continue
        if not event["main_process"]:
            continue
        if message.startswith("Suppressed:"):
            event["suppressed"] = True
        if is_top_level_cause:
            event["suppressed"] = False
        if event["suppressed"]:
            continue
        chain = event["exceptions"]
        exc = EXCEPTION.fullmatch(message)
        if exc and (not chain or exc[1]):
            chain.append({"type": exc[2], "frames": []})
        elif chain and len(chain[-1]["frames"]) < 6:
            frame = FRAME.fullmatch(message)
            if frame:
                chain[-1]["frames"].append(frame[1])
    return [{"fatal_ms": event["fatal_ms"], "exceptions": event["exceptions"]}
            for event in events if event["main_process"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="private epoch/threadtime AndroidRuntime log")
    parser.add_argument("--exit-ms", type=int, required=True, help="system exit timestamp from the report")
    args = parser.parse_args()
    try:
        with args.log.open("rb") as stream:
            if args.log.stat().st_size > MAX_BYTES:
                raise ValueError("oversize")
            events = candidates(stream, args.exit_ms)
    except (OSError, ValueError):
        parser.exit(2, "Unable to read the bounded AndroidRuntime log.\n")
    print(json.dumps({"exit_ms": args.exit_ms, "candidate_main_process_crashes": events}, indent=2))
    return 0 if events else 1


if __name__ == "__main__":
    sys.exit(main())
