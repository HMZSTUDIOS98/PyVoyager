import argparse
import json
import re
import sys
import webbrowser
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PyQt6.QtCore import QSettings

from .runtime import APP_VERSION


def normalize_repository(value):
    repository = value.strip()
    repository = re.sub(r"^https?://github\.com/", "", repository, flags=re.IGNORECASE)
    repository = repository.removesuffix(".git").strip("/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Depo adresi owner/repository biçiminde olmalı.")
    return repository


def _parse_semver(value):
    match = re.fullmatch(
        r"v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
        r"(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?",
        value.strip(),
    )
    if not match:
        return None
    major, minor, patch, prerelease = match.groups()
    parts = tuple(prerelease.split(".")) if prerelease else ()
    return (int(major), int(minor), int(patch)), parts


def is_newer_version(latest, current):
    latest_version = _parse_semver(latest)
    current_version = _parse_semver(current)
    if latest_version is None or current_version is None:
        return None

    latest_core, latest_pre = latest_version
    current_core, current_pre = current_version
    if latest_core != current_core:
        return latest_core > current_core
    if not latest_pre:
        return bool(current_pre)
    if not current_pre:
        return False

    for latest_part, current_part in zip(latest_pre, current_pre):
        if latest_part == current_part:
            continue
        latest_numeric = latest_part.isdigit()
        current_numeric = current_part.isdigit()
        if latest_numeric and current_numeric:
            return int(latest_part) > int(current_part)
        if latest_numeric != current_numeric:
            return latest_numeric
        return latest_part > current_part
    return len(latest_pre) > len(current_pre)


def fetch_latest_release(repository):
    request = Request(
        f"https://api.github.com/repos/{repository}/releases/latest",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"PyVoyager/{APP_VERSION}",
        },
    )
    with urlopen(request, timeout=10) as response:
        release = json.load(response)
    tag = release.get("tag_name", "").strip()
    release_url = release.get("html_url", "").strip()
    if not tag or not release_url:
        raise ValueError("GitHub yanıtında yayın etiketi veya sayfa adresi yok.")
    return tag, release_url


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="PyVoyager için GitHub'daki son sürümü denetle."
    )
    parser.add_argument(
        "repository",
        nargs="?",
        help="GitHub deposu (owner/repository); belirtilmezse Ayarlar'daki değer kullanılır.",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Yayının GitHub sayfasını varsayılan tarayıcıda aç.",
    )
    args = parser.parse_args(argv)

    repository_value = args.repository or QSettings(
        "PyVoyager", "PyVoyager"
    ).value("github_repository", "", type=str)
    try:
        repository = normalize_repository(repository_value)
    except ValueError as error:
        print(f"Hata: {error}", file=sys.stderr)
        print("Örnek: python -m pyvoyager.core.updater kullanici/PyVoyager", file=sys.stderr)
        return 2

    try:
        latest, release_url = fetch_latest_release(repository)
    except HTTPError as error:
        if error.code == 404:
            print("Bu depoda yayınlanmış bir GitHub Release bulunamadı.", file=sys.stderr)
        else:
            print(f"GitHub isteği başarısız: HTTP {error.code}", file=sys.stderr)
        return 1
    except (URLError, TimeoutError, ValueError) as error:
        print(f"Güncelleme denetlenemedi: {error}", file=sys.stderr)
        return 1

    comparison = is_newer_version(latest, APP_VERSION)
    if comparison is True:
        print(f"Yeni sürüm bulundu: {latest} (kurulu: {APP_VERSION})")
    elif comparison is False:
        print(f"Güncelsin: {APP_VERSION}")
    else:
        print(f"Son GitHub yayını: {latest} (kurulu: {APP_VERSION})")
    print(f"Yayın sayfası: {release_url}")
    if args.open:
        webbrowser.open(release_url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
