#!/usr/bin/env python3
"""Read the unread badge ZapFast draws into its StatusNotifierItem icon."""

import io
import json
import math
import os
import re
import selectors
import signal
import subprocess
import sys
import time


STATUS_ITEM_PREFIX = "org.kde.StatusNotifierItem-"
STATUS_CHECK_TIMEOUT_SECONDS = 2.0
BUS_COMMAND_TIMEOUT_SECONDS = 1.0
MAX_SERVICE_LIST_BYTES = 256 * 1024
MAX_SERVICE_LIST_LINES = 1024
MAX_SERVICE_CANDIDATES = 64
MAX_ID_REPLY_BYTES = 4 * 1024
MAX_ICON_REPLY_BYTES = 6 * 1024 * 1024 + 16 * 1024
MAX_PIXMAPS = 8
MAX_PIXMAP_DIMENSION = 512
MAX_TOTAL_PIXMAP_BYTES = 1536 * 1024
LAUNCHER_ENTRY_RECORD_MAX_BYTES = 16 * 1024
MONITOR_READ_CHUNK_BYTES = 4 * 1024
BADGE_RED = (247, 37, 37)
DIGITS = (
    (0b010, 0b110, 0b010, 0b010, 0b111),
    (0b111, 0b001, 0b111, 0b100, 0b111),
    (0b111, 0b001, 0b011, 0b001, 0b111),
    (0b101, 0b101, 0b111, 0b001, 0b001),
    (0b111, 0b100, 0b111, 0b001, 0b111),
    (0b111, 0b100, 0b111, 0b101, 0b111),
    (0b111, 0b001, 0b010, 0b010, 0b010),
    (0b111, 0b101, 0b111, 0b101, 0b111),
    (0b111, 0b101, 0b111, 0b001, 0b111),
)
PLUS = (0b000, 0b010, 0b111, 0b010, 0b000)


class OutputLimitExceeded(subprocess.SubprocessError):
    """Raised when a command writes more than the caller's output budget."""


def _stop_process(process):
    if process.poll() is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass
    process.wait()


def run_bounded_command(command, max_output_bytes, deadline):
    """Read a command's stdout incrementally, with a byte and wall-clock cap."""
    command_deadline = min(deadline, time.monotonic() + BUS_COMMAND_TIMEOUT_SECONDS)
    if command_deadline <= time.monotonic():
        raise subprocess.TimeoutExpired(command, 0)

    process = None
    output = bytearray()
    selector = selectors.DefaultSelector()
    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )
        selector.register(process.stdout, selectors.EVENT_READ)
        while True:
            remaining = command_deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(command, BUS_COMMAND_TIMEOUT_SECONDS)
            if not selector.select(remaining):
                raise subprocess.TimeoutExpired(command, BUS_COMMAND_TIMEOUT_SECONDS)

            chunk = os.read(
                process.stdout.fileno(),
                min(64 * 1024, max_output_bytes - len(output) + 1),
            )
            if not chunk:
                selector.unregister(process.stdout)
                break
            output.extend(chunk)
            if len(output) > max_output_bytes:
                raise OutputLimitExceeded(
                    f"command stdout exceeded {max_output_bytes} bytes"
                )

        remaining = command_deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, BUS_COMMAND_TIMEOUT_SECONDS)
        return_code = process.wait(timeout=remaining)
        if return_code:
            raise subprocess.CalledProcessError(return_code, command, output=bytes(output))
        return output
    except BaseException:
        if process is not None:
            _stop_process(process)
        raise
    finally:
        selector.close()
        if process is not None and process.stdout:
            process.stdout.close()


def run_busctl(*args, max_output_bytes, deadline):
    output = run_bounded_command(
        ["busctl", "--user", *args],
        max_output_bytes=max_output_bytes,
        deadline=deadline,
    )
    return output.decode("utf-8").strip()


def zapfast_service(deadline):
    service_list = run_busctl(
        "list",
        "--no-pager",
        "--no-legend",
        max_output_bytes=MAX_SERVICE_LIST_BYTES,
        deadline=deadline,
    )
    candidates = 0
    for line_number, line in enumerate(io.StringIO(service_list), start=1):
        if line_number > MAX_SERVICE_LIST_LINES or time.monotonic() >= deadline:
            break
        fields = line.split(maxsplit=1)
        service = fields[0] if fields else ""
        if not re.fullmatch(r"org\.kde\.StatusNotifierItem-[A-Za-z0-9_.-]+", service):
            continue
        candidates += 1
        if candidates > MAX_SERVICE_CANDIDATES:
            break
        try:
            value = run_busctl(
                "get-property",
                service,
                "/StatusNotifierItem",
                "org.kde.StatusNotifierItem",
                "Id",
                max_output_bytes=MAX_ID_REPLY_BYTES,
                deadline=deadline,
            )
            signature, encoded_id = value.split(maxsplit=1)
            if signature == "s" and json.loads(encoded_id) == "zapfast":
                return service
        except (subprocess.SubprocessError, ValueError, json.JSONDecodeError):
            continue
    return None


def parse_pixmaps(value, deadline=None):
    tokens = (match.group() for match in re.finditer(r"\S+", value))
    if deadline is not None and time.monotonic() >= deadline:
        raise subprocess.TimeoutExpired("parse IconPixmap", 0)
    if next(tokens, None) != "a(iiay)":
        return []

    token_count = 0

    def next_integer():
        nonlocal token_count
        if deadline is not None and time.monotonic() >= deadline:
            raise subprocess.TimeoutExpired("parse IconPixmap", 0)
        token = next(tokens)
        token_count += 1
        if token_count > MAX_TOTAL_PIXMAP_BYTES + MAX_PIXMAPS * 3 + 1:
            raise ValueError("IconPixmap contains too many numeric values")
        return int(token)

    try:
        count = next_integer()
        pixmaps = []
        if count < 0 or count > MAX_PIXMAPS:
            return []
        total_byte_count = 0
        for _ in range(count):
            width, height, byte_count = (
                next_integer(),
                next_integer(),
                next_integer(),
            )
            if (
                width < 1
                or height < 1
                or width > MAX_PIXMAP_DIMENSION
                or height > MAX_PIXMAP_DIMENSION
                or byte_count != width * height * 4
                or total_byte_count + byte_count > MAX_TOTAL_PIXMAP_BYTES
            ):
                return []
            total_byte_count += byte_count
            pixels = bytearray(byte_count)
            for index in range(byte_count):
                pixel = next_integer()
                if pixel < 0 or pixel > 255:
                    return []
                pixels[index] = pixel
            pixmaps.append((width, height, bytes(pixels)))
        if deadline is not None and time.monotonic() >= deadline:
            raise subprocess.TimeoutExpired("parse IconPixmap", 0)
        return pixmaps if next(tokens, None) is None else []
    except (IndexError, StopIteration, ValueError):
        return []


class BoundedLineForwarder:
    """Forward newline records only when each fits within the configured cap."""

    def __init__(self, max_record_bytes):
        self.max_record_bytes = max_record_bytes
        self.pending = bytearray()

    def feed(self, chunk, output):
        self.pending.extend(chunk)
        while True:
            newline = self.pending.find(b"\n")
            if newline < 0:
                break
            if newline > self.max_record_bytes:
                return False
            output.write(self.pending[: newline + 1])
            del self.pending[: newline + 1]
        if len(self.pending) > self.max_record_bytes:
            return False
        output.flush()
        return True


def _stop_monitor(process):
    if process.poll() is None:
        try:
            process.terminate()
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
            except ProcessLookupError:
                pass
    process.wait()


def monitor_launcher_entry():
    """Forward bounded busctl monitor records for the QML badge listener."""
    stop_requested = False

    def request_stop(_signum, _frame):
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    process = subprocess.Popen(
        [
            "busctl",
            "--user",
            "monitor",
            "--json=short",
            "--match=type='signal',interface='com.canonical.Unity.LauncherEntry'",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
    )
    forwarder = BoundedLineForwarder(LAUNCHER_ENTRY_RECORD_MAX_BYTES)
    selector = selectors.DefaultSelector()
    try:
        selector.register(process.stdout, selectors.EVENT_READ)
        while not stop_requested:
            if not selector.select(0.25):
                if process.poll() is not None:
                    break
                continue
            chunk = os.read(process.stdout.fileno(), MONITOR_READ_CHUNK_BYTES)
            if not chunk:
                break
            if not forwarder.feed(chunk, sys.stdout.buffer):
                return 2
        return 0
    finally:
        selector.close()
        process.stdout.close()
        _stop_monitor(process)


def _rounded(value):
    # Rust's f32::round for the positive coordinates used by the badge.
    return math.floor(value + 0.5)


def _cell_color(width, pixels, x, y, cell):
    # Sample the center of each source glyph cell, away from anti-aliased edges.
    px = x + cell // 2
    py = y + cell // 2
    offset = (py * width + px) * 4
    return tuple(pixels[offset : offset + 4])


def _is_ink(color):
    alpha, red, green, blue = color
    return alpha > 240 and red > 235 and green > 235 and blue > 235


def _is_badge_background(color):
    alpha, red, green, blue = color
    return alpha > 240 and (red, green, blue) == BADGE_RED


def _matches_glyph(width, height, pixels, digit, plus=False):
    size = min(width, height)
    cell = max(size // 16, 1)
    columns = 7 if plus else 3
    center_x = size - size * 0.3
    center_y = size * 0.3
    left = _rounded(center_x - columns * cell / 2)
    top = _rounded(center_y - 5 * cell / 2)

    for row in range(5):
        for column in range(columns):
            if column < 3:
                ink = digit[row] >> (2 - column) & 1
            elif column == 3:
                ink = False
            else:
                ink = PLUS[row] >> (6 - column) & 1

            color = _cell_color(width, pixels, left + column * cell, top + row * cell, cell)
            if ink and not _is_ink(color):
                return False
            if not ink and not _is_badge_background(color):
                return False
    return True


def decode_badge(width, height, pixels):
    if width != height or width < 16 or len(pixels) != width * height * 4:
        return ""
    for number, digit in enumerate(DIGITS, start=1):
        if _matches_glyph(width, height, pixels, digit):
            return str(number)
    if _matches_glyph(width, height, pixels, DIGITS[-1], plus=True):
        return "9+"
    return ""


def read_status():
    deadline = time.monotonic() + STATUS_CHECK_TIMEOUT_SECONDS
    service = zapfast_service(deadline)
    if not service:
        return {"running": False, "badge": ""}
    try:
        value = run_busctl(
            "get-property",
            service,
            "/StatusNotifierItem",
            "org.kde.StatusNotifierItem",
            "IconPixmap",
            max_output_bytes=MAX_ICON_REPLY_BYTES,
            deadline=deadline,
        )
        pixmaps = parse_pixmaps(value, deadline=deadline)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"running": True, "badge": ""}
    for width, height, pixels in sorted(
        pixmaps, key=lambda pixmap: pixmap[0] * pixmap[1], reverse=True
    ):
        badge = decode_badge(width, height, pixels)
        if badge:
            return {"running": True, "badge": badge}
    return {"running": True, "badge": ""}


def main(args):
    if args == ["--monitor-launcher-entry"]:
        return monitor_launcher_entry()
    if args:
        return 2

    def terminate_helper(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, terminate_helper)
    try:
        status = read_status()
    except (OSError, subprocess.SubprocessError, ValueError):
        # A missing app, bus, or transient tray update simply hides the badge.
        status = {"running": False, "badge": ""}
    sys.stdout.write(json.dumps(status, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
