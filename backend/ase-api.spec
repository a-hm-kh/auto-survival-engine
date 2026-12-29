from PyInstaller.utils.hooks import collect_submodules

hiddenimports = collect_submodules("uvicorn") + collect_submodules("fastapi")
a = Analysis(["app/__main__.py"], pathex=["."], binaries=[], datas=[], hiddenimports=hiddenimports,
             hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="ase-api", debug=False,
          bootloader_ignore_signals=False, strip=False, upx=False, console=False)
