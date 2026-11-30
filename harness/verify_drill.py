"""Chapter 6 entry point. The isolated training fixture lives with the seminar example."""
import runpy
from pathlib import Path

if __name__ == "__main__":
    drill = Path(__file__).resolve().parents[1] / "examples/seminar/harness/verify_drill.py"
    runpy.run_path(str(drill), run_name="__main__")
