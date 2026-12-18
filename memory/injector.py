from . import file_index, user_profile


def build_memory_context(conversation_memory, current_query):
    # Get user profile facts
    prefs = user_profile.get_all_preferences()
    pref_str = "\n".join([f"{k}: {v}" for k, v in prefs.items()]) if prefs else "None"

    # Get active files
    active_files = file_index.get_recent_files()

    # Get relevant past conversations
    past_convos = conversation_memory.get_recent_context(current_query)

    memory_block = f"""
=== STATIC MEMORY (User Profile) ===
{pref_str}

=== ACTIVE PROJECTS (Recent Files) ===
{active_files}

=== RELEVANT PAST CONVERSATIONS ===
{past_convos if past_convos else "No relevant past conversations."}
"""
    return memory_block
