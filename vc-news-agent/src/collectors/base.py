from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional


@dataclass
class Article:
    """统一的文章数据模型"""
    id: str
    title: str
    content: str
    summary: str
    url: str
    source: str
    source_type: str  # rss, twitter, youtube, wechat
    published_at: Optional[datetime]
    author: Optional[str]
    categories: List[str]
    keywords: List[str]
    score: float = 0.0
    relevance_score: float = 0.0
    quality_score: float = 0.0
    user_feedback: Optional[str] = None  # 'like', 'dislike', None


class BaseCollector(ABC):
    """采集器基类"""

    def __init__(self, config: dict):
        self.config = config
        self.enabled = config.get("enabled", False)

    @abstractmethod
    def collect(self) -> List[Article]:
        """执行采集，返回文章列表"""
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """检查采集器是否可用"""
        pass
