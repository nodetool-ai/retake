"""Native audio, MIDI and folder picker tests. Run with python3 tests/native.py."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "tests" / "native"


def run(*args, **kw):
    return subprocess.run(args, cwd=ROOT, timeout=120, check=True, **kw)


def zenity(cmd, env, select):
    # This subprocess runs on its own Xvfb display. Target only the named window.
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env=env) as proc:
        try:
            window = subprocess.check_output(["xdotool", "search", "--sync", "--onlyvisible",
                                              "--name", "^Export Song$"], timeout=25).splitlines()[0]
            run("xdotool", "windowfocus", "--sync", window.decode())
            time.sleep(0.3)
            if select:
                # GTK resolves ~/ to the temporary Unicode path without requiring
                # a particular keyboard layout for its accented characters.
                run("xdotool", "key", "ctrl+l")
                time.sleep(0.3)
                run("xdotool", "type", "--delay", "1", "~/")
                time.sleep(0.5)
                run("xdotool", "key", "Return")
            else:
                run("xdotool", "key", "Escape")
            result = proc.communicate(timeout=15)[0].rstrip("\n")
            expected = env["HOME"] if select else "cancelled"
            if proc.returncode or result != expected:
                raise AssertionError(f"Zenity returned {result!r}, expected {expected!r}")
        finally:
            if proc.poll() is None:
                proc.kill()


def linux_picker(work):
    cmd = [ROOT / "build" / "retake-app", "--probe-picker"]
    # Xvfb replaces DISPLAY but can inherit a live Wayland session. Keep
    # both Zenity and the kdialog fallback on the private X server.
    env = dict(os.environ, GDK_BACKEND="x11", QT_QPA_PLATFORM="xcb", XDG_SESSION_TYPE="x11",
               GSETTINGS_BACKEND="memory", HOME=str(work), LC_ALL="C.UTF-8")
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("WAYLAND_SOCKET", None)
    # Keep GTK from autocompleting a unique child of an otherwise empty home.
    (work / "Archive").mkdir()
    (work / "Mix 07").mkdir()
    zenity(cmd, env, False)
    zenity(cmd, env, True)
    # Feed the exact selected path back through both desktop process adapters.
    for name in ("zenity", "kdialog"):
        tool = work / name
        tool.write_text('#!/bin/sh\nprintf "%s\\n" "$HOME"\n', encoding="utf-8")
        tool.chmod(0o755)
        answer = run(*cmd, stdout=subprocess.PIPE, encoding="utf-8", env=dict(env, PATH=str(work)))
        if answer.stdout.rstrip("\n") != str(work):
            raise AssertionError(name + " lost the folder path")
        tool.unlink()
    print("ok   native Zenity cancellation, selection and both Linux folder adapters")


def main():
    if sys.argv[1:] == ["--xvfb"]:
        if os.environ.get("RETAKE_XVFB") != "1":
            raise SystemExit("Run tests/native.py without arguments to start a private Xvfb display.")
        with tempfile.TemporaryDirectory(prefix="Mélodie mixes ") as folder:
            linux_picker(Path(folder).resolve())
        return
    mac = sys.platform == "darwin"
    win = os.name == "nt"
    # Native modal dialogs need a dedicated desktop, including on self-hosted CI.
    hosted = os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
    cc = shutil.which("clang") or shutil.which("clang-19") or shutil.which("cc")
    if not cc:
        raise RuntimeError("no C compiler found")
    with tempfile.TemporaryDirectory(prefix="Mélodie mixes ") as folder:
        work = Path(folder).resolve()
        audio = work / ("audio.exe" if win else "audio")
        run(cc, "-std=c11", NATIVE / "audio.c", "-o", audio)
        run(audio)
        backend = work / ("backend.exe" if win else "backend")
        if mac:
            libs = ["-framework", "CoreAudio", "-framework", "AudioToolbox", "-framework", "CoreFoundation"]
        elif win:
            libs = ["-lole32", "-luuid", "-luser32", "-ladvapi32", "-lwinmm"]
        else:
            libs = ["-lm", "-pthread", "-ldl"]
        run(cc, "-O2", "-std=c11", NATIVE / "backend.c", *libs, "-o", backend)
        run(backend)
        midi = work / ("midi.exe" if win else "midi")
        libs = ["-framework", "CoreMIDI", "-framework", "CoreFoundation"] if mac else ["-lwinmm"] if win else []
        run(cc, "-std=c11", NATIVE / "midi.c", *libs, "-o", midi)
        run(midi)
        if mac:
            flags = ["-DRETAKE_ISOLATED_DESKTOP"] if hosted else []
            run(cc, "-fblocks", *flags, NATIVE / "picker_mac.m", "-framework", "AppKit",
                "-framework", "AVFoundation", "-framework", "UniformTypeIdentifiers", "-o", work / "picker")
            run(work / "picker", work)
        elif win:
            if not hosted:
                print("skip Windows folder dialog requires an isolated hosted desktop")
                return
            run(cc, "-DUNICODE", "-D_UNICODE", "-DRETAKE_ISOLATED_DESKTOP", NATIVE / "picker_win.c", "-luser32", "-lole32", "-luuid",
                "-o", work / "picker.exe")
            run(work / "picker.exe")
        else:
            run("xvfb-run", "-a", "dbus-run-session", "--", sys.executable, Path(__file__).resolve(), "--xvfb",
                env=dict(os.environ, RETAKE_XVFB="1"))


if __name__ == "__main__":
    main()
