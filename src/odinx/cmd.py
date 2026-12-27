
import os
from pathlib import Path
import shlex
import subprocess

def RUN(args: list[str], cwd: Path, shell: bool = False,
        env: dict[str, str] = {}, capture=True):
    command_args = _shell_line(args) if shell else args
    res = subprocess.run(command_args, cwd=cwd, shell=shell,
                         env={**os.environ, **env},
                         capture_output=capture, text=True, errors="replace")
    return res.returncode, res.stdout, res.stderr

def _shell_line(args: list[str]) -> str:
    join = subprocess.list2cmdline if os.name == "nt" else shlex.join
    rest = join(args[1:])
    return f"{args[0]} {rest}" if rest else args[0]