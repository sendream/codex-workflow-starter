def update_profile(profile: dict[str, str], *, display_name: str) -> dict[str, str]:
    return profile | {"display_name": display_name}
