import logging
from typing import List

from .base import Article, BaseCollector

logger = logging.getLogger(__name__)


class TwitterCollector(BaseCollector):
    """
    Twitter/X 采集器（预留接口）

    技术限制与应对方案：
    1. API 限制：Twitter API v2 有严格的速率限制（免费版每月 1500 条读取）
       应对：使用付费 Basic 或 Pro 方案，或配合 Nitter 等镜像服务
    2. 认证要求：必须使用 OAuth 2.0 Bearer Token
       应对：在 config 中配置 bearer_token
    3. 内容获取：推文内容短，需抓取 thread 和引用链接的完整内容
       应对：对短推文，抓取其引用链接的网页内容补充上下文
    4. 反爬：Twitter 对爬虫封禁严格
       应对：使用官方 API，避免直接爬虫
    """

    def __init__(self, config: dict):
        super().__init__(config)
        self.bearer_token = config.get("bearer_token", "")
        self.watchlist = config.get("watchlist", [])
        self.max_items = config.get("max_items", 20)

    def health_check(self) -> bool:
        if not self.bearer_token:
            logger.warning("Twitter 采集器缺少 bearer_token")
            return False
        return True

    def collect(self) -> List[Article]:
        if not self.enabled:
            logger.info("Twitter 采集器已禁用")
            return []

        if not self.health_check():
            return []

        logger.info("Twitter 采集器运行中...（当前为预留接口，未实现真实采集）")
        # TODO: 使用 tweepy 调用 Twitter API v2
        # import tweepy
        # client = tweepy.Client(bearer_token=self.bearer_token)
        # ...
        return []
