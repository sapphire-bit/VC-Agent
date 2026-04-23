import json
import logging
import sqlite3
import os
from collections import defaultdict
from typing import Dict, List

from ..collectors.base import Article

logger = logging.getLogger(__name__)


class PreferenceLearner:
    """
    用户偏好学习器 - 基于反馈调整内容权重

    冷启动阶段：使用默认规则（所有来源平等，关键词权重平均）
    有反馈后：
    - 记录用户点赞/点踩的内容特征
    - 调整来源可信度评分
    - 调整关键词权重
    """

    def __init__(self, db_path: str = "data/feedback.db"):
        self.db_path = db_path
        self._ensure_db()

        # 内存中的权重缓存
        self.source_scores: Dict[str, float] = defaultdict(lambda: 1.0)
        self.keyword_scores: Dict[str, float] = defaultdict(lambda: 1.0)
        self._load_weights()

    def _ensure_db(self):
        """确保数据库和表存在"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                article_id TEXT NOT NULL,
                title TEXT,
                source TEXT,
                keywords TEXT,
                feedback_type TEXT NOT NULL,  -- 'like', 'dislike'
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS weights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,  -- 'source', 'keyword'
                entity_name TEXT NOT NULL,
                score REAL DEFAULT 1.0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(entity_type, entity_name)
            )
        """)
        conn.commit()
        conn.close()

    def _load_weights(self):
        """从数据库加载权重"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT entity_name, score FROM weights WHERE entity_type = 'source'")
            for name, score in cursor.fetchall():
                self.source_scores[name] = score

            cursor.execute("SELECT entity_name, score FROM weights WHERE entity_type = 'keyword'")
            for name, score in cursor.fetchall():
                self.keyword_scores[name] = score

            conn.close()
            logger.info(f"加载偏好权重: {len(self.source_scores)} 个来源, {len(self.keyword_scores)} 个关键词")
        except Exception as e:
            logger.warning(f"加载权重失败: {e}")

    def record_feedback(self, article: Article, feedback_type: str):
        """记录用户反馈"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO feedback (article_id, title, source, keywords, feedback_type) VALUES (?, ?, ?, ?, ?)",
            (article.id, article.title, article.source, json.dumps(article.keywords), feedback_type)
        )
        conn.commit()
        conn.close()

        # 实时更新权重
        self._update_weights(article, feedback_type)
        logger.info(f"记录反馈 [{feedback_type}]: {article.title[:40]}")

    def _update_weights(self, article: Article, feedback_type: str):
        """根据反馈更新权重"""
        delta = 0.2 if feedback_type == "like" else -0.3

        # 更新来源权重
        self.source_scores[article.source] += delta
        self.source_scores[article.source] = max(0.1, min(3.0, self.source_scores[article.source]))

        # 更新关键词权重
        for keyword in article.keywords:
            self.keyword_scores[keyword] += delta
            self.keyword_scores[keyword] = max(0.1, min(3.0, self.keyword_scores[keyword]))

        # 持久化到数据库
        self._save_weights()

    def _save_weights(self):
        """保存权重到数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for source, score in self.source_scores.items():
            cursor.execute(
                "INSERT OR REPLACE INTO weights (entity_type, entity_name, score) VALUES (?, ?, ?)",
                ("source", source, score)
            )

        for keyword, score in self.keyword_scores.items():
            cursor.execute(
                "INSERT OR REPLACE INTO weights (entity_type, entity_name, score) VALUES (?, ?, ?)",
                ("keyword", keyword, score)
            )

        conn.commit()
        conn.close()

    def apply_preference(self, article: Article) -> float:
        """
        根据用户偏好计算额外加分/扣分
        返回偏好调整分数（-5 到 +5）
        """
        adjustment = 0.0

        # 来源偏好
        source_score = self.source_scores.get(article.source, 1.0)
        if source_score > 1.5:
            adjustment += 1.0
        elif source_score < 0.5:
            adjustment -= 1.0

        # 关键词偏好
        keyword_bonus = 0.0
        for keyword in article.keywords:
            kw_score = self.keyword_scores.get(keyword, 1.0)
            keyword_bonus += (kw_score - 1.0) * 0.5

        adjustment += max(-2.0, min(2.0, keyword_bonus))

        return adjustment

    def get_stats(self) -> dict:
        """获取反馈统计"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT feedback_type, COUNT(*) FROM feedback GROUP BY feedback_type")
        counts = dict(cursor.fetchall())

        cursor.execute("SELECT COUNT(DISTINCT article_id) FROM feedback")
        total = cursor.fetchone()[0]

        conn.close()

        return {
            "total_feedback": total,
            "likes": counts.get("like", 0),
            "dislikes": counts.get("dislike", 0),
            "source_weights": dict(self.source_scores),
            "keyword_weights": dict(self.keyword_scores),
        }
