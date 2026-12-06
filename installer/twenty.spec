
from pathlib import Path
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH).parent.resolve()
frontend = Path(os.environ.get("VICE_STATIC_DIR", root / "frontend" / ".output" / "public")).resolve()
if not (frontend / "index.html").is_file():
    raise SystemExit("Run npm --prefix frontend run generate first.")

datas = [(str(frontend), "ui"), (str(root / "alembic-sqlite.ini"), ".")]
datas += [
    (str(source), str(source.parent.relative_to(root)))
    for source in sorted((root / "alembic_sqlite").rglob("*.py"))
]
for package in ("langgraph", "langgraph-checkpoint", "langgraph-prebuilt", "langchain", "langchain-core", "langchain-openai", "langsmith"):
    datas += copy_metadata(package)
datas += collect_data_files("certifi")
analysis = Analysis(
    [str(root / "installer" / "launcher.py")], pathex=[str(root)],
    datas=datas,
    hiddenimports=[
        "sqlalchemy.dialects.sqlite.pysqlite", "uvicorn.loops.asyncio", "uvicorn.protocols.http.h11_impl",
        "uvicorn.lifespan.on", "tiktoken_ext.openai_public", "tiktoken_ext",
        "_argon2_cffi_bindings._ffi",
    ],
    excludes=["pytest", "unittest", "psycopg", "psycopg_binary", "tkinter.test"],
)
if sys.platform == "win32":
    environment_bin = Path(sys.prefix) / "Library" / "bin"
    if environment_bin.is_dir():
        analysis.binaries = [
            (name, str(environment_bin / name), kind)
            if name.lower().endswith(".dll") and (environment_bin / name).is_file()
            else (name, source, kind)
            for name, source, kind in analysis.binaries
        ]
elif sys.platform.startswith("linux"):
    runtime_lib = Path(sys.base_prefix) / "lib"
    tk_libraries = {"libtcl8.6.so", "libtk8.6.so"}
    if all((runtime_lib / name).is_file() for name in tk_libraries):
        analysis.binaries = [
            (name, str(runtime_lib / name), kind) if name in tk_libraries else (name, source, kind)
            for name, source, kind in analysis.binaries
        ]
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz, analysis.scripts, [], exclude_binaries=True, name="TWENTY-Vice",
    console=sys.platform != "win32", upx=False,
)
coll = COLLECT(exe, analysis.binaries, analysis.datas, name="TWENTY-Vice", upx=False)
