from memory.database import connect


def set_preference(key, value):
    with connect() as db:
        db.execute("INSERT OR REPLACE INTO preferences VALUES (?, ?)", (key, value))


def get_all_preferences():
    with connect() as db:
        return dict(db.execute("SELECT key, value FROM preferences"))
