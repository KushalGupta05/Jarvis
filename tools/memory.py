from memory import user_profile


def update_preference(key, value):
    user_profile.set_preference(key, value)
    return f"Saved {key} as {value}."
