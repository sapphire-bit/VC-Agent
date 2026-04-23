import hashlib
import logging
from typing import List, Set

from ..collectors.base import Article

logger = logging.getLogger(__name__)


class DedupFilter:
    """去重过滤器 - 基于 URL + 内容 SimHash"""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.seen_urls: Set[str] = set()
        self.seen_hashes: Set[str] = set()

    def filter(self, articles: List[Article]) -> List[Article]:
        """去除重复文章，返回去重后的列表"""
        unique_articles = []
        dup_count = 0

        for article in articles:
            # 基于 URL 去重
            if article.url in self.seen_urls:
                dup_count += 1
                continue

            # 基于内容指纹去重（处理同一文章不同链接的情况）
            content_hash = self._content_hash(article.title, article.content)
            if content_hash in self.seen_hashes:
                dup_count += 1
                continue

            self.seen_urls.add(article.url)
            self.seen_hashes.add(content_hash)
            unique_articles.append(article)

        logger.info(f"去重完成: 原始 {len(articles)} 条, 去重后 {len(unique_articles)} 条, 重复 {dup_count} 条")
        return unique_articles

    def _content_hash(self, title: str, content: str) -> str:
        """生成内容指纹 - 使用标题 + 前200字内容的 MD5"""
        text = f"{title.strip().lower()}_{content.strip()[:200].lower()}"
        return hashlib.md5(text.encode("utf-8")).hexdigest()

    def is_duplicate(self, article: Article) -> bool:
        """检查单篇文章是否重复"""
        if article.url in self.seen_urls:
            return True
        content_hash = self._content_hash(article.title, article.content)
        if content_hash in self.seen_hashes:
            return True
        return False
