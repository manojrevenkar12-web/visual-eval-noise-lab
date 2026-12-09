import os
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VEL_ROOT", str(Path(__file__).resolve().parents[1]))
