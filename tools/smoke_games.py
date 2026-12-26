#!/usr/bin/env python3
"""Real-game RPGrimoire smoke tests.

Does not prove image, sound, controls, or gameplay.
Checks detection, launch plan, startup, survival for a few seconds,
exit code, absence of immediate crash, and video preservation.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RPGRIMOIRE = ROOT / "rpgrimoire"
HOME = Path.home()
STATE_LOG = HOME / ".local/state/rpgrimoire/rpgrimoire.log"

CASES = [
    {
        "name": "HC_EP1_Wine",
        "path": HOME / "Games/RPG/HC_EP1",
        "runner": "wine",
    },
    {
        "name": "Dearest_Lucy_MV",
        "path": HOME / "Games/RPG/Dearest Lucy v1.1",
        "runner": "nwjs_mv",
    },
    {
        "name": "Mukbang_Idol_MZ",
        "path": HOME / "Games/RPG/Mukbang_Idol_WIN_1.0.1",
        "runner": "nwjs",
    },
    {
        "name": "Burial_Wine",
        "path": HOME / "Games/RPG/Burial/data",
        "runner": "wine",
    },
    {
        "name": "Burial_EasyRPG",
        "path": HOME / "Games/RPG/Burial/data",
        "runner": "easyrpg",
    },
]


def run_capture(argv, timeout=30, cwd=ROOT):
    try:
        p = subprocess.run(
            [str(x) for x in argv],
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
        return p.returncode, p.stdout
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return 124, out + "\n[collection timed out]\n"
    except OSError as exc:
        return 127, f"{type(exc).__name__}: {exc}\n"


def version(command):
    exe = shutil.which(command)
    if not exe:
        return "MISSING"

    # ffmpeg/ffprobe use -version. Most other tools use --version.
    candidates = (
        ([exe, "-version"], [exe, "--version"])
        if command in ("ffmpeg", "ffprobe")
        else ([exe, "--version"], [exe, "-version"])
    )

    fallback = ""
    for args in candidates:
        code, out = run_capture(args, timeout=8)
        text = out.strip()
        if text and code == 0:
            return f"{exe}: {text.splitlines()[0]}"
        if text and not fallback:
            fallback = f"{text.splitlines()[0]} (code {code})"

    if fallback:
        return f"{exe}: version not confirmed: {fallback}"
    return f"{exe}: version not reported"


def capture_screen(destination):
    """Captures only the active Hyprland window.

    The user must keep the game window focused when the capture is taken.
    Does not use full-screen capture as fallback because it produces a
    useless image on setups with multiple monitors/workspaces.
    """
    destination = Path(destination)

    hyprctl = shutil.which("hyprctl")
    grim = shutil.which("grim")

    if not hyprctl:
        return "FAILED: hyprctl missing"
    if not grim:
        return "FAILED: grim missing"

    code, out = run_capture(
        [hyprctl, "-j", "activewindow"],
        timeout=8,
        cwd=ROOT,
    )
    if code != 0:
        return f"FAILED: hyprctl activewindow exited with code {code}: {out!r}"

    try:
        window = json.loads(out)
    except json.JSONDecodeError as exc:
        return f"FAILED: invalid JSON from hyprctl: {exc}"

    position = window.get("at")
    size = window.get("size")

    if (
        not isinstance(position, list)
        or len(position) != 2
        or not isinstance(size, list)
        or len(size) != 2
    ):
        return (
            "FAILED: active window has invalid geometry: "
            f"{window!r}"
        )

    try:
        x, y = int(position[0]), int(position[1])
        width, height = int(size[0]), int(size[1])
    except (TypeError, ValueError) as exc:
        return f"FAILED: invalid geometry: {exc}"

    if width < 2 or height < 2:
        return f"FAILED: invalid size {width}x{height}"

    geometry = f"{x},{y} {width}x{height}"

    code, grim_out = run_capture(
        [grim, "-g", geometry, destination],
        timeout=15,
        cwd=ROOT,
    )

    if code != 0 or not destination.is_file():
        return (
            f"FAILED: grim exited with code {code}; "
            f"geometry={geometry}; output={grim_out!r}"
        )

    metadata = {
        "address": window.get("address"),
        "pid": window.get("pid"),
        "class": window.get("class"),
        "initialClass": window.get("initialClass"),
        "title": window.get("title"),
        "initialTitle": window.get("initialTitle"),
        "workspace": window.get("workspace"),
        "position": [x, y],
        "size": [width, height],
        "fullscreen": window.get("fullscreen"),
        "floating": window.get("floating"),
        "xwayland": window.get("xwayland"),
        "geometry": geometry,
    }

    metadata_path = destination.with_suffix(".window.json")
    metadata_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    title = window.get("title") or "(untitled)"
    window_class = window.get("class") or "(no class)"

    return (
        f"OK: active window {title!r}, class {window_class!r}, "
        f"{width}x{height} at {x},{y}; image={destination}; "
        f"metadata={metadata_path}"
    )


def hash_movies(root):
    result = {}
    if not root.is_dir():
        return result

    for folder in root.rglob("*"):
        if not folder.is_dir() or folder.name.lower() not in ("movie", "movies"):
            continue
        for path in sorted(folder.iterdir()):
            if not path.is_file():
                continue
            try:
                h = hashlib.sha256()
                with path.open("rb") as fh:
                    while True:
                        chunk = fh.read(1024 * 1024)
                        if not chunk:
                            break
                        h.update(chunk)
                result[str(path)] = {
                    "sha256": h.hexdigest(),
                    "size": path.stat().st_size,
                }
            except OSError as exc:
                result[str(path)] = {"error": str(exc)}
    return result


def log_delta(offset):
    if not STATE_LOG.exists():
        return ""
    try:
        with STATE_LOG.open("r", encoding="utf-8", errors="replace") as fh:
            fh.seek(offset)
            return fh.read()
    except OSError as exc:
        return f"[could not read log: {exc}]\n"


def smoke(case, seconds, output_dir):
    name = case["name"]
    game = case["path"]
    runner = case["runner"]
    report = []
    report.append(f"TEST: {name}")
    report.append(f"Game: {game}")
    report.append(f"Requested runner: {runner}")

    if not game.is_dir():
        report.append("RESULT: NOT RUN, folder missing")
        return "\n".join(report) + "\n"

    detect_code, detect_out = run_capture(
        [RPGRIMOIRE, "detect", game], timeout=20
    )
    report.append(f"\n--- DETECT, code {detect_code} ---")
    report.append(detect_out.rstrip())

    dry_code, dry_out = run_capture(
        [RPGRIMOIRE, "run", game, "--runner", runner, "--dry-run"],
        timeout=20,
    )
    report.append(f"\n--- DRY-RUN, code {dry_code} ---")
    report.append(dry_out.rstrip())

    before = hash_movies(game)
    log_offset = STATE_LOG.stat().st_size if STATE_LOG.exists() else 0

    command = [
        str(RPGRIMOIRE), "run", str(game), "--runner", runner
    ]
    raw_log = output_dir / f"{name}.terminal.log"

    started = time.monotonic()
    with raw_log.open("w", encoding="utf-8") as fh:
        try:
            proc = subprocess.Popen(
                command,
                cwd=ROOT,
                text=True,
                stdout=fh,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as exc:
            report.append(f"\nRESULT: DID NOT START: {exc}")
            return "\n".join(report) + "\n"

        early_exit = None
        deadline = started + seconds

        screenshot = output_dir / f"{name}.png"
        screenshot_result = "not executed"
        capture_at = started + min(6.0, max(1.5, seconds / 2))
        captured = False

        while time.monotonic() < deadline:
            code = proc.poll()
            if code is not None:
                early_exit = code
                break

            if not captured and time.monotonic() >= capture_at:
                screenshot_result = capture_screen(screenshot)
                captured = True

            time.sleep(0.25)

        elapsed = time.monotonic() - started

        if early_exit is None:
            status = (
                f"SURVIVED {elapsed:.1f}s without exiting or aborting; "
                "technically positive result, but VISUALLY INCONCLUSIVE"
            )
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait(timeout=3)
        else:
            if early_exit == 0:
                status = (
                    f"EXITED by itself after {elapsed:.1f}s with code 0; "
                    "suspicious for a game without interaction"
                )
            elif early_exit < 0:
                status = (
                    f"CRASHED after {elapsed:.1f}s from signal {-early_exit} "
                    f"(Python code {early_exit})"
                )
            else:
                status = (
                    f"FAILED after {elapsed:.1f}s with code {early_exit}"
                )

    time.sleep(1)
    after = hash_movies(game)

    changed = []
    all_paths = sorted(set(before) | set(after))
    for path in all_paths:
        if before.get(path) != after.get(path):
            changed.append(path)

    report.append(f"\nRESULT: {status}")
    report.append(f"Full output: {raw_log}")
    report.append(f"Screenshot: {screenshot_result}")
    if screenshot.is_file():
        report.append(f"Image file: {screenshot}")

    try:
        terminal_text = raw_log.read_text(
            encoding="utf-8", errors="replace"
        )
    except OSError as exc:
        terminal_text = f"[error reading output: {exc}]"

    report.append("\n--- TERMINAL OUTPUT ---")
    report.append(terminal_text.rstrip() or "(empty)")

    report.append("\n--- NEW RPGrimoire LOG LINES ---")
    report.append(log_delta(log_offset).rstrip() or "(none)")

    report.append("\n--- VIDEO INTEGRITY ---")
    report.append(f"Videos before: {len(before)}")
    report.append(f"Videos after: {len(after)}")
    if changed:
        report.append("CHANGED:")
        report.extend(f"  {path}" for path in changed)
    else:
        report.append("OK: no video was changed")

    backup = game / ".rpgrimoire/movies-original"
    if backup.is_dir():
        files = [p for p in backup.rglob("*") if p.is_file()]
        report.append(f"Video backup: {len(files)} file(s)")
    else:
        report.append("Video backup: missing")

    return "\n".join(report) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--real",
        action="store_true",
        help="open games for a few seconds",
    )
    parser.add_argument(
        "--seconds",
        type=int,
        default=12,
        help="duration of each real run, default: 12",
    )
    parser.add_argument(
        "--case",
        action="append",
        default=[],
        help=(
            "run only cases whose name contains this text; "
            "repeatable"
        ),
    )
    args = parser.parse_args()

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output_dir = Path("/tmp") / f"rpgrimoire-smoke-{stamp}"
    output_dir.mkdir(parents=True)

    report_path = output_dir / "report.txt"
    sections = [
        "RPGrimoire - automatic smoke test report",
        f"Local date: {datetime.now().isoformat(timespec='seconds')}",
        f"Project: {ROOT}",
        f"Python: {sys.version.splitlines()[0]}",
        f"System: {platform.platform()}",
        f"Session: {os.environ.get('XDG_SESSION_TYPE', 'unknown')}",
        f"DISPLAY: {os.environ.get('DISPLAY', 'missing')}",
        f"WAYLAND_DISPLAY: {os.environ.get('WAYLAND_DISPLAY', 'missing')}",
        "",
        "VERSIONS",
        version("wine"),
        version("nw"),
        version("easyrpg-player"),
        version("ffmpeg"),
        version("ffprobe"),
        "",
    ]

    doctor_code, doctor_out = run_capture([RPGRIMOIRE, "doctor"], timeout=30)
    sections.extend([
        f"DOCTOR, code {doctor_code}",
        doctor_out.rstrip(),
        "",
    ])

    unit_code, unit_out = run_capture(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        timeout=60,
    )
    sections.extend([
        f"AUTOMATED TESTS, code {unit_code}",
        unit_out.rstrip(),
        "",
    ])

    if args.real:
        selected = CASES
        if args.case:
            needles = [value.lower() for value in args.case]
            selected = [
                case for case in CASES
                if any(n in case["name"].lower() for n in needles)
            ]

        if not selected:
            available = ", ".join(case["name"] for case in CASES)
            raise SystemExit(
                f"No case matches --case. Available: {available}"
            )

        for number, case in enumerate(selected, 1):
            print(
                f"[{number}/{len(selected)}] {case['name']}: "
                f"opening for {args.seconds}s"
            )
            sections.extend([
                "=" * 72,
                smoke(case, max(3, args.seconds), output_dir).rstrip(),
                "",
            ])
    else:
        sections.append(
            "Real executions not performed. Use --real to open the games."
        )

    report_path.write_text("\n".join(sections), encoding="utf-8")

    print()
    print(f"REPORT: {report_path}")
    print(f"FOLDER:     {output_dir}")
    print()
    print(report_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
