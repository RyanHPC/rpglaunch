"""Per-game overrides from the user's config, never from a game directory."""
from . import config


def apply(cfg, gid):
    group = cfg.get('profiles', {})
    if not isinstance(group, dict) or not isinstance(group.get(gid, {}), dict):
        raise ValueError('profiles e profiles.<id> devem ser objetos JSON')
    result = dict(cfg)
    for key in ('mkxp', 'audio', 'easyrpg'):
        override = group.get(gid, {}).get(key, {})
        if not isinstance(override, dict):
            raise ValueError(f'profiles.{gid}.{key}: esperado objeto JSON')
        if override:
            result[key] = {**cfg.get(key, {}), **override}
    return result
