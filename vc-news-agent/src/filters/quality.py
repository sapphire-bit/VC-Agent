import logging
import re
from typing import List

from ..collectors.base import Article

logger = logging.getLogger(__name__)


class QualityFilter:
    """
    质量过滤器 - 冷启动规则 + LLM 评分
    """

    def __init__(self, config: dict):
        self.config = config
        self.min_length = config.get("min_content_length", 80)
        self.max_length = config.get("max_content_length", 20000)
        self.blocked_keywords = [k.lower() for k in config.get("blocked_keywords", [])]
        self.required_keywords = [k.lower() for k in config.get("required_keywords", [])]
        self.llm_threshold = config.get("llm_quality_threshold", 6.5)

    def filter(self, articles: List[Article]) -> List[Article]:
        """过滤低质量文章"""
        filtered = []
        for article in articles:
            score, reasons = self._rule_score(article)
            article.quality_score = score

            if score < 3.0:
                logger.debug(f"过滤文章 [规则低分 {score}]: {article.title[:50]}")
                continue

            # 相关性评分
            relevance = self._relevance_score(article)
            article.relevance_score = relevance

            if relevance < 2.0:
                logger.debug(f"过滤文章 [不相关 {relevance}]: {article.title[:50]}")
                continue

            filtered.append(article)

        logger.info(f"质量过滤完成: 原始 {len(articles)} 条, 过滤后 {len(filtered)} 条")
        return filtered

    def _rule_score(self, article: Article) -> tuple:
        """
        基于规则的评分 (0-10)
        返回: (分数, [原因])
        """
        score = 5.0
        reasons = []
        title_lower = article.title.lower()
        content_lower = article.content.lower()

        # 1. 内容长度检查
        content_len = len(article.content)
        if content_len < self.min_length:
            score -= 3.0
            reasons.append("内容过短")
        elif content_len > 1000:
            score += 1.0
            reasons.append("内容充实")

        if content_len > self.max_length:
            score -= 1.0
            reasons.append("内容过长")

        # 2. 标题关键词黑名单
        for keyword in self.blocked_keywords:
            if keyword in title_lower or keyword in content_lower[:200]:
                score -= 4.0
                reasons.append(f"含黑名单词: {keyword}")
                break

        # 3. 标题质量
        # 标题过短（可能是广告或无意义标题）
        if len(article.title) < 10:
            score -= 1.5
            reasons.append("标题过短")

        # 标题含问号/感叹号过多（标题党）
        if title_lower.count("?") + title_lower.count("！") + title_lower.count("!") > 2:
            score -= 1.0
            reasons.append("标题党嫌疑")

        # 4. 来源可信度加分
        trusted_sources = ["techcrunch", "mit technology review", "ieee", "arxiv",
                          "机器之心", "量子位", "36kr", "SyncedReview"]
        if any(s.lower() in article.source.lower() for s in trusted_sources):
            score += 1.0
            reasons.append("可信来源")

        # 5. 数字和数据（通常代表有实质内容）
        if re.search(r'\d+\.?\d*\s*(%|亿|万|百万|千万|亿|美元|元|token|parameter)', content_lower):
            score += 0.5
            reasons.append("含具体数据")

        # 6. 引用和链接（代表有调研）
        if "http" in content_lower or "来源" in content_lower or "according to" in content_lower:
            score += 0.5
            reasons.append("有引用来源")

        return max(0.0, min(10.0, score)), reasons

    def _relevance_score(self, article: Article) -> float:
        """
        评估文章与关注领域（AI/芯片/机器人）的相关性 (0-10)
        """
        score = 0.0
        text = f"{article.title} {article.content[:500]}".lower()

        # 关键词匹配
        keyword_weights = {
            # AI 相关
            "ai": 2, "artificial intelligence": 2, "人工智能": 2,
            "大模型": 2, "llm": 2, "gpt": 2, "claude": 2,
            "machine learning": 1.5, "deep learning": 1.5,
            "神经网络": 1.5, "transformer": 1.5,
            # 芯片相关
            "芯片": 2, "半导体": 2, "chip": 2, "gpu": 2,
            "nvidia": 2, "amd": 1.5, "台积电": 1.5,
            "asic": 1.5, "制程": 1, "光刻": 1,
            # 机器人相关
            "机器人": 2, "robotics": 2, "robot": 1.5,
            "人形机器人": 2, "具身智能": 2,
            "自动驾驶": 1.5, "无人车": 1.5,
            # 投资/商业相关（对 VC 更相关）
            "融资": 1, "投资": 1, "估值": 1, "ipo": 1,
            "并购": 1, "startup": 1, "独角兽": 1,
        }

        matched_keywords = []
        for keyword, weight in keyword_weights.items():
            if keyword in text:
                score += weight
                matched_keywords.append(keyword)

        # 去重后计算最终分数，封顶 10 分
        score = min(10.0, score)

        # 如果完全没匹配到关键词，给低分
        if score == 0:
            score = 0.5

        return score

    def llm_score_batch(self, articles: List[Article], llm_client) -> List[Article]:
        """
        使用 LLM 对文章进行质量评分（可选增强）
        当配置了 LLM 时调用，提升过滤精度
        """
        if not llm_client or not llm_client.available:
            return articles

        # TODO: 调用 LLM 对每篇文章进行 1-10 分评分
        # 由于 API 调用成本，这里可以先对规则过滤后的 Top N 进行评分
        return articles
