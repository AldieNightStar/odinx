
from pathlib import Path
import subprocess


def RUN(args: list[str], cwd: Path):
    res = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace")
    return res.returncode, res.stdout, res.stderr