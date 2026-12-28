import copy
import glob
import json
import os
from pathlib import Path
import re
import typing
import platform

from odinx import repos, str_util
from odinx.cmd import RUN
from odinx.str_util import HORIZONTAL_LINE

BUILD_FOLDER = "build"
BUILD_REPOS_FOLDER = f"{BUILD_FOLDER}/repos"

BANNED_NAMES_FOR_PROJECT = ["test", "core", "std", "fmt", "odin", "odinx", "repo", "repos", "vendor"]

PROJECT_CONFIG = "odinproject.json"

GITIGNORE = """\
.vscode
build
ols.json
"""

PROJECT_JSON = {
    "name": "",
    "collections": {},
    "args": [],
    "targets": {
        "src": ""
    },
    "scripts": {
        "hello": "echo Hello world!"
    },
    "repos": {}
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

MESSAGE_PATTERN_FAIL_TEST = re.compile(r"\[(?:FATAL|ERROR)\s*\] --- \[[^\]]*\] \[(.+?):(\d+):(\w+)\(\)\] (.*)")
MESSAGE_PATTERN_FAIL_TEST_ANSI = re.compile(r"\x1b\[[0-9;]*m")
MESSAGE_FAIL_PREFIXES = ["runtime assertion:"]

def get_cwd():
    return Path(os.getcwd())

def read_json(root: Path, name: str) -> dict[str, typing.Any]:
    json_file = (root / name).resolve()
    if not json_file.exists():
        return {}
    with open(json_file, 'r') as f:
        return json.load(f)

def write_json(root: Path, name: str, value: dict):
    json_file = (root / name).resolve()
    with open(json_file, 'w') as f:
        return json.dump(value, f, indent=4)

def read_project_config(root: Path) -> dict[str, typing.Any]:
    config = read_json(root, PROJECT_CONFIG)
    collections = config.setdefault("collections", {})
    collections_resolve_full_path(root, collections)
    return config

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
    project_name = root.stem

    if is_name_banned(project_name):
        raise Exception(f"Project name \"{project_name}\" is invalid. Use different")

    project_json = copy.deepcopy(PROJECT_JSON)
    project_json["name"] = project_name
    write_json(root, PROJECT_CONFIG, project_json)

    make_folder(root, "src")
    write_file(root, "src/main.odin", MAIN_ODIN_FILE)
    write_file(root, '.gitignore', GITIGNORE)

def generate_ols(root: Path, src_name: str | None = None):
    config = read_project_config(root)
    collections = config.get('collections', {})
    collections_set_project_as_collection(root, collections)

    # Download and add repositories
    process_repos(root, collections, config.get("repos", {})) 

    ols = copy.deepcopy(OLS_JSON)
    ols_collections = typing.cast(list[dict], ols.setdefault('collections', []))
    for colname, colvalue in collections.items():
        ols_collections.append({"name": colname, "path": colvalue})

    # Profiles
    ols_profiles = typing.cast(list[dict], ols.setdefault("profiles", []))
    targets = get_targets(root)
    current_target = targets.get(src_name) or get_host_platform()
    profile_names: list[str] = []
    for src in get_src_names(root):
        target = targets.get(src)
        if not target:
            continue

        profile = generate_ols_profile(src, target)
        profile_names.append(profile['name'])
        ols_profiles.append(profile)

    # Current profile
    if src_name and f"profile_{src_name}" in profile_names:
        ols["profile"] = f"profile_{src_name}"
        ols['checker_args'] = f"-target:{current_target}"
    else:
        ols['profile'] = ""
    print(f"OLS Profile set to \"{ols['profile'] or 'default'}\" and target: {current_target}")

    write_json(root, OLS_NAME, ols)

def run_doc(root: Path, src_name: str, specific_name: str | None) -> tuple[int, str, str]:
    additional_args: list[str] = []

    if specific_name:
        spec_file_path = (root / src_name / specific_name).resolve()
        spec_file_path_suffixed = Path(f"{spec_file_path}.odin").resolve()

        if spec_file_path.is_file():
            additional_args.append(str(spec_file_path))
            additional_args.append('-file')
        elif spec_file_path.is_dir():
            additional_args.append(str(spec_file_path))
        elif spec_file_path_suffixed.is_file():
            additional_args.append(str(spec_file_path_suffixed))
            additional_args.append('-file')
        else:
            print(f"Invalid name for documentation file or folder: {specific_name}")
            return -1, "", ""
    else:
        additional_args.append('.')

    # Read and setup collections
    config = read_project_config(root)
    collections = config.get('collections', {})
    collections_set_project_as_collection(root, collections)

    build_append_collection_args(collections, additional_args)

    real_args = ['odin', 'doc', *additional_args]
    print_args(f"DOCUMENTATION [{src_name}]", real_args)

    return RUN(real_args, root / src_name, capture=False)

def run_build(
        root: Path,
        src_name: str,
        args: list[str],
        collections: dict[str, str]={},
        release=False,
        build_type="build",
        target="",
        build_mode="",
        capture=True,
        test_names: list[str] = [],
        keep_executable: bool = False,
        build_as_folder=False,
        single_module=False
) -> tuple[int, str, str]:
    build_args = build_prepare_args(
        root=root,
        args=args, 
        target=target,
        src_name=src_name, 
        collections=collections, 
        release=release, 
        build_mode=build_mode,
        test_names=test_names,
        keep_executable=keep_executable,
        build_as_folder=build_as_folder,
        single_module=single_module,
    )
    real_args = ['odin', build_type, '.', *build_args]
    print_args(f"BUILDING [{src_name}]", real_args)

    if build_as_folder:
        output = build_get_output_file(root, src_name, True)
        if output.is_file():
            output.unlink()
        output.mkdir(exist_ok=True, parents=True)

    return RUN(real_args, cwd=root / src_name, capture=capture)

def run_configured_build(
    root: Path,
    src_name: str,
    release=False,
    build_type="build",
    build_mode="",
    override_platform: str|None = None,
    capture=True,
    test_names: list[str] = [],
    keep_executable=False,
    build_as_folder=False,
    single_module=False,
) -> tuple[int, str, str]:
    config = read_project_config(root)
    project_name = get_project_name(root)
    target = override_platform if override_platform else get_targets(root).get(src_name) or get_host_platform()
    collections = config.get("collections", {})

    if is_name_banned(project_name):
        raise Exception(f"Can't build project with that name: {project_name}")

    # Put project into collections
    collections_set_project_as_collection(root, collections)

    # Process repositories to download
    process_repos(root, collections, config.get("repos", {}))

    # Run the build
    return run_build(
        root=root,
        src_name=src_name,
        args=config.get('args', []),
        collections=collections,
        build_type=build_type,
        release=release,
        target=target,
        build_mode=build_mode,
        capture=capture,
        test_names=test_names,
        keep_executable=keep_executable,
        build_as_folder=build_as_folder,
        single_module=single_module
    )

def build_prepare_args(
    root: Path,
    args: list[str],
    target: str,
    src_name: str,
    collections: dict[str, str],
    release: bool,
    build_mode: str,
    test_names: list[str],
    keep_executable: bool = False,
    build_as_folder=False,
    single_module=False,
) -> list[str]:
    make_folder(root, BUILD_FOLDER)
    build_output = build_get_output_file(root, src_name, build_as_folder)

    # Copy data to not damage
    collections = collections.copy()
    additional_args = args.copy()
    
    extra_linker_flags: list[str] = []

    if release:
        additional_args.append('-o:speed')
    else:
        additional_args.append('-debug')
        if keep_executable: additional_args.append('-keep-executable')

    if single_module:
        additional_args.append("-use-single-module")

    build_append_collection_args(collections, additional_args)

    if len(target) > 0:
        additional_args.append(f'-target:{target}')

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

    # Testing args
    if test_names:
        additional_args.append(f"-define:ODIN_TEST_NAMES={','.join(test_names)}")

    return [*additional_args, f"-out:{build_output}"]

def build_append_collection_args(collections: dict[str, str], args: list[str]):
    for colname, colvalue in collections.items():
        args.append(f"-collection:{colname}={colvalue}")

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
    return RUN([script_value, *args], cwd=root, shell=True, capture=False)

def get_all_files(root: Path, src_name: str, ext = "odin") -> list[Path]:
    arr = glob.glob(f"{src_name}/**.{ext}", recursive=True, root_dir=root)
    return [Path(file).resolve() for file in arr]

def get_host_platform() -> str:
    os_name = platform.system().lower()  # linux, windows, darwin
    machine = platform.machine().lower()
    arch = machine
    if machine == "x86_64":
        arch = "amd64"
    elif machine == "aarch64":
        arch = "arm64"
    return f"{os_name}_{arch}"

def get_test_fails(output: str) -> list[tuple[str, int, str, str]]:
    # Return example:
    #   ("main.odin", 17, "test2", "runtime assertion: ok2")
    fails = []
    clean = MESSAGE_PATTERN_FAIL_TEST_ANSI.sub("", output)
    for match in MESSAGE_PATTERN_FAIL_TEST.finditer(clean):
        file, line, proc, msg = match.groups()
        msg = strip_text(msg, MESSAGE_FAIL_PREFIXES)
        fails.append((file, int(line), proc, msg))
    return fails

def strip_text(message: str, prefixes: list[str]):
    for prefix in prefixes:
        if message.startswith(prefix):
            return message[len(prefix):]
    return message

def src_name_exist(root: Path, src_name: str) -> bool:
    return (root / src_name).is_dir()

def get_repo_package_folder(root: Path):
    repos = root / BUILD_REPOS_FOLDER
    repos.mkdir(parents=True, exist_ok=True)
    return repos

def get_or_download_repo_collection(repo_packages: Path, package_folder_name: str, package: str, force = False):
    package_folder = repo_packages / package_folder_name

    # When force, then remove older
    if force and package_folder.is_dir():
        package_folder.rmdir()

    if not package_folder.is_dir():
        if not repos.download_repo(package, package_folder):
            raise Exception(f"Wasn't able to download package {package}")
    return package_folder.resolve()

def process_repos(root: Path,
                  collections: dict[str, str],
                  repos: dict[str, str],
                  repos_ignore: list[str] | None=None, # repo alias names
                  repos_package_folder: Path | None = None):
    if repos_ignore is None:
        repos_ignore = []
    if repos_package_folder is None:
        repos_package_folder = get_repo_package_folder(root).resolve()

    # Download repositories needed
    if repos:
        collections['repos'] = str(repos_package_folder)
        for repo_alias_name, repo_package in repos.items():
            # Ignore already processed
            if repo_alias_name in repos_ignore:
                continue

            if is_name_banned(repo_alias_name):
                raise Exception(f"Repo name alias for \"{repo_alias_name}\" is not correct")

            # Download repo or get existing
            package_folder = get_or_download_repo_collection(repos_package_folder, repo_alias_name, repo_package)
            repos_ignore.append(repo_alias_name)
            collections[repo_alias_name] = str(package_folder)

            # Try process deeper dependencies
            package_config = read_project_config(package_folder)
            if package_config:
                process_repos(
                    root=package_folder,
                    # TODO: Right now we use same as root collections (Ignoring subpackages)
                    collections=collections,
                    repos=package_config.get('repos', {}),
                    repos_ignore=repos_ignore,
                    repos_package_folder=repos_package_folder
                )

def get_project_name(root: Path) -> str:
    name = read_project_config(root).get('name', '') or root.stem
    if is_name_banned(name):
        raise Exception(f"Invalid project name: {name}")
    return name

def is_name_banned(name: str):
    return name in BANNED_NAMES_FOR_PROJECT

def get_project_src_path(root: Path, src_name: str) -> Path:
    return (root / src_name).resolve()

def collections_resolve_full_path(root: Path, collections: dict[str, str]):
    for name, pathvalue in collections.items():
        collections[name] = str((root / pathvalue).resolve())
        if is_name_banned(name):
            raise Exception(f"Collection cannot have name: \"{name}\". Please, choose different name")

def collections_set_project_as_collection(root: Path, collections: dict[str, str]):
    name = get_project_name(root)
    collections[name] = str(root.resolve())

def is_empty(root: Path):
    return len([f for f in root.iterdir() if f.is_file()]) == 0

def print_args(title: str, args: list[str]):
    build_str = ' \\\n  '.join(args)
    print(f"{HORIZONTAL_LINE} {title} ...\n\n{build_str}\n")

def build_get_output_file(root: Path, src_name: str, as_folder: bool=False):
    src_suffix = get_src_suffix(src_name)
    final_file_name = f"build_{src_suffix}_output" if as_folder else f"build_{src_suffix}"
    return (root / BUILD_FOLDER / final_file_name).resolve()