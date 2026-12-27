import io
from pathlib import Path

from odinx.cmd import RUN
from odinx.project import get_all_files

GEN_LINE_PREFIXES = ["//+", "// +"]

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
        print(f">>> {file.relative_to(root)}:{line_id} ==> {line}")
        code, stdout, stderr = RUN([line], file.parent, shell=True, env={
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
