from urllib.parse import quote

import tempfile
import zipfile
from pathlib import Path

import requests

from odinx import str_util

def download_repo(package: str, target: Path) -> bool:
    zip_url = _get_zip_url(package)
    if zip_url is None:
        return False
    _download_and_unpack(zip_url, target)
    return True

def _get_zip_url(package: str) -> str | None:
    package = str_util.strip_repo_package_name(package)
    name, _, ref = package.partition("@")
    api = f"https://api.github.com/repos/{quote(name)}"
    base = f"https://github.com/{name}/archive/refs"

    try:
        response = requests.get(api, timeout=10)
        if not response.ok:
            return None

        if not ref:
            return f"{base}/heads/{quote(response.json()['default_branch'])}.zip"

        for kind in ("tags", "heads"):
            response = requests.get(f"{api}/git/ref/{kind}/{quote(ref)}", timeout=10)
            if response.ok:
                return f"{base}/{kind}/{quote(ref)}.zip"
    except requests.RequestException:
        return None
    return None

def _download_and_unpack(url: str, target: Path) -> Path | None:
    with tempfile.TemporaryFile() as tmp:
        with requests.get(url, stream=True, timeout=30) as response:
            if not response.ok:
                return None
            for chunk in response.iter_content(chunk_size=64 * 1024):
                tmp.write(chunk)

        with zipfile.ZipFile(tmp) as archive:
            members = archive.infolist()
            if not members:
                raise Exception("Zip is empty")

            for member in members:
                # "package-3.0.0/src/app.py" -> "src/app.py"
                member.filename = member.filename.partition("/")[2]
                if member.filename:
                    archive.extract(member, target)

    return target