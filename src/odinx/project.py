import copy
import glob
import io
import json
import os
from pathlib import Path
import shlex
import typing

from odinx.cmd import RUN

HORIZONTAL_LINE = "*=-="*6

# TODO change
BUILD_FOLDER = "build"

PROJECT_CONFIG = "odinproject.json"

GITIGNORE = """\
.vscode
build
"""

GEN_LINE_PREFIXES = ["//+", "// +"]

PROJECT_JSON = {
    "name": "",
    "collections": {},
    "args": [],
    "targets": {
        "src": ""
    },
    "scripts": {
        "hello": "echo Hello world!"
    }
}

OLS_NAME = 'ols.json'
OLS_JSON = {
    "$schema": "https://raw.githubusercontent.com/DanielGavin/ols/master/misc/ols.schema.json",
    "enable_document_symbols": True,
    "enable_hover": True,
    "enable_snippets": True,
    "collections": []
}

MAIN_ODIN_FILE = """\
package main

import "core:fmt"

main :: proc() {
    fmt.println("Hello odin")
}
"""

def get_cwd():
    return Path(os.getcwd())

def read_json(root: Path, name: str) -> dict[str, typing.Any]:
    json_file = (root / name).resolve()
    with open(json_file, 'r') as f:
        return json.load(f)

def write_json(root: Path, name: str, value: dict):
    json_file = (root / name).resolve()
    with open(json_file, 'w') as f:
        return json.dump(value, f, indent=4)

def read_project_config(root: Path) -> dict[str, typing.Any]:
    return read_json(root, PROJECT_CONFIG)

def write_project_config(root: Path, config: dict):
    write_json(root, PROJECT_CONFIG, config)

def get_project_root(cwd: Path) -> Path | None:
    for folder in [cwd, *cwd.parents]:
        if (folder / PROJECT_CONFIG).exists():
            return folder
    return None

def write_file(root: Path, name: str, src: str):
    file = (root / name).resolve()
    file.write_text(src)

def write_gitignore(root: Path):
    write_file(root, ".gitignore", GITIGNORE)

def make_folder(root: Path, name: str):
    (root / name).mkdir(parents=True, exist_ok=True)

def init_project(root: Path):
    project_json = copy.deepcopy(PROJECT_JSON)
    project_json["name"] = root.stem
    write_json(root, PROJECT_CONFIG, project_json)

    make_folder(root, "src")
    write_file(root, "src/main.odin", MAIN_ODIN_FILE)
    write_file(root, '.gitignore', GITIGNORE)

def generate_ols(root: Path, src_name: str | None = None):
    config = read_project_config(root)

    ols = copy.deepcopy(OLS_JSON)
    ols_collections = typing.cast(list[dict], ols.setdefault('collections', []))
    for colname, colvalue in config.get('collections', {}).items():
        ols_collections.append({"name": colname, "path": colvalue})

    # Profiles
    ols_profiles = typing.cast(list[dict], ols.setdefault("profiles", []))
    targets = get_targets(root)
    profile_names: list[str] = []
    for src in get_src_names(root):
        target = targets.get(src, "")
        if target in ("", None):
            continue
        profile = generate_ols_profile(src, target)
        profile_names.append(profile['name'])
        ols_profiles.append(profile)

    # Current profile
    if src_name and f"profile_{src_name}" in profile_names:
        ols["profile"] = f"profile_{src_name}"
    else:
        ols['profile'] = ""
    print(f"OLS Profile set to \"{ols['profile'] or 'default'}\"")

    write_json(root, OLS_NAME, ols)


def run_build(root: Path, src_name: str, args: list[str], collections: dict[str, str]={}, release=False, type="build", target="", build_mode="") -> tuple[int, str, str]:
    build_output = (root / BUILD_FOLDER / f"build_{get_src_suffix(src_name)}").resolve()
    make_folder(root, BUILD_FOLDER)

    extra_linker_flags: list[str] = []

    additional_args = [*args]
    if release:
        additional_args.append('-o:speed')
    if len(target) > 0:
        additional_args.append(f'-target:{target}')
    for colname, colvalue in collections.items():
        additional_args.append(f"-collection:{colname}={colvalue}")
    if build_mode:
        additional_args.append(f"-build-mode:{build_mode}")

        # Linux linker flags
        if build_mode == "shared" and "linux" in target:
            shared_map_file = Path(f"{build_output}.map")
            shared_map_file.write_text("{ local: __*; _odin*; main; };")
            extra_linker_flags.append(f"-Wl,--version-script={shared_map_file}")

    # On linux we add -extra-linker-flags
    if extra_linker_flags and "linux" in target:
        additional_args.append(f"-extra-linker-flags:{" ".join(extra_linker_flags)}")

    real_args = ['odin', type, '.', *additional_args, f"-out:{build_output}"]
    build_str = ' \\\n  '.join(real_args)

    print(f"{HORIZONTAL_LINE} BUILDING [{src_name}] ...\n\n{build_str}")

    return RUN(real_args, cwd=root / src_name)

def run_configured_build(root: Path, src_name: str, release=False, type="build", build_mode="") -> tuple[int, str, str]:
    config = read_project_config(root)
    target = get_targets(root)[src_name]
    return run_build(
        root=root,
        src_name=src_name,
        args=config.get('args', []),
        collections=config.get("collections", {}),
        type=type,
        release=release,
        target=target,
        build_mode=build_mode
    )

def set_target(root: Path, src_name: str, target: str):
    config = read_project_config(root)
    targets = config.setdefault('targets', {})
    targets[src_name] = target
    write_project_config(root, config)

def get_targets(root: Path):
    config = read_project_config(root)
    return config.get('targets', {})

def get_src_names(root: Path) -> list[str]:
    dirs: list[str] = []
    for dir in root.iterdir():
        name = dir.stem
        if name == "src" or name.startswith("src_"):
            dirs.append(name)
    return dirs

def get_src_suffix(name: str):
    if name.startswith("src_"): return name[4:]
    return name

def generate_ols_profile(src_name: str, target: str):
    osname, arch = target.split("_", 1)
    return {"name": f"profile_{src_name}", "os": osname, "arch": arch, "checker_path": [src_name]}

def get_project_scripts(root: Path):
    config = read_project_config(root)
    scripts = config.get('scripts', {})
    return scripts

def run_project_script(root: Path, script_value: str, args: list[str]):
    return RUN([script_value, *args], cwd=root, shell=True)

def get_all_files(root: Path, src_name: str, ext = "odin") -> list[Path]:
    arr = glob.glob(f"{src_name}/**.{ext}", recursive=True, root_dir=root)
    return [Path(file).resolve() for file in arr]

def read_file_gen_lines(path: Path, prefixes = GEN_LINE_PREFIXES) -> list[tuple[int, str]]:
    line_id = 0
    lines = []
    with io.open(path, 'r', encoding="utf-8") as f:
        for line in f.readlines():
            line_id += 1
            line = line.strip()
            for prefix in prefixes:
                if line.startswith(prefix):
                    lines.append((line_id, line))
    return lines

def read_all_files_gen_lines(root: Path, src_name: str, prefixes= GEN_LINE_PREFIXES) -> list[tuple[Path, int, str]]:
    lines = []
    for file in get_all_files(root, src_name):
        for line_id, line in read_file_gen_lines(file, prefixes):
            lines.append((file, line_id, line))
    return lines

def run_code_generation(root: Path, src_name: str) -> list[tuple[Path, int, str, int]]:
    errors = []
    for file, line_id, line in read_all_files_gen_lines(root, src_name):
        # Remove prefixes as in GEN_LINE_PREFIXES
        for prefix in GEN_LINE_PREFIXES:
            if line.startswith(prefix):
                line = line[len(prefix):].strip()
                break

        # Now start script
        args = shlex.split(line)
        args_str = "  ".join(args)

        print(f">>> {file.relative_to(root)}:{line_id} ==> {args_str}")
        code, stdout, stderr = RUN(args, file.parent, shell=True, env={
            "GEN_FILE": str(file.resolve()),
            "GEN_FILE_LINE_ID": str(line_id),
            "GEN_FILE_LINE": line,
            "GEN_FILE_DIR": str(file.parent.resolve()),
            "GEN_PROJECT_NAME": str(root.stem),
            "GEN_PROJECT_ROOT": str(root.resolve())
        })

        print(stdout)
        if code != 0:
            print(f"Return code is {code}")
            print(stderr)
            errors.append((file, line_id, line, code))
    return errors
