import copy
import json
import os
from pathlib import Path
import typing

PROJECT_CONFIG = "odinproject.json"

GITIGNORE = """\
.vscode
build
"""

PROJECT_JSON = {
    "name": "$NAME$",
    "collections": {},
    "args": []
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
    write_json(root, PROJECT_CONFIG, PROJECT_JSON)
    make_folder(root, "src")
    write_file(root, "src/main.odin", MAIN_ODIN_FILE)
    write_file(root, '.gitignore', GITIGNORE)

def generate_ols(root: Path):
    config = read_project_config(root)

    ols = copy.deepcopy(OLS_JSON)
    ols_collections = typing.cast(list[dict], ols.setdefault('collections', []))
    for colname, colvalue in config.get('collections', {}).items():
        ols_collections.append({"name": colname, "path": colvalue})

    write_json(root, OLS_NAME, ols)