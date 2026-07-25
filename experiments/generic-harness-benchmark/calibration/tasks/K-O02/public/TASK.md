# Typed configuration resolution

Implement `resolve_config(defaults, file_values, env_values, secret_keys)`.

- Precedence is environment, then file, then defaults.
- Coerce booleans from true/false/1/0 and integers only when defaults fix the type.
- Reject unknown keys.
- Errors identify the key and expected type without including secret values.
