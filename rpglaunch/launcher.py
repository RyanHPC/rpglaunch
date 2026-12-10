"""Orquestra: preparar, lancar, registrar."""
import subprocess
import time
from pathlib import Path

from . import casefix, config, detect, movies, provision, runners


def _logger():
    config.ensure_dirs()
    fh = config.LOG_FILE.open("a", encoding="utf-8")

    def log(msg):
        fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
        fh.flush()
    return log, fh


def available_runners(cfg):
    rep = provision.report(cfg)
    return {runners.EASYRPG: rep.get("easyrpg"),
            runners.MKXPZ: rep.get("mkxpz"),
            runners.NWJS: rep.get("nwjs"),
            runners.NWJS_MV: rep.get("nwjs_mv"),
            runners.WINE: rep.get("wine")
            if cfg.get("wine", {}).get("enabled", True) else None}


def prepare(game, cfg, log, dry=False):
    root = Path(game.path)
    avail = available_runners(cfg)
    runner, why = runners.choose(game.engine, game.has_movies,
                                 game.runner_override, avail)
    log(f"[{game.gid}] {game.name}: engine={game.engine} "
        f"movies={game.movie_count} -> runner={runner or 'NENHUM'} ({why})")
    game.runner = runner
    if not runner:
        return runners.Plan("", [], {}, str(root), why)
    if not dry:
        if (runner == runners.WINE and game.engine in detect.LCF_ENGINES
                and game.has_movies):
            log(f"[{game.gid}] movies: {movies.normalize(root, cfg, log)}")
        if runner in (runners.NWJS, runners.NWJS_MV) and \
                cfg.get("casefix", {}).get("nwjs", True):
            n = casefix.apply(root, log)
            if n:
                log(f"[{game.gid}] casefix: {n} symlinks")
    return runners.build(root, game.engine, runner, cfg, avail, dry,
                         gid=game.gid)


def run(game, cfg, wait=True):
    log, fh = _logger()
    try:
        plan = prepare(game, cfg, log)
        if not plan.argv:
            log(f"[{game.gid}] not launched: {plan.reason}")
            return -1
        log(f"[{game.gid}] exec cwd={plan.cwd} argv={plan.argv}")
        game.last_played = time.time()
        game.play_count += 1
        try:
            proc = subprocess.Popen(plan.argv, cwd=plan.cwd, env=plan.env,
                                    stdout=fh, stderr=subprocess.STDOUT)
        except OSError as exc:
            log(f"[{game.gid}] execution failed: {exc}")
            game.last_exit_code = -1
            return -1
        if not wait:
            return 0
        code = proc.wait()
        game.last_exit_code = code
        log(f"[{game.gid}] exited with code {code}")
        return code
    finally:
        fh.close()
