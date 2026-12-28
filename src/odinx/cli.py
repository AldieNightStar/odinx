from pathlib import Path
import sys

from odinx import gen, project, str_util
from odinx.cmd import RUN
from odinx.str_util import HORIZONTAL_LINE, HORIZONTAL_LINE_LONG

ERR_NOROOT = "Can't find project root"
ERR_NOSRC = "Please, provide source folder name. For example: \"src\" or \"all\""
ERR_COMMAND = "Wrong command"
BANNED_ALLSRC_COMMANDS = ("run", "doc")

USAGE = """\
Usage:
    odinx init                - Create odin project in this folder
    
    odinx build src           - Build the src in project
    odinx build all           - Build all src_* in project
    odinx release src         - Build the src in project as release
    odinx release all         - Release all src_* in project
    odinx run src             - Run the project

    odinx test src            - Run all tests in src folder
    odinx test src [tests...] - Run specific tests in src folder (test function name divided by space)

    odinx object src          - Build object files
    odinx shared src          - Build shared library
    odinx llvm src            - Build llvm-ir *.ll files

    odinx generate src        - Run generation for specific src project
    odinx generate all        - Run generation for all src projects

    odinx ols                 - Generate ols.json (Odin Language Server json)
    odinx ols src             - Generate ols.json with specific target from specific src
    odinx target              - List of targets
    odinx target src [name]   - Change target for the src in project
    
    odinx doc src            - Show documentation for package
    odinx doc src main.odin  - Show documentation for file
    odinx doc src foo/bar    - Show documentation for packages inside src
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
        if project.is_empty(cwd):
            project.init_project(cwd)
            return 0
        else:
            print("Please init in empty folder")
            return -1
    elif command == "build":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], build_type='build')
    elif command == "run":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], build_type='run', capture=False)
    elif command == "release":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], build_type='build', release=True)
    elif command == "shared":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], build_type='build', release=True, build_mode="shared")
    elif command == "object":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], build_type='build', release=True, build_mode="shared")
    elif command == "llvm":
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_build_command(cwd, src_name=args[0], build_type='build', release=True, build_mode="llvm-ir", build_as_folder=True)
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
    elif command == "test":
        root = project.get_project_root(cwd)
        if not root:
            print(ERR_NOROOT)
            return -1
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_test_command(root, args[0], args[1:])
    elif command == "doc":
        root = project.get_project_root(cwd)
        if not root:
            print(ERR_NOROOT)
            return -1
        if len(args) < 1:
            print(ERR_NOSRC)
            return -1
        return call_doc_command(root, args[0], args[1:])
    else:
        root = project.get_project_root(cwd)
        if not root:
            print(ERR_COMMAND)
            return -1
        
        scripts = project.get_project_scripts(root)
        if command not in scripts:
            print(ERR_COMMAND)
            return -1

        code, _, _ = project.run_project_script(root, scripts[command], args)
        return code

def print_usage():
    root = project.get_project_root(project.get_cwd())
    scripts = project.get_project_scripts(root) if root else {}
    print(USAGE)
    if scripts:
        print("\nSCRIPTS:")
        for script_name, script_action in scripts.items():
            script_name_stripped = str_util.strip_ending_dots(script_name, 25) + " [args]"
            script_action_stripped = str_util.strip_ending_dots(script_action, 50)
            print(f"    odinx {script_name_stripped:32} - Runs: {script_action_stripped}")
    print("")

def call_build_command(cwd: Path, src_name: str, build_type:str, release=False, build_mode="", capture=True, build_as_folder=False):
    root = project.get_project_root(cwd)
    if not root:
        print(ERR_NOROOT)
        return -1

    if not project.src_name_exist(root, src_name):
        print(f"No such src name: {src_name}")
        return -1

    if src_name == "all" and build_type in BANNED_ALLSRC_COMMANDS:
        print(f"Can't {build_type} all src_* at once")
        return -1

    keep_executable = True
    if release:
        keep_executable = False
    elif build_type == "doc":
        keep_executable = False
    
    src_names = project.get_src_names(root) if src_name == "all"  else [src_name]
    codes: list[int] = []

    for src in src_names:
        code, stdout, stderr = project.run_configured_build(
            root,
            src_name=src,
            build_type=build_type,
            release=release,
            build_mode=build_mode,
            capture=capture,
            keep_executable=keep_executable,
            build_as_folder=build_as_folder,
            single_module=True,
        )
        if capture:
            print(stdout)
            if code != 0:
                print(f"{HORIZONTAL_LINE} ERROR {HORIZONTAL_LINE}")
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

    if not project.src_name_exist(root, src_name):
        print(f"No such src name: {src_name}")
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

def call_test_command(root: Path, src_name: str, tests: list[str]) -> int:
    if not project.src_name_exist(root, src_name):
        print(f"No such src name: {src_name}")
        return -1

    target = project.get_host_platform()
    code, stdout, stderr = project.run_configured_build(root, src_name, build_type="test", override_platform=target, test_names=tests, keep_executable=True)
    print(HORIZONTAL_LINE_LONG)
    print(stdout)
    print(stderr)

    if code != 0:
        output = stdout + stderr
        errors = project.get_test_fails(output)
        if errors:
            print(HORIZONTAL_LINE_LONG)
            for file, line, test_name, message in errors:
                # ("main.odin", 17, "test2", "runtime assertion: ok2")
                print(f"❌ {src_name} // {file}:{line} [{test_name}]  ==>  {message}")
            print(HORIZONTAL_LINE_LONG)

    return code

def call_doc_command(root: Path, src_name: str, args: list[str]) -> int:
    code, _, _ = project.run_doc(root, src_name, args[0] if args else None)
    return code 