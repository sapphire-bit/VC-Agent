import logging
from datetime import datetime
from typing import Dict, List

from ..collectors.base import Article

logger = logging.getLogger(__name__)


class DigestGenerator:
    """每日简报生成器"""

    def __init__(self, config: dict):
        self.config = config
        self.max_items = config.get("max_items", 12)
        self.max_chars = config.get("max_chars_per_summary", 120)
        self.categories_order = config.get("categories_order", ["AI", "芯片", "机器人"])

    def generate(self, articles: List[Article]) -> str:
        """生成 Markdown 格式简报"""
        if not articles:
            return self._empty_digest()

        # 按类别分组
        categorized = self._categorize(articles)

        # 按质量排序，每类取 Top N
        selected = self._select_top(categorized)

        # 生成 Markdown
        markdown = self._render_markdown(selected)

        return markdown

    def _categorize(self, articles: List[Article]) -> Dict[str, List[Article]]:
        """按领域分类文章"""
        categories = {cat: [] for cat in self.categories_order}
        categories["其他"] = []

        for article in articles:
            assigned = False
            for keyword in article.keywords:
                if keyword in categories:
                    categories[keyword].append(article)
                    assigned = True
                    break
            if not assigned:
                categories["其他"].append(article)

        # 每类按综合得分排序
        for cat in categories:
            categories[cat].sort(
                key=lambda a: a.quality_score + a.relevance_score, reverse=True)

        return categories

    def _select_top(self, categorized: Dict[str, List[Article]]) -> Dict[str, List[Article]]:
        """从每类中选取高质量文章，控制总量，优先保证多样性"""
        selected = {}
        selected_ids = set()

        # 第一阶段：每类至少保证 1 条，确保多样性
        for cat in self.categories_order:
            items = categorized.get(cat, [])
            if items:
                top_item = items[0]
                if top_item.id not in selected_ids:
                    selected.setdefault(cat, []).append(top_item)
                    selected_ids.add(top_item.id)

        # 第二阶段：从所有剩余文章中按得分填充到 max_items
        remaining_pool = []
        for cat, items in categorized.items():
            for item in items:
                if item.id not in selected_ids:
                    remaining_pool.append(item)

        remaining_pool.sort(key=lambda a: a.quality_score + a.relevance_score, reverse=True)

        quota = self.max_items - len(selected_ids)
        for item in remaining_pool[:quota]:
            # 按该文章原本所属的第一个类别归类
            placed = False
            for cat in list(self.categories_order) + ["其他"]:
                if item in categorized.get(cat, []):
                    selected.setdefault(cat, []).append(item)
                    selected_ids.add(item.id)
                    placed = True
                    break
            if not placed:
                selected.setdefault("其他", []).append(item)

        return selected

    def _render_markdown(self, categorized: Dict[str, List[Article]]) -> str:
        """渲染 Markdown 简报"""
        today = datetime.now().strftime("%Y年%m月%d日")

        lines = [
            f"# 📊 每日科技投资简报 | {today}",
            "",
            f"> 本简报由 AI Agent 自动生成，共筛选 **{sum(len(v) for v in categorized.values())}** 条高质量资讯",
            "> 阅读时间：约 3-5 分钟",
            "",
            "---",
            "",
        ]

        # 按配置的顺序输出分类
        for cat in list(self.categories_order) + ["其他"]:
            items = categorized.get(cat, [])
            if not items:
                continue

            lines.append(f"## 🔹 {cat}")
            lines.append("")

            for idx, article in enumerate(items, 1):
                summary = article.summary or "暂无摘要"
                # 截断摘要
                if len(summary) > self.max_chars + 10:
                    summary = summary[:self.max_chars] + "..."

                lines.append(f"**{idx}. {article.title}**")
                lines.append(f"")
                lines.append(f"{summary}")
                lines.append(f"")
                lines.append(f"📎 [阅读原文]({article.url}) | 🏷️ {article.source} | ⭐ 质量分 {article.quality_score:.1f}")
                lines.append("")

            lines.append("---")
            lines.append("")

        # 页脚
        lines.extend([
            "## 💡 交互说明",
            "",
            "- 回复 `有用 [序号]` 标记有价值的内容，系统会学习你的偏好",
            "- 回复 `不想看 [序号]` 过滤同类内容",
            "",
            "*简报生成时间：{}*".format(datetime.now().strftime("%H:%M")),
        ])

        return "\n".join(lines)

    def _empty_digest(self) -> str:
        """无内容时的空简报"""
        today = datetime.now().strftime("%Y年%m月%d日")
        return f"""# 📊 每日科技投资简报 | {today}

> 今日暂未采集到符合条件的高质量资讯。

可能原因：
- RSS 源暂时无法访问
- 今日内容质量分数未达阈值
- 内容去重后无新增

系统将在下一调度周期自动重试。
"""
