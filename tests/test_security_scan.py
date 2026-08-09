from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCANNER = REPO_ROOT / "scripts" / "security_scan.py"


class SecurityScanTests(unittest.TestCase):
    def run_scan(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCANNER), str(root)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def test_accepts_safe_repository(self) -> None:
        with tempfile.TemporaryDirectory(prefix="security-scan-safe-") as directory:
            root = Path(directory)
            (root / "example.py").write_text("print('offline and safe')\n", encoding="utf-8")
            result = self.run_scan(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_detects_local_paths_dangerous_commands_and_network_code(self) -> None:
        with tempfile.TemporaryDirectory(prefix="security-scan-unsafe-") as directory:
            root = Path(directory)
            unsafe_source = "\n".join(
                (
                    "# " + "/" + "Users" + "/example/private/file.txt",
                    "# " + "rm " + "-rf generated-output",
                    "import " + "requests",
                )
            )
            (root / "unsafe.py").write_text(unsafe_source, encoding="utf-8")
            result = self.run_scan(root)
            self.assertEqual(result.returncode, 1)
            self.assertIn("local-macos-path", result.stdout)
            self.assertIn("recursive-delete", result.stdout)
            self.assertIn("python-network", result.stdout)


if __name__ == "__main__":
    unittest.main()
