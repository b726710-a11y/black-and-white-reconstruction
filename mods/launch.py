"""Entry point for isolated Python startup without a user site or PYTHONPATH."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mods.editor import main

if __name__ == "__main__":
    sys.exit(main())
