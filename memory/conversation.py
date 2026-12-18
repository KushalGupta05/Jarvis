"""Local history, with optional semantic retrieval from the existing Chroma store."""

import re
from uuid import uuid4

from memory import database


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
        if self.semantic:
            self._vectors().add(documents=[self._format(question, reply)], ids=[uuid4().hex])

    @staticmethod
    def _format(question, reply):
        return f"User: {question}\nJarvis: {reply}"

    def get_recent_context(self, query, n_results=3):
        if self.semantic:
            collection = self._vectors()
            size = collection.count()
            if size:
                result = collection.query(query_texts=[query], n_results=min(n_results, size))
                return "\n---\n".join(result["documents"][0])[:4000]

        with database.connect() as db:
            rows = db.execute(
                "SELECT question, reply FROM conversations ORDER BY id DESC LIMIT 100"
            ).fetchall()
        if not rows:
            return ""

        terms = set(re.findall(r"\w{4,}", query.casefold()))

        def relevance(row):
            return len(terms.intersection(re.findall(r"\w+", row["question"].casefold())))

        # Always retain the latest turn for follow-up questions.
        selected = [rows[0], *sorted(rows[1:], key=relevance, reverse=True)[: n_results - 1]]
        return "\n---\n".join(self._format(*row)[:1300] for row in reversed(selected))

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
