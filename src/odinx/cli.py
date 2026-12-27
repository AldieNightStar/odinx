from pathlib import Path
import sys

from odinx import gen, project
from odinx.cmd import RUN

ERR_NOROOT = "Can't find project root"
ERR_NOSRC = "Please, provide source folder name. For example: \"src\" or \"all\""
ERR_COMMAND = "Wrong command"

USAGE = """\
Usage:
    odinx init               - Create odin project in this folder
    
    odinx build src          - Build the src in project
    odinx build all          - Build all src_* in project
    odinx release src        - Build the src in project as release
    odinx release all        - Release all src_* in project
    odinx run src            - Run the project

    odinx object src         - Build object files
    odinx shared src         - Build shared library

    odinx generate src       - Run generation for specific src project
    odinx generate all       - Run generation for all src projects

    odinx ols                - Generate ols.json (Odin Language Server json)
    odinx ols src            - Generate ols.json with specific target from specific src
    odinx target             - List of targets
    odinx target src [name]  - Change target for the src in project
"""

def Main(args: list[str]):
    if len(args) < 1 or args[0] in ('-h', '--help'):
        print_usage()
        return sys.exit(-1)
    command = args[0]
    code = dispatch(command, args[1:])
    if code != 0:
        print("Build Failed")
    sys.exit(code)

def dispatch(command: str, args: list[str]):
    cwd = project.get_cwd()
    if command == "init":
        project.init_project(cwd)
        return 0
    elif command == "build":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], type='build')
    elif command == "run":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], type='run')
    elif command == "release":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], type='build', release=True)
    elif command == "shared":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], type='build', release=True, build_mode="shared")
    elif command == "object":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], type='build', release=True, build_mode="shared")
    elif command == "generate":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_generation_command(cwd, src_name=args[0])
    elif command == "target":
        if len(args) < 2:
            _, _, output = RUN(['odin', 'build', '.', '-target:?'], cwd=cwd)
            print(output)
        else:
            root = project.get_project_root(cwd)
            if not root:
                print(ERR_NOROOT)
                return -1
            project.set_target(root, args[0], args[1])
        return 0
    elif command == "ols":
        root = project.get_project_root(cwd)
        if not root:
            print(ERR_NOROOT)
            return -1
        if len(args) < 1:
            project.generate_ols(root)
            return 0
        else:
            project.generate_ols(root, src_name=args[0])
            return 0
    else:
        root = project.get_project_root(cwd)
        if not root:
            print(ERR_COMMAND)
            return -1
        
        scripts = project.get_project_scripts(root)
        if command not in scripts:
            print(ERR_COMMAND)
            return -1

        code, stdout, stderr = project.run_project_script(root, scripts[command], args)
        print(stdout)
        if code != 0:
            print(stderr)
        return code

def print_usage():
    root = project.get_project_root(project.get_cwd())
    scripts = project.get_project_scripts(root) if root else {}
    print(USAGE)
    if scripts:
        print("\nSCRIPTS:")
        for script_name, script_action in scripts.items():
            print(f"    odinx {(script_name + " [args...]"):32} - Runs: {script_action}")
    print("")

def call_build_command(cwd: Path, src_name: str, type:str, release=False, build_mode=""):
    root = project.get_project_root(cwd)
    if not root:
        print(ERR_NOROOT)
        return -1

    if type == "run" and src_name == "all":
        print("Can't run all src_* at once")
        return -1

    src_names = project.get_src_names(root) if src_name == "all"  else [src_name]
    codes: list[int] = []

    for src in src_names:
        code, stdout, stderr = project.run_configured_build(
            root,
            src_name=src,
            type=type,
            release=release,
            build_mode=build_mode
        )
        print(stdout)
        if code != 0:
            hor = "~=~"*6
            print(f"{hor} ERROR {hor}")
            print(stderr)

        codes.append(code)

    # Return 0 when all codes was success
    # Returns 1 when something went wrong
    return 0 if all(code == 0 for code in codes) else -1

def call_generation_command(cwd: Path, src_name: str):
    root = project.get_project_root(cwd)
    if not root:
        print(ERR_NOROOT)
        return -1
    
    all_src_names = project.get_src_names(root) if src_name == "all" else [src_name]
    all_errors = []

    for src in all_src_names:
        errors = gen.run_code_generation(root, src)
        all_errors.extend(errors)
    if errors:
        for file, line_id, line, code in errors:
            print(f"[FAILED CODE: {code} at {file.relative_to(root)}:{line_id}] :: {line}")
    return 0 if len(errors) < 1 else -1