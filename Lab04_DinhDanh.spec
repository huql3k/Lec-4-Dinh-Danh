# -*- mode: python ; coding: utf-8 -*-
"""
Size-optimized PyInstaller spec for Lab 04: Naming (Định danh) with Frontend UI.
Bundles frontend/ HTML+CSS+JS+SVG assets and Python's lightweight http.server
while excluding all heavy third-party packages and unused stdlib/DLLs.
Produces a compact standalone Windows executable: dist/Lab04_DinhDanh.exe
"""

EXCLUDES = [
    # Heavy third-party packages installed in the global environment
    "PySide6",
    "shiboken6",
    "PIL",
    "lxml",
    "pptx",
    "xlsxwriter",
    "setuptools",
    "pkg_resources",
    "pip",
    "wheel",
    "packaging",
    "win32ctypes",
    # Unused heavy stdlib packages
    "tkinter",
    "_tkinter",
    "unittest",
    "pydoc",
    "pydoc_data",
    "doctest",
    "pdb",
    "bdb",
    "xml",
    "sqlite3",
    "_sqlite3",
    "ssl",
    "_ssl",
    "hashlib",
    "_hashlib",
    "hmac",
    "secrets",
    "bz2",
    "_bz2",
    "lzma",
    "_lzma",
    "tarfile",
    "zipfile",
    "gzip",
    "multiprocessing",
    "concurrent",
    "asyncio",
    "ctypes",
    "_ctypes",
    "decimal",
    "_decimal",
    "fractions",
    "statistics",
    "logging",
    "ftplib",
    "smtplib",
    "imaplib",
    "poplib",
    "xmlrpc",
    "venv",
    "ensurepip",
    "curses",
    "pickle",
    "shelve",
    "dbm",
    "csv",
    "configparser",
    "difflib",
    "argparse",
    "_colorize",
    "gettext",
    "dataclasses",
    "inspect",
    "dis",
    "ast",
    "tokenize",
    "token",
    "unicodedata",
    "stringprep",
    "pprint",
    "tracemalloc",
    "cProfile",
    "profile",
    "timeit",
    "webbrowser",
    "zoneinfo",
    "compression",
    "_zstd",
]

# Binary DLL/PYD prefixes excluded for minimal footprint
EXCLUDE_BINARY_PREFIXES = (
    "libcrypto",
    "libssl",
    "libffi",
    "liblzma",
    "sqlite3",
    "_hashlib",
    "_ssl",
    "_bz2",
    "_lzma",
    "_decimal",
    "_ctypes",
    "_sqlite3",
    "pyexpat",
    "unicodedata",
    "_elementtree",
    "_overlapped",
    "_multiprocessing",
    "_wmi",
    "_zstd",
    "tcl",
    "tk",
)

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[("frontend", "frontend")],
    hiddenimports=["web_app"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=2,
)

# Filter out any residual excluded binary DLLs/PYDs
a.binaries = [
    b for b in a.binaries
    if not b[0].lower().startswith(EXCLUDE_BINARY_PREFIXES)
]

# Keep only essential text encodings for Vietnamese UTF-8 & Windows consoles
KEEP_ENCODINGS = {
    "encodings",
    "encodings.aliases",
    "encodings.ascii",
    "encodings.utf_8",
    "encodings.utf_8_sig",
    "encodings.utf_16",
    "encodings.utf_16_le",
    "encodings.utf_16_be",
    "encodings.latin_1",
    "encodings.cp1252",
    "encodings.cp1258",
    "encodings.cp437",
    "encodings.cp65001",
    "encodings.mbcs",
    "encodings.oem",
    "encodings.raw_unicode_escape",
    "encodings.unicode_escape",
    "encodings.charmap",
    "encodings.idna",
}

a.pure = [
    m for m in a.pure
    if not (m[0].startswith("encodings.") and m[0] not in KEEP_ENCODINGS)
]

print("[SPEC] Bundled binaries:", [(b[0], b[1]) for b in a.binaries])

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Lab04_DinhDanh",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
