"""SQLite-backed lexical RAG store; no cloud embeddings required."""

from __future__ import annotations

import math
import re
import sqlite3
from pathlib import Path


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[\w\u0600-\u06ff]{2,}", value.lower())}


class KnowledgeStore:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def ensure_schema(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS knowledge_documents
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT UNIQUE,
                             content_type TEXT, imported_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS knowledge_chunks
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, document_id INTEGER,
                             chunk_index INTEGER, content TEXT,
                             FOREIGN KEY(document_id) REFERENCES knowledge_documents(id))''')

    def replace_document(self, filename: str, content_type: str, text: str) -> int:
        chunks = [text[index:index + 900].strip() for index in range(0, len(text), 750)]
        chunks = [chunk for chunk in chunks if chunk]
        with sqlite3.connect(self.db_path) as conn:
            old = conn.execute('SELECT id FROM knowledge_documents WHERE filename=?', (filename,)).fetchone()
            if old:
                conn.execute('DELETE FROM knowledge_chunks WHERE document_id=?', (old[0],))
                conn.execute('DELETE FROM knowledge_documents WHERE id=?', (old[0],))
            cursor = conn.execute('INSERT INTO knowledge_documents (filename, content_type) VALUES (?, ?)', (filename, content_type))
            document_id = cursor.lastrowid
            conn.executemany('INSERT INTO knowledge_chunks (document_id, chunk_index, content) VALUES (?, ?, ?)',
                             [(document_id, index, chunk) for index, chunk in enumerate(chunks)])
        return len(chunks)

    def search(self, query: str, limit: int = 5) -> list[dict]:
        """Hybrid lexical retrieval: exact keyword coverage + BM25 ranking."""
        wanted = _tokens(query)
        if not wanted:
            return []
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute('''SELECT d.filename, c.content FROM knowledge_chunks c
                                   JOIN knowledge_documents d ON d.id=c.document_id''').fetchall()
        documents = [(filename, content, _tokens(content)) for filename, content in rows]
        total_documents = len(documents) or 1
        frequencies = {token: sum(token in tokens for _, _, tokens in documents) for token in wanted}
        average_length = sum(len(tokens) for _, _, tokens in documents) / total_documents or 1
        scored = []
        for filename, content, tokens in documents:
            keyword = len(wanted & tokens) / len(wanted)
            bm25 = 0.0
            for token in wanted:
                frequency = len(re.findall(rf'(?<!\w){re.escape(token)}(?!\w)', content.lower()))
                if not frequency:
                    continue
                idf = math.log(1 + (total_documents - frequencies[token] + .5) / (frequencies[token] + .5))
                bm25 += idf * (frequency * 2.2) / (frequency + 1.2 * (1 - .75 + .75 * len(tokens) / average_length))
            score = keyword + bm25
            if score:
                scored.append((score, filename, content, keyword, bm25))
        return [{'source': filename, 'text': content, 'score': round(score, 3),
                 'keyword_score': round(keyword, 3), 'bm25_score': round(bm25, 3)}
                for score, filename, content, keyword, bm25 in sorted(scored, reverse=True)[:limit]]

    def documents(self) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute('''SELECT d.filename, d.content_type, d.imported_at, COUNT(c.id)
                                   FROM knowledge_documents d LEFT JOIN knowledge_chunks c ON c.document_id=d.id
                                   GROUP BY d.id ORDER BY d.id DESC''').fetchall()
        return [{'filename': row[0], 'content_type': row[1], 'imported_at': row[2], 'chunks': row[3]} for row in rows]
