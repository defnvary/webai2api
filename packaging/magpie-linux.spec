# -*- mode: python ; coding: utf-8 -*-
"""Linux x64 Magpie sidecar (no desktop assets, no tray)."""
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_dynamic_libs, get_package_paths

ROOT = Path(SPECPATH).resolve().parent

# Bundle the Python GI bindings for this interpreter, but use the host's GTK,
# WebKit libraries, typelibs and WebKit subprocesses as one matched system stack.
_, gi_path = get_package_paths('gi')
gi_path = Path(gi_path)
datas = [(str(p), str(Path('gi') / p.parent.relative_to(gi_path)))
         for p in gi_path.rglob('*') if p.is_file() and p.suffix in ('.py', '.so')]
datas += collect_data_files('webview') + collect_data_files('deepseek_pow')
binaries = []
hiddenimports = [
    'uvicorn.logging', 'uvicorn.loops.auto', 'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets.auto', 'uvicorn.lifespan.on',
    'webview.platforms.gtk', 'socks', 'sockshandler',
]
for package in ('wasmtime', 'curl_cffi'):
    data, libs, modules = collect_all(package)
    datas += data
    binaries += libs
    hiddenimports += modules
# ctypes loads _libwasmtime.so; PyInstaller's default library glob is lib*.so.
binaries += collect_dynamic_libs('wasmtime', search_patterns=['_libwasmtime.so'])

analysis = Analysis(
    [str(ROOT / 'webai2api/magpie_sidecar.py')], pathex=[str(ROOT)],
    binaries=binaries, datas=datas, hiddenimports=hiddenimports,
    excludes=['gi', 'pystray', 'tkinter', 'clr_loader', 'pythonnet', 'webview.platforms.qt',
              'webview.platforms.cocoa', 'webview.platforms.winforms', 'PIL', 'numpy'],
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True,
          name='webai2api', console=True, upx=False)
coll = COLLECT(exe, analysis.binaries, analysis.datas, name='webai2api', upx=False)
