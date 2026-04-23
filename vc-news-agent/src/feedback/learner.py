import logging
from typing import Dict

from ..collectors.base import Article
from ..filters.preference import PreferenceLearner as BasePreferenceLearner

logger = logging.getLogger(__name__)


class PreferenceLearner:
    """
    反馈学习模块 - 包装 PreferenceLearner，提供高级学习策略
    """

    def __init__(self, db_path: str = "data/feedback.db"):
        self.learner = BasePreferenceLearner(db_path)
        self.min_feedback_for_learning = 5

    def learn_from_feedback(self, article: Article, feedback_type: str):
        """从用户反馈中学习"""
        self.learner.record_feedback(article, feedback_type)

        # 当反馈量足够时，触发模型更新
        stats = self.learner.get_stats()
        total = stats.get("likes", 0) + stats.get("dislikes", 0)

        if total >= self.min_feedback_for_learning:
            logger.info(f"反馈量达 {total} 条，偏好模型已更新")
            # 可以在这里触发更复杂的模型重训练

    def adjust_score(self, article: Article) -> float:
        """根据偏好调整文章分数"""
        return self.learner.apply_preference(article)

    def get_stats(self) -> Dict:
        """获取学习统计"""
        return self.learner.get_stats()
