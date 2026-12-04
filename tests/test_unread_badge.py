import io
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import read_unread_badge as badge


def icon_with_badge(level):
    size = 64
    pixels = bytearray((255, 1, 1, 1) * (size * size))
    columns = 7 if level > 9 else 3
    cell = max(size // 16, 1)
    center_x = size - size * 0.3
    center_y = size * 0.3
    left = badge._rounded(center_x - columns * cell / 2)
    top = badge._rounded(center_y - 5 * cell / 2)
    digit = badge.DIGITS[min(level, 9) - 1]

    for row in range(5):
        for column in range(columns):
            if column < 3:
                ink = digit[row] >> (2 - column) & 1
            elif column == 3:
                ink = False
            else:
                ink = badge.PLUS[row] >> (6 - column) & 1
            color = (255, 255, 255, 255) if ink else (255, 247, 37, 37)
            for y in range(top + row * cell, top + (row + 1) * cell):
                for x in range(left + column * cell, left + (column + 1) * cell):
                    offset = (y * size + x) * 4
                    pixels[offset : offset + 4] = bytes(color)
    return bytes(pixels)


class DecodeBadgeTest(unittest.TestCase):
    def test_decodes_badge_digits(self):
        for count in (1, 2, 5, 9):
            with self.subTest(count=count):
                self.assertEqual(
                    badge.decode_badge(64, 64, icon_with_badge(count)),
                    str(count),
                )

    def test_decodes_zapfast_overflow_badge(self):
        self.assertEqual(
            badge.decode_badge(64, 64, icon_with_badge(10)),
            "9+",
        )

    def test_unbadged_icon_has_no_count(self):
        pixels = bytes((255, 1, 1, 1) * (64 * 64))
        self.assertEqual(badge.decode_badge(64, 64, pixels), "")

    def test_parses_status_notifier_pixmap(self):
        raw = "a(iiay) 1 1 1 4 255 1 2 3"
        self.assertEqual(badge.parse_pixmaps(raw), [(1, 1, bytes((255, 1, 2, 3)))])

    def test_rejects_pixmaps_over_aggregate_byte_limit(self):
        raw = "a(iiay) 2 1 1 4 0 0 0 0 1 1 4 0 0 0 0"
        with patch.object(badge, "MAX_TOTAL_PIXMAP_BYTES", 4):
            self.assertEqual(badge.parse_pixmaps(raw), [])

    def test_service_scan_stops_at_candidate_limit(self):
        services = "\n".join(
            f"org.kde.StatusNotifierItem-service{number} 1 :1.{number}"
            for number in range(badge.MAX_SERVICE_CANDIDATES + 1)
        )
        with patch.object(
            badge,
            "run_busctl",
            side_effect=[services] + ["s \"other\"" for _ in range(badge.MAX_SERVICE_CANDIDATES)],
        ) as run_busctl:
            self.assertIsNone(badge.zapfast_service(time.monotonic() + 1))
        self.assertEqual(run_busctl.call_count, badge.MAX_SERVICE_CANDIDATES + 1)

    def test_service_scan_stops_when_total_deadline_expires(self):
        services = "org.kde.StatusNotifierItem-service 1 :1.1"
        with patch.object(badge, "run_busctl", return_value=services) as run_busctl:
            with patch.object(badge.time, "monotonic", return_value=12.0):
                self.assertIsNone(badge.zapfast_service(deadline=11.0))
        self.assertEqual(run_busctl.call_count, 1)

    def test_bounded_command_stops_after_output_limit(self):
        command = [sys.executable, "-c", "import sys; sys.stdout.write('x' * 10000)"]
        with self.assertRaises(badge.OutputLimitExceeded):
            badge.run_bounded_command(command, 128, time.monotonic() + 2)

    def test_bounded_command_obeys_deadline(self):
        command = [sys.executable, "-c", "import time; time.sleep(30)"]
        started = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            badge.run_bounded_command(command, 128, started + 0.1)
        self.assertLess(time.monotonic() - started, 1)

    def test_launcher_monitor_rejects_oversized_record(self):
        forwarder = badge.BoundedLineForwarder(max_record_bytes=8)
        output = io.BytesIO()

        self.assertTrue(forwarder.feed(b"12345678\n", output))
        self.assertFalse(forwarder.feed(b"123456789\n", output))
        self.assertEqual(output.getvalue(), b"12345678\n")

    def test_stopping_launcher_monitor_reaps_busctl_child(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            pid_file = temp_path / "child.pid"
            fake_busctl = temp_path / "busctl"
            fake_busctl.write_text(
                f"#!{sys.executable}\n"
                "import os, time\n"
                "with open(os.environ['PID_FILE'], 'w') as pid_file:\n"
                "    pid_file.write(str(os.getpid()))\n"
                "time.sleep(30)\n"
            )
            fake_busctl.chmod(0o755)
            environment = os.environ.copy()
            environment["PATH"] = f"{temp_dir}{os.pathsep}{environment['PATH']}"
            environment["PID_FILE"] = str(pid_file)
            monitor = subprocess.Popen(
                [sys.executable, str(Path(badge.__file__)), "--monitor-launcher-entry"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=environment,
            )
            try:
                wait_deadline = time.monotonic() + 2
                while not pid_file.exists() and monitor.poll() is None and time.monotonic() < wait_deadline:
                    time.sleep(0.01)
                self.assertTrue(pid_file.exists(), "monitor did not start its busctl child")
                child_pid = int(pid_file.read_text())

                monitor.send_signal(signal.SIGTERM)
                _, stderr = monitor.communicate(timeout=2)
                self.assertEqual(monitor.returncode, 0, stderr.decode())
                with self.assertRaises(ProcessLookupError):
                    os.kill(child_pid, 0)
            finally:
                if monitor.poll() is None:
                    monitor.kill()
                    monitor.wait()


if __name__ == "__main__":
    unittest.main()
