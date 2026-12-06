
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE_TREES = (
    ".github", "alembic", "alembic_sqlite", "backend", "twenty", "tests", "installer",
    "frontend/app", "frontend/public", "frontend/server", "frontend/tests",
)
SOURCE_FILES = (
    ".env.example", ".gitignore", "README.md", "DEVELOPING.md", "SUBMISSION_CHECKLIST.md", "ARCHITECTURE.md", "submission.md",
    "submission/estimate.md", "submission/cost_report.md", "submission/cost_report.csv", "docs/first-run-setup.png",
    "alembic.ini", "alembic-sqlite.ini", "meter.py", "report.py", "pytest.ini", "requirements.txt",
    "requirements-dev.txt", "start-local.cmd", "start-local.ps1", "frontend/.env.example",
    "frontend/package.json", "frontend/package-lock.json", "frontend/nuxt.config.ts",
    "frontend/playwright.config.ts", "frontend/playwright.installed.config.ts", "frontend/tsconfig.json",
)
GENERATED = {"__pycache__", "node_modules", ".nuxt", ".output", "build", "dist", ".git", ".pytest_cache"}
PRIVATE = re.compile(
    r"(^\.env(?:\.|$)|^credentials.*\.json$|^(settings|preferences)\.json$|^pgpass\.conf$|"
    r"\.(?:sqlite3?|db|pem|key|pfx|log|bak|backup|dump|zip|exe|deb|appimage)(?:$|-))", re.IGNORECASE,
)
CREDENTIAL = re.compile(rb"(?<![A-Za-z0-9])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}|"
                        rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|"
                        rb"gh[pousr]_[A-Za-z0-9]{30,}")


def source_files():
    for name in SOURCE_FILES:
        path = ROOT / name
        if path.is_file():
            yield path
    for name in SOURCE_TREES:
        for path in sorted((ROOT / name).rglob("*")):
            if path.is_file() and not GENERATED.intersection(path.relative_to(ROOT).parts):
                yield path


def private(path: Path) -> bool:
    return path.name != ".env.example" and bool(PRIVATE.search(path.name))


def scan(entries, *, is_bundle: bool = False):
    count = 0
    failures = []
    for path, label in entries:
        count += 1
        runtime_file = is_bundle and label in {
            "TWENTY-Vice.exe", "_internal/certifi/cacert.pem", "_internal/base_library.zip",
        }
        unsafe_link = path.is_symlink() and (
            not is_bundle or not path.resolve().is_relative_to(path.parents[len(Path(label).parts) - 1].resolve())
        )
        if (private(path) and not runtime_file) or unsafe_link:
            failures.append((label, "private filename or symlink"))
            continue
        if is_bundle and set(Path(label).parts).intersection({"tests", "reports", "node_modules", ".env.example"}):
            failures.append((label, "excluded bundle content"))
            continue
        if CREDENTIAL.search(path.read_bytes()):
            failures.append((label, "credential-like content"))
    for label, issue in failures:
        print(f"{issue}: {label}", file=sys.stderr)
    if failures:
        raise SystemExit(1)
    return count


def verify_bundle(root: Path):
    executable = root / ("TWENTY-Vice.exe" if sys.platform == "win32" else "TWENTY-Vice")
    required = [
        executable, root / "_internal/ui/index.html", root / "_internal/ui/art/favicon.svg",
        root / "_internal/ui/setup/index.html", root / "_internal/alembic-sqlite.ini",
    ]
    if any(not path.is_file() for path in required) or not list((root / "_internal/ui/_nuxt").glob("*.woff2")):
        raise SystemExit("Bundled runtime, page, artwork, fonts or migrations are missing.")
    count = scan(((path, path.relative_to(root).as_posix()) for path in root.rglob("*") if path.is_file()), is_bundle=True)
    with ZipFile(root / "_internal/base_library.zip") as archive:
        for member in archive.namelist():
            if private(Path(member)) or CREDENTIAL.search(archive.read(member)):
                raise SystemExit(f"Unexpected file in bundled standard library: {member}")
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(executable))
    for name in archive.toc:
        if private(Path(name)):
            raise SystemExit(f"Private filename in embedded archive: {name}")
        if name.endswith(".pyz"):
            modules = archive.open_embedded_archive(name)
            for module in modules.toc:
                if module == "report" or module.startswith("tests."):
                    raise SystemExit(f"Excluded module in runtime: {module}")
                data = modules.extract(module, raw=True)
                if data and CREDENTIAL.search(data):
                    raise SystemExit(f"Credential-like content in runtime module: {module}")
        elif CREDENTIAL.search(archive.extract(name) or b""):
            raise SystemExit(f"Credential-like content in embedded entry: {name}")
    print(f"Verified bundled executable, static assets, migrations and {count} files.")


def verify_git():
    files = set(path.relative_to(ROOT).as_posix() for path in source_files())
    listing = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT).decode("utf-8")
    count = 0
    for row in filter(None, listing.split("\0")):
        metadata, name = row.split("\t", 1)
        _, oid, _ = metadata.split()
        if name not in files or private(Path(name)):
            raise SystemExit(f"Unexpected tracked path: {name}")
        data = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT)
        if CREDENTIAL.search(data):
            raise SystemExit(f"Credential-like content in staged file: {name}")
        count += 1
    if not count:
        raise SystemExit("Git index is empty.")
    print(f"Verified {count} Git index entries.")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source", action="store_true")
    group.add_argument("--stage", action="store_true")
    group.add_argument("--git", action="store_true")
    group.add_argument("--bundle", type=Path)
    group.add_argument("--hash", type=Path)
    args = parser.parse_args()
    if args.hash:
        with args.hash.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        args.hash.with_suffix(args.hash.suffix + ".sha256").write_text(
            f"{digest}  {args.hash.name}\n", encoding="ascii", newline="\n",
        )
        print(f"SHA256 {args.hash.name}: {digest}")
    elif args.bundle:
        verify_bundle(args.bundle)
    elif args.git:
        verify_git()
    else:
        entries = [(path, path.relative_to(ROOT).as_posix()) for path in source_files()]
        print(f"Verified {scan(entries)} allowlisted source files.")
        if args.stage:
            subprocess.run(
                ["git", "--literal-pathspecs", "add", "--", *[name for _, name in entries]],
                check=True, cwd=ROOT,
            )
            verify_git()


if __name__ == "__main__":
    main()
