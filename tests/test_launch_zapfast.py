import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "plugin" / "hypr" / "launch-zapfast"


def executable(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(contents)
    path.chmod(0o755)


class LaunchZapFastTest(unittest.TestCase):
    def test_uses_highest_versioned_appimage(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            applications = home / "Applications"
            executable(
                applications / "zapfast-0.9.0-x86_64.AppImage",
                "#!/bin/sh\nprintf 'old:%s' \"$*\"\n",
            )
            executable(
                applications / "zapfast-0.10.0-x86_64.AppImage",
                "#!/bin/sh\nprintf 'new:%s' \"$*\"\n",
            )
            env = {**os.environ, "HOME": str(home)}
            result = subprocess.run(
                [str(LAUNCHER), "quit"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(result.stdout, "new:quit")

    def test_falls_back_to_path_without_an_appimage(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            bin_dir = home / "bin"
            executable(bin_dir / "zapfast", "#!/bin/sh\nprintf 'fallback:%s' \"$*\"\n")
            env = {
                **os.environ,
                "HOME": str(home),
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
            }
            result = subprocess.run(
                [str(LAUNCHER), "quit"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(result.stdout, "fallback:quit")


if __name__ == "__main__":
    unittest.main()
