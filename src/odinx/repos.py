from urllib.parse import quote

import tempfile
import zipfile
from pathlib import Path

import requests

from odinx import str_util

GITHUB_SITE = "github.com"
GITHUB_SITE_SUFFIX = ".com/"

def download_repo(package: str, target: Path) -> bool:
    if _is_web_zip(package):
        return _download_and_unpack(package, target) is not None
    elif _is_github_repo(package):
        zip_url = _get_zip_url_github(package)
        if zip_url is None:
            return False
        return _download_and_unpack(zip_url, target) is not None
    else:
        raise Exception(f"This repo package \"{package}\" is not supported")

def _get_zip_url_github(package: str) -> str | None:
    package = str_util.remove_prefix_indexed(package, GITHUB_SITE_SUFFIX)
    name, _, ref = package.partition("@")
    api = f"https://api.{GITHUB_SITE}/repos/{quote(name)}"
    base = f"https://{GITHUB_SITE}/{name}/archive/refs"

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
                return None

            prefix = _zip_get_members_prefix(members)

            for member in members:
                # "package-3.0.0/src/app.py" -> "src/app.py"
                member.filename = member.filename.removeprefix(prefix)
                if member.filename:
                    archive.extract(member, target)

    return target


def _zip_get_members_prefix(members: list[zipfile.ZipInfo]) -> str:
    """Return "folder/" if everything is inside that one folder, else ""."""
    first = members[0].filename.partition("/")[0] + "/"
    if all(member.filename.startswith(first) for member in members):
        return first
    return ""

def _is_web_zip(package: str) -> bool:
    return package.startswith("http") and "//" in package[0:8] and package.endswith(".zip")

def _is_github_repo(package: str) -> bool:
    return GITHUB_SITE in package