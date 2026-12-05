"""Build native player installers on the target OS; only verified builds should be published."""
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"
BUNDLE = OUT / "player-bundle"
WIN = os.name == "nt"


def run(args, **kwargs):
    subprocess.run([str(x) for x in args], check=True, **kwargs)


def output(args):
    return subprocess.check_output([str(x) for x in args], text=True).strip()


def main():
    if BUNDLE.exists():
        shutil.rmtree(BUNDLE)
    BUNDLE.mkdir(parents=True)
    app = BUNDLE / "app"
    app.mkdir()
    runtime = BUNDLE / "runtime"
    runtime.mkdir()
    (BUNDLE / "vendor").mkdir()

    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("Install uv on the build machine")

    run([uv, "python", "install", "3.11"])
    source_python = Path(output([uv, "python", "find", "--managed-python", "3.11"]))
    prefix = Path(output([source_python, "-c", "import sys;print(sys.base_prefix)"]))
    shutil.copytree(prefix, runtime / "python", symlinks=False)
    py = runtime / "python" / ("python.exe" if WIN else "bin/python3.11")
    run([py, "-c", "import sqlite3,ssl,tkinter;print('Bundled Python imports OK')"])

    for name in ["shared", "gateway", "mystery", "kitchen", "quiz"]:
        shutil.copytree(
            ROOT / name,
            app / name,
            ignore=shutil.ignore_patterns(
                ".venv", "__pycache__", "*.db", "*.db-*", "*.sqlite*", "*.bak"
            ),
        )
        if name != "shared":
            run([
                uv, "pip", "install", "--python", source_python,
                "--target", BUNDLE / "vendor" / name,
                "-r", ROOT / name / "requirements.txt",
            ])

    node = Path(output(["node", "-p", "process.execPath"]))
    shutil.copy2(node, runtime / ("node.exe" if WIN else "node"))
    npm = shutil.which("npm.cmd" if WIN else "npm")
    run([npm, "ci", "--ignore-scripts"], cwd=ROOT / "frontend")
    run([node, "node_modules/@nuxt/cli/bin/nuxi.mjs", "build"], cwd=ROOT / "frontend")
    shutil.copytree(ROOT / "frontend/.output", app / "frontend/.output")
    shutil.copy2(ROOT / "installer/launcher.py", BUNDLE / "launcher.py")
    shutil.copy2(ROOT / "README.md", BUNDLE / "README.md")

    # pip --target does not execute pywin32.pth. Recreate the portable pywin32
    # bootstrap at interpreter startup so pywintypes and its dependent DLL load.
    if WIN:
        (app / "sitecustomize.py").write_text(
            """import os
import sys

if os.name == "nt":
    for base in tuple(sys.path):
        system32 = os.path.join(base, "pywin32_system32")
        if os.path.isdir(system32):
            if hasattr(os, "add_dll_directory"):
                _PYWIN32_DLL_HANDLE = os.add_dll_directory(system32)
            for relative in ("win32", "win32/lib", "Pythonwin"):
                path = os.path.join(base, relative)
                if os.path.isdir(path) and path not in sys.path:
                    sys.path.insert(0, path)
            break
""",
            encoding="utf-8",
        )

        # Verify the relocated pywin32 package before starting all services.
        smoke_env = os.environ.copy()
        smoke_env["PYTHONPATH"] = os.pathsep.join([
            str(app),
            str(BUNDLE / "vendor" / "kitchen"),
        ])
        run([
            py, "-c",
            "import pywintypes; print('Bundled pywin32 imports OK')",
        ], env=smoke_env)

    # Test the copied/relocated runtimes before creating any installer.
    # This smoke test is offline and makes no paid model calls.
    run([py, BUNDLE / "launcher.py", "--smoke"])

    if WIN:
        exe = (
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
            / "Inno Setup 6/ISCC.exe"
        )
        if not exe.exists():
            exe = shutil.which("ISCC.exe")
        if not exe:
            raise RuntimeError("Install Inno Setup on the build machine")

        python_gui = (
            "pythonw.exe" if (runtime / "python/pythonw.exe").exists()
            else "python.exe"
        )
        iss_lines = [
            "[Setup]",
            "AppId=SHRDC.AIArcade",
            "AppName=AI Arcade",
            "AppVersion=1.0",
            r"DefaultDirName={localappdata}\Programs\AI Arcade",
            "PrivilegesRequired=lowest",
            "ArchitecturesAllowed=x64compatible",
            "Compression=lzma2",
            "SolidCompression=yes",
            f"OutputDir={OUT}",
            "OutputBaseFilename=AI-Arcade-Windows-x64",
            "[Files]",
            f'Source: "{BUNDLE}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs',
            "[Icons]",
            'Name: "{userprograms}\\AI Arcade"; '
            f'Filename: "{{app}}\\runtime\\python\\{python_gui}"; '
            'Parameters: """{app}\\launcher.py"""; WorkingDir: "{app}"',
        ]
        iss = OUT / "player.iss"
        iss.write_text("\n".join(iss_lines) + "\n", encoding="utf-8")
        run([exe, iss])
    else:
        deb = OUT / "deb-root"
        shutil.rmtree(deb, ignore_errors=True)
        (deb / "opt").mkdir(parents=True)
        shutil.move(str(BUNDLE), str(deb / "opt/ai-arcade"))
        (deb / "DEBIAN").mkdir()
        (deb / "DEBIAN/control").write_text(
            "Package: ai-arcade\n"
            "Version: 1.0.0\n"
            "Architecture: amd64\n"
            "Maintainer: AI Arcade Project\n"
            "Description: Local pixel art AI Arcade player\n"
            "Depends: libc6, libstdc++6, libx11-6, libxext6, libxrender1, "
            "libfontconfig1, libfreetype6, libxcb1\n"
        )
        desktop = deb / "usr/share/applications"
        desktop.mkdir(parents=True)
        (desktop / "ai-arcade.desktop").write_text(
            "[Desktop Entry]\n"
            "Name=AI Arcade\n"
            "Type=Application\n"
            "Exec=/opt/ai-arcade/runtime/python/bin/python3.11 "
            "/opt/ai-arcade/launcher.py\n"
            "Terminal=false\n"
            "Categories=Game;\n"
        )
        run([
            "dpkg-deb", "--build", "--root-owner-group",
            deb, OUT / "AI-Arcade-Linux-amd64.deb",
        ])

    print(
        "Installer build complete; verify GUI installation on a clean "
        "target machine before release."
    )


if __name__ == "__main__":
    main()
