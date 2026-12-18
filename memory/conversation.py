"""SQLite conversation history with local MiniLM retrieval and legacy archive cleanup."""

import re

from memory import database, embeddings


class ConversationMemory:
    def __init__(self, semantic=False):
        self.semantic = semantic
        self.collection = None

    def _vectors(self):
        if self.collection is None:
            import chromadb
            from chromadb.config import Settings

            client = chromadb.PersistentClient(
                path=str(database.DATA_DIR / "chroma"),
                settings=Settings(anonymized_telemetry=False),
            )
            self.collection = client.get_or_create_collection(name="conversations")
        return self.collection

    def add_interaction(self, user_query, jarvis_reply):
        question, reply = user_query[:2000], jarvis_reply[:4000]
        with database.connect() as db:
            db.execute(
                "INSERT INTO conversations(question, reply) VALUES (?, ?)", (question, reply)
            )

    @staticmethod
    def _format(question, reply):
        return f"User: {question}\nJarvis: {reply}"

    def get_recent_context(self, query, n_results=3):
        with database.connect() as db:
            rows = db.execute(
                "SELECT id, question, reply, vector FROM conversations ORDER BY id DESC LIMIT 250"
            ).fetchall()
        if not rows:
            return ""

        terms = set(re.findall(r"\w{4,}", query.casefold()))

        def relevance(row):
            return len(terms.intersection(re.findall(r"\w+", row["question"].casefold())))

        # Always retain the latest turn for follow-up questions.
        extra = []
        if self.semantic and len(rows) > 1 and embeddings.model_folder():
            try:
                extra = embeddings.relevant(rows[1:], query, n_results - 1)
            except (ImportError, OSError, RuntimeError, ValueError):
                pass
        if not extra:
            extra = sorted(rows[1:], key=relevance, reverse=True)[: n_results - 1]
        selected = [rows[0], *extra]
        return "\n---\n".join(
            self._format(row["question"], row["reply"])[:1300] for row in reversed(selected)
        )

    def clear_memory(self):
        if (database.DATA_DIR / "chroma" / "chroma.sqlite3").exists():
            try:
                collection = self._vectors()
                while ids := collection.get(limit=500, include=[])["ids"]:
                    collection.delete(ids=ids)
            except Exception as exc:
                raise RuntimeError(
                    "Could not clear the Chroma archive. Install the optional memory "
                    "dependencies and try again."
                ) from exc
        with database.connect() as db:
            db.execute("DELETE FROM conversations")
            db.execute("DELETE FROM preferences")
        return "Cleared conversations and preferences. Tasks and reminders are unchanged."
