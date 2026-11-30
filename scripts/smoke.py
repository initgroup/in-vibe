"""Exercise the real UTF-8 CLI with a BOM, CRLF, blank and duplicate lines."""
import subprocess
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    output = subprocess.run(
        [sys.executable, "-B", "-m", "src.lines"], cwd=root, capture_output=True,
        input=" 서울 \r\n\r\n부산\r\n서울\r\n".encode("utf-8-sig"), timeout=8,
    )
    ok = output.returncode == 0 and output.stdout == "서울\n부산\n".encode("utf-8")
    print("CLI-01:", "passed" if ok else "failed")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
