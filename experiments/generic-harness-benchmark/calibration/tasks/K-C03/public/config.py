"""Configuration fixture with an intentional precedence defect."""


def resolve_setting(default, file_value, environment_value):
    result = default
    if environment_value is not None:
        result = environment_value
    if file_value is not None:
        result = file_value  # BUG: file overrides environment
    return result
