"""RM2000/2003 videos: validate conversion in temporary storage only."""
import json
import tempfile
from pathlib import Path
import subprocess

from . import detect, provision

SAFE_VIDEO = {"mpeg4", "msmpeg4v1", "msmpeg4v2", "msmpeg4v3", "mpeg1video",
              "mpeg2video", "cinepak", "msvideo1", "rawvideo", "wmv1",
              "wmv2", "wmv3", "h264", "mjpeg"}
NEEDS_TRANSCODE = {"indeo2", "indeo3", "indeo4", "indeo5", "svq1", "svq3",
                   "vp3", "vp5", "vp6", "vp6f", "flv1", "theora",
                   "truemotion1", "truemotion2"}


def _run(cmd, timeout):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                              timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def probe_codec(ffprobe, video):
    r = _run([str(ffprobe), "-v", "error", "-select_streams", "v:0",
              "-show_entries", "stream=codec_name", "-of", "json",
              str(video)], 30)
    if r is None or r.returncode != 0:
        return None
    try:
        s = json.loads(r.stdout).get("streams") or []
        return s[0].get("codec_name") if s else None
    except (ValueError, AttributeError, IndexError):
        return None


def has_audio(ffprobe, video):
    r = _run([str(ffprobe), "-v", "error", "-select_streams", "a:0",
              "-show_entries", "stream=codec_name", "-of", "csv=p=0",
              str(video)], 30)
    if r is None or r.returncode != 0:
        return None
    return bool(r.stdout.strip())


def transcode(ffmpeg, src, dst, audio):
    cmd = [str(ffmpeg), "-y", "-v", "error", "-i", str(src), "-map", "0:v:0",
           "-c:v", "mpeg4", "-vtag", "DX50", "-qscale:v", "4",
           "-pix_fmt", "yuv420p"]
    cmd += (["-map", "0:a:0", "-c:a", "libmp3lame", "-b:a", "128k"]
            if audio else ["-an"])
    cmd += ["-f", "avi", str(dst)]
    r = _run(cmd, 1800)
    return bool(r and r.returncode == 0 and dst.exists()
                and dst.stat().st_size > 0)


def normalize(game_root, cfg, log):
    s = {"checked": 0, "transcoded": 0, "kept": 0, "failed": 0,
         "skipped": False}
    mcfg = cfg.get("movies", {})
    if not mcfg.get("normalize", True):
        s["skipped"] = True
        return s
    ffmpeg = provision.which("ffmpeg", cfg)
    ffprobe = provision.which("ffprobe", cfg)
    if not ffmpeg or not ffprobe:
        log("movies: ffmpeg/ffprobe missing, videos left unchanged")
        return s
    for video in detect.has_real_movies(game_root, mcfg.get("min_bytes", 16384)):
        s["checked"] += 1
        codec = probe_codec(ffprobe, video)
        if codec is None or codec in SAFE_VIDEO or codec not in NEEDS_TRANSCODE:
            if codec is None:
                log(f"movies: ffprobe could not read {video.name}, preserved")
            s["kept"] += 1
            continue
        # Never put an AVI container behind another extension.
        if video.suffix.lower() != ".avi" or video.is_symlink():
            log(f"movies: unsupported target, keeping {video.name}")
            s["kept"] += 1
            continue
        audio = has_audio(ffprobe, video)
        try:
            if audio is None:
                raise OSError("audio probe failed")
            if Path(tempfile.gettempdir()).resolve().is_relative_to(game_root.resolve()):
                raise OSError("temporary directory inside game")
            with tempfile.TemporaryDirectory() as work:
                tmp = Path(work) / "output.avi"
                if not transcode(ffmpeg, video, tmp, audio):
                    raise OSError("conversion failed")
                if probe_codec(ffprobe, tmp) != "mpeg4" or has_audio(ffprobe, tmp) != audio:
                    raise OSError("output failed video/audio validation")
        except OSError as exc:
            log(f"movies: {video.name} unchanged: {exc}")
            s["failed"] += 1
            continue
        log(f"movies: {video.name} {codec} -> mpeg4/DX50 (temporary validation only)")
        s["transcoded"] += 1
    return s
