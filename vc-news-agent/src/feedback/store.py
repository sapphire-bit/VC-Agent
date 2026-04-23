import json
import logging
import os
import sqlite3
from datetime import datetime
from typing import List, Optional

from ..collectors.base import Article

logger = logging.getLogger(__name__)


class FeedbackStore:
    """
    用户反馈存储 - 基于 SQLite
    记录用户对每篇文章的反馈（有用/不想看）
    """

    def __init__(self, db_path: str = "data/feedback.db"):
        self.db_path = db_path
        self._ensure_db()

    def _ensure_db(self):
        """确保数据库表存在"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id TEXT NOT NULL,
                title TEXT,
                source TEXT,
                source_type TEXT,
                categories TEXT,
                keywords TEXT,
                url TEXT,
                feedback_type TEXT NOT NULL CHECK(feedback_type IN ('like', 'dislike')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_feedback_article ON feedback(article_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_feedback_type ON feedback(feedback_type)
        """)

        conn.commit()
        conn.close()

    def save(self, article: Article, feedback_type: str):
        """保存一条用户反馈"""
        if feedback_type not in ("like", "dislike"):
            raise ValueError("feedback_type 必须是 'like' 或 'dislike'")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO feedback
            (article_id, title, source, source_type, categories, keywords, url, feedback_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                article.id,
                article.title,
                article.source,
                article.source_type,
                json.dumps(article.categories),
                json.dumps(article.keywords),
                article.url,
                feedback_type,
            ),
        )

        conn.commit()
        conn.close()
        logger.info(f"反馈已保存 [{feedback_type}]: {article.title[:40]}")

    def get_by_article(self, article_id: str) -> Optional[dict]:
        """获取某篇文章的反馈"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM feedback WHERE article_id = ? ORDER BY created_at DESC LIMIT 1",
            (article_id,),
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            return self._row_to_dict(row)
        return None

    def get_all(self, limit: int = 100) -> List[dict]:
        """获取最近的用户反馈"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM feedback ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        rows = cursor.fetchall()
        conn.close()

        return [self._row_to_dict(row) for row in rows]

    def get_stats(self) -> dict:
        """获取反馈统计"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT feedback_type, COUNT(*) FROM feedback GROUP BY feedback_type")
        counts = dict(cursor.fetchall())

        cursor.execute("SELECT COUNT(DISTINCT article_id) FROM feedback")
        total_articles = cursor.fetchone()[0]

        cursor.execute("SELECT source, COUNT(*) FROM feedback WHERE feedback_type = 'like' GROUP BY source ORDER BY COUNT(*) DESC LIMIT 5")
        top_sources = dict(cursor.fetchall())

        conn.close()

        return {
            "total_articles": total_articles,
            "likes": counts.get("like", 0),
            "dislikes": counts.get("dislike", 0),
            "top_liked_sources": top_sources,
        }

    def _row_to_dict(self, row) -> dict:
        """将数据库行转为字典"""
        return {
            "id": row[0],
            "article_id": row[1],
            "title": row[2],
            "source": row[3],
            "source_type": row[4],
            "categories": json.loads(row[5]) if row[5] else [],
            "keywords": json.loads(row[6]) if row[6] else [],
            "url": row[7],
            "feedback_type": row[8],
            "created_at": row[9],
        }
