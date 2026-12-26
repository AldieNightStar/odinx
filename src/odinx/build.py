from pathlib import Path

from odinx import project
from odinx.cmd import RUN

# TODO change
BUILD_FOLDER = "build"
BUILD_OUTPUT = f"{BUILD_FOLDER}/application"


def run_build(root: Path, src_name: str, args: list[str], collections: dict[str, str]={}, release=False, type="build") -> tuple[int, str, str]:
    build_output = (root / BUILD_OUTPUT).resolve()
    project.make_folder(root, BUILD_FOLDER)

    additional_args = [*args]
    if release:
        additional_args.append('-o:speed')
    for colname, colvalue in collections.items():
        additional_args.append(f"-collection:{colname}={colvalue}")
    
    return RUN(['odin', type, '.', *additional_args, f"-out:{build_output}"], cwd=root / src_name)

def run_configured_build(root: Path, src_name: str, release=False, type="build") -> tuple[int, str, str]:
    config = project.read_project_config(root)
    return run_build(
        root=root,
        src_name=src_name,
        args=config.get('args', []),
        collections=config.get("collections", {}),
        type=type,
        release=release
    )