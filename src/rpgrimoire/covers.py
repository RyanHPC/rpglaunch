"""Dependency-free cover art: built-in PNG writer and XYZ decoder."""
import struct
import zlib
from pathlib import Path

from . import config, detect, provision

TITLE_DIRS = {
    detect.RM2K: ["Title"], detect.RM2K3: ["Title"],
    detect.RMXP: ["Graphics/Titles", "Graphics/Title"],
    detect.RMVX: ["Graphics/System", "Graphics/Titles"],
    detect.RMVXACE: ["Graphics/Titles1", "Graphics/Titles", "Graphics/System"],
    detect.RMMV: ["www/img/titles1", "img/titles1", "www/icon", "icon"],
    detect.RMMZ: ["img/titles1", "www/img/titles1", "icon", "www/icon"],
}
RTP_KEY = {detect.RMXP: "xp", detect.RMVX: "vx", detect.RMVXACE: "vxace"}
RTP_PROBE = ["Graphics/Titles1", "Graphics/Titles2", "Graphics/Titles",
             "Graphics/System"]
IMG_EXT = (".png", ".jpg", ".jpeg", ".bmp", ".xyz")


def _ci_path(root, rel):
    cur = Path(root)
    for part in rel.split("/"):
        if not cur.is_dir():
            return None
        try:
            hit = next((e for e in cur.iterdir()
                        if e.name.lower() == part.lower()), None)
        except OSError:
            return None
        if hit is None:
            return None
        cur = hit
    return cur


def rtp_fingerprints(engine):
    """Name and size of title images from the installed RTP.
    Used to avoid generic RTP artwork as the game cover."""
    key = RTP_KEY.get(engine)
    if not key:
        return set()
    root = provision.rtp_dirs().get(key)
    if root is None:
        return set()
    out = set()
    for rel in RTP_PROBE:
        folder = _ci_path(root, rel)
        if folder is None or not folder.is_dir():
            continue
        try:
            for p in folder.iterdir():
                if p.is_file():
                    out.add((p.name.lower(), p.stat().st_size))
        except OSError:
            continue
    return out


def _chunk(tag, data):
    body = tag + data
    return (struct.pack(">I", len(data)) + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))


def _png(rows, w, h):
    hdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", hdr)
            + _chunk(b"IDAT", zlib.compress(rows, 6)) + _chunk(b"IEND", b""))


def decode_xyz(path):
    """'XYZ1' | w u16 LE | h u16 LE | zlib(palette 768 | indices w*h)."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    if len(raw) < 8 or raw[:4] != b"XYZ1":
        return None
    w, h = struct.unpack("<HH", raw[4:8])
    if not (0 < w <= 4096 and 0 < h <= 4096):
        return None
    try:
        # Never expand more than the header promises: a few hundred kB of
        # zeros would otherwise unpack into gigabytes during a scan.
        body = zlib.decompressobj().decompress(raw[8:], 768 + w * h)
    except zlib.error:
        return None
    if len(body) < 768 + w * h:
        return None
    pal, px = body[:768], body[768:768 + w * h]
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for idx in px[y * w:(y + 1) * w]:
            rows += pal[idx * 3:idx * 3 + 3]
    return _png(bytes(rows), w, h)


def placeholder(name, w=180, h=240):
    seed = sum(ord(c) * (i + 7) for i, c in enumerate(name)) or 11
    r0, g0, b0 = (seed * 37) % 90 + 20, (seed * 53) % 90 + 20, (seed * 71) % 110 + 30
    r1, g1, b1 = min(r0 + 55, 255), min(g0 + 45, 255), min(b0 + 75, 255)
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        t = y / max(h - 1, 1)
        rows += bytes((int(r0 + (r1 - r0) * t), int(g0 + (g1 - g0) * t),
                       int(b0 + (b1 - b0) * t))) * w
    return _png(bytes(rows), w, h)


def candidates(game_path, engine, skip_rtp=True):
    """Game title images, excluding copies identical to RTP assets."""
    rtp = rtp_fingerprints(engine) if skip_rtp else set()
    out = []
    for rel in TITLE_DIRS.get(engine, []):
        folder = _ci_path(game_path, rel)
        if folder is None or not folder.is_dir():
            continue
        try:
            found = [p for p in folder.iterdir()
                     if p.is_file() and p.suffix.lower() in IMG_EXT]
        except OSError:
            continue
        for p in found:
            try:
                size = p.stat().st_size
            except OSError:
                continue
            if (p.name.lower(), size) in rtp:
                continue
            out.append(p)
        if out:
            break
    return sorted(out, key=lambda p: (p.suffix.lower() != ".png",
                                      p.name.lower()))


def extract(game_path, engine, gid, refresh=False):
    config.ensure_dirs()
    out = config.COVER_DIR / f"{gid}.png"
    if out.exists() and not refresh:
        return out
    for c in candidates(game_path, engine):
        ext = c.suffix.lower()
        try:
            if ext == ".xyz":
                data = decode_xyz(c)
                if data:
                    config.atomic(out, data)
                    return out
            elif ext == ".png":
                config.atomic(out, c.read_bytes())
                return out
            else:
                alt = config.COVER_DIR / f"{gid}{ext}"
                config.atomic(alt, c.read_bytes())
                return alt
        except (OSError, ValueError, struct.error, zlib.error):
            continue  # unreadable or damaged image: try the next candidate
    config.atomic(out, placeholder(Path(game_path).name))
    return out
