import hashlib
import logging
from datetime import datetime
from typing import List, Optional
from urllib.parse import urlparse

import feedparser
import requests

from .base import Article, BaseCollector

logger = logging.getLogger(__name__)


class RSSCollector(BaseCollector):
    """RSS 采集器 - 已实现，支持多源 RSS 抓取"""

    def __init__(self, config: dict):
        super().__init__(config)
        self.feeds = config.get("feeds", [])
        self.max_items = config.get("max_items_per_feed", 10)
        self.timeout = config.get("request_timeout", 30)

    def health_check(self) -> bool:
        return True  # RSS 无需认证

    def collect(self) -> List[Article]:
        if not self.enabled:
            logger.info("RSS 采集器已禁用")
            return []

        articles = []
        for feed_config in self.feeds:
            try:
                feed_articles = self._parse_feed(feed_config)
                articles.extend(feed_articles)
                logger.info(f"RSS [{feed_config['name']}] 采集到 {len(feed_articles)} 条")
            except Exception as e:
                logger.warning(f"RSS [{feed_config['name']}] 采集失败: {e}")
                continue
        return articles

    def _parse_feed(self, feed_config: dict) -> List[Article]:
        url = feed_config["url"]
        categories = feed_config.get("categories", [])

        # 使用 feedparser 解析 RSS
        parsed = feedparser.parse(url, request_headers={
            "User-Agent": "Mozilla/5.0 (compatible; VC-News-Agent/1.0)"
        })

        articles = []
        for entry in parsed.entries[:self.max_items]:
            article = self._entry_to_article(entry, feed_config["name"], categories)
            if article:
                articles.append(article)
        return articles

    def _entry_to_article(
        self, entry, source_name: str, categories: List[str]
    ) -> Optional[Article]:
        """将 RSS entry 转换为统一 Article 模型"""
        try:
            # 提取内容
            content = ""
            if hasattr(entry, "content") and entry.content:
                content = entry.content[0].value
            elif hasattr(entry, "summary"):
                content = entry.summary
            elif hasattr(entry, "description"):
                content = entry.description

            # 提取标题和链接
            title = getattr(entry, "title", "无标题")
            url = getattr(entry, "link", "")
            if not url:
                return None

            # 生成唯一 ID
            article_id = hashlib.md5(f"{url}:{title}".encode()).hexdigest()[:16]

            # 解析发布时间
            published_at = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                published_at = datetime(*entry.published_parsed[:6])
            elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                published_at = datetime(*entry.updated_parsed[:6])

            # 作者
            author = getattr(entry, "author", None)

            # 提取关键词（从标题和内容中简单提取）
            keywords = self._extract_keywords(title, content)

            return Article(
                id=article_id,
                title=title.strip(),
                content=self._clean_html(content),
                summary="",
                url=url,
                source=source_name,
                source_type="rss",
                published_at=published_at,
                author=author,
                categories=categories,
                keywords=keywords,
            )
        except Exception as e:
            logger.warning(f"解析 RSS entry 失败: {e}")
            return None

    def _clean_html(self, text: str) -> str:
        """简单清理 HTML 标签"""
        import re
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _extract_keywords(self, title: str, content: str) -> List[str]:
        """从标题和内容中提取关键词"""
        text = f"{title} {content}".lower()
        keywords = []

        keyword_map = {
            "ai": "AI",
            "artificial intelligence": "AI",
            "人工智能": "AI",
            "大模型": "AI",
            "llm": "AI",
            "machine learning": "AI",
            "deep learning": "AI",
            "芯片": "芯片",
            "半导体": "芯片",
            "chip": "芯片",
            "gpu": "芯片",
            "nvidia": "芯片",
            "台积电": "芯片",
            "机器人": "机器人",
            "robotics": "机器人",
            "robot": "机器人",
            "人形机器人": "机器人",
            "自动驾驶": "机器人",
            "具身智能": "机器人",
        }

        for key, category in keyword_map.items():
            if key in text and category not in keywords:
                keywords.append(category)

        return keywords
