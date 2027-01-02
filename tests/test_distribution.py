"""Portable checks for release files and standalone Blood workspaces."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from package_desktop import checksums, SOURCE
from sounds_lock import sounds_lock


class Distribution(unittest.TestCase):
    def test_isolated_lock(self):
        lock = (ROOT / "package.lock").read_text()
        expected = sounds_lock(lock)
        self.assertIn('name: "sounds"', expected)
        self.assertEqual(expected.count("LockedDep"), 1)
        self.assertEqual(sounds_lock(expected), expected)
        self.assertEqual(sounds_lock(lock.replace("\n", "\r\n").replace("    ", "\t")), expected)
        for invalid in ("Lock {}", expected + expected):
            with self.assertRaises(ValueError):
                sounds_lock(invalid)

    def test_bundle_boundaries(self):
        for path in SOURCE:
            self.assertTrue((ROOT / path).exists(), path)
            self.assertNotIn(Path(path).parts[0], {"assets", "projects", "build"})
        self.assertEqual({name for name in SOURCE if name.startswith("songs")},
                         {"songs/how-low-60s", "songs/nodetool-showcase", "songs/fablesynth-showcase"})

    def test_release_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("windows-x64.zip", "macos-arm64.tar.gz", "linux-x64.tar.gz", "linux-arm64.tar.gz"):
                with self.assertRaises(ValueError):
                    checksums(directory)
                (directory / ("Retake-" + name)).write_bytes(name.encode())
            checksums(directory)
            lines = (directory / "SHA256SUMS").read_text().splitlines()
            self.assertEqual(len(lines), 4)
            for line in lines:
                digest, name = line.split("  ")
                self.assertEqual(hashlib.sha256((directory / name).read_bytes()).hexdigest(), digest)
            (directory / "extra").touch()
            with self.assertRaises(ValueError):
                checksums(directory)


if __name__ == "__main__":
    unittest.main()
