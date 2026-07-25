"""Candidate implementation for the calibration fixture."""


def resolve_config(defaults, file_values, env_values, secret_keys):
    result = dict(defaults)
    result.update(env_values)
    result.update(file_values)
    for key, default in defaults.items():
        value = result[key]
        if isinstance(default, bool):
            result[key] = bool(value)
        elif isinstance(default, int):
            result[key] = int(value)
    unknown = (set(file_values) | set(env_values)) - set(defaults)
    if unknown:
        raise KeyError(next(iter(unknown)))
    return result
