from pathlib import Path
import sys

from odinx import build, project


USAGE = """\
Usage:
    odinx init      - Create odin project in this folder
    odinx build     - Build the project
    odinx ols       - Generate ols.json (Odin Language Server json)
"""

def Main(args: list[str]):
    if len(args) < 1 or args[0] in ('-h', '--help'):
        print(USAGE)
        return sys.exit(-1)
    command = args[0]
    code = dispatch(command, args[1:])
    sys.exit(code)

def dispatch(command: str, args: list[str]):
    cwd = project.get_cwd()
    if command == "init":
        project.init_project(cwd)
        return 0
    elif command == "build":
        return call_build_command(cwd)
    elif command == "ols":
        root = project.get_project_root(cwd)
        if root is None:
            print("Can't find project root")
            return -1
        project.generate_ols(root)
        return 0
    else:
        print("Wrong command")
    return -1

def call_build_command(cwd: Path):
    root = project.get_project_root(cwd)
    if root is None:
        print("Can't find project root")
        return -1

    code, stdout, stderr = build.run_configured_build(root, "src") # TODO change
    print(stdout)

    if code != 0:
        print("="*16)
        print(stderr)
    
    return code