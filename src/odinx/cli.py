from pathlib import Path
import sys

from odinx import project
from odinx.cmd import RUN

ERR_NOROOT = "Can't find project root"

USAGE = """\
Usage:
    odinx init           - Create odin project in this folder
    odinx build          - Build the project
    odinx release        - Build the project as release
    odinx run            - Run the project
    odinx ols            - Generate ols.json (Odin Language Server json)
    odinx target         - List of targets
    odinx target [name]  - Change target for the project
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
        return call_build_command(cwd, 'build')
    elif command == "run":
        return call_build_command(cwd, 'run')
    elif command == "release":
        return call_build_command(cwd, 'build', release=True)
    elif command == "target":
        if len(args) < 1:
            _, _, output = RUN(['odin', 'build', '.', '-target:?'], cwd=cwd)
            print(output)
        else:
            root = project.get_project_root(cwd)
            if not root:
                print(ERR_NOROOT)
                return -1
            project.set_target(root, args[0])
        return 0
    elif command == "ols":
        root = project.get_project_root(cwd)
        if not root:
            print(ERR_NOROOT)
            return -1
        project.generate_ols(root)
        return 0
    else:
        print("Wrong command")
    return -1

def call_build_command(cwd: Path, type:str, release=False):
    root = project.get_project_root(cwd)
    if not root:
        print(ERR_NOROOT)
        return -1

    # TODO change src
    code, stdout, stderr = project.run_configured_build(root, "src", type=type, release=release)
    print(stdout)

    if code != 0:
        print("="*16)
        print(stderr)
    
    return code