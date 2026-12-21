"""Per-game overrides from the user's config, never from a game directory."""
from . import config


def apply(cfg, gid):
    group = cfg.get('profiles', {})
    if not isinstance(group, dict) or not isinstance(group.get(gid, {}), dict):
        raise ValueError('profiles and profiles.<id> must be JSON objects')
    result = dict(cfg)
    if "soundfont" in group.get(gid, {}):
        result["soundfont"] = group[gid]["soundfont"]
    for key in ('mkxp', 'audio', 'easyrpg', 'cheats'):
        override = group.get(gid, {}).get(key, {})
        if not isinstance(override, dict):
            raise ValueError(f'profiles.{gid}.{key}: expected a JSON object')
        if override:
            result[key] = {**cfg.get(key, {}), **override}
    return result


def check(cfg):
    import re
    import shlex
    for gid, values in cfg['profiles'].items():
        if not isinstance(values, dict):
            raise ValueError(gid)
        for key in ('mkxp','audio','easyrpg','cheats'):
            config.validate(values.get(key,{}),config.DEFAULTS[key])
        config.cheats.validate(apply(cfg, gid)['cheats'])
        for key in ('runner','soundfont','args'):
            if not isinstance(values.get(key,''),str):
                raise ValueError(f'{gid}: {key}')
        shlex.split(values.get('args',''))
        env = values.get('env',{})
        if not isinstance(env,dict) or not all(re.fullmatch('[A-Za-z_][A-Za-z_0-9]*',k)
                and isinstance(v,str) for k,v in env.items()):
            raise ValueError(f'{gid}: env')


def selected(cfg, game):
    profile = cfg.get('profiles',{}).get(game.gid,{})
    return profile.get('runner',game.runner_override or cfg.get('preferred',{}).get(game.engine,''))


def extras(plan,cfg,gid):
    import shlex
    p = cfg.get('profiles',{}).get(gid,{})
    if p.get('args'):
        plan.argv = [*plan.argv,*shlex.split(p['args'])]
    if p.get('env'):
        plan.env = {**plan.env,**p['env']}
