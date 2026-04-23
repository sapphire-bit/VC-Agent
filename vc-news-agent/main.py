#!/usr/bin/env python3
"""
VC 信息聚合 Agent - 主入口

用法：
    python main.py --run-once        # 单次运行，生成简报
    python main.py --daemon          # 后台守护模式，定时运行
    python main.py --test-notify     # 测试飞书推送
"""

import argparse
import logging
import os
import sys
from datetime import datetime

import yaml

from src.collectors import RSSCollector, TwitterCollector, YouTubeCollector, WeChatCollector
from src.delivery import LarkNotifier
from src.feedback import FeedbackStore, PreferenceLearner
from src.filters import DedupFilter, QualityFilter
from src.reporter import DigestGenerator
from src.scheduler import Scheduler
from src.summarizer import LLMSummarizer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("VC-News-Agent")


def load_config(path: str = "config.yaml") -> dict:
    """加载配置文件（支持从脚本所在目录查找）"""
    if not os.path.exists(path):
        # 如果当前目录找不到，尝试从脚本所在目录找
        script_dir = os.path.dirname(os.path.abspath(__file__))
        alt_path = os.path.join(script_dir, path)
        if os.path.exists(alt_path):
            path = alt_path
        else:
            logger.error(f"配置文件不存在: {path}")
            sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class VCNewsAgent:
    """VC 信息聚合 Agent 主控制器"""

    def __init__(self, config: dict):
        self.config = config

        # 初始化采集器
        self.collectors = []
        if config["collectors"]["rss"]["enabled"]:
            self.collectors.append(RSSCollector(config["collectors"]["rss"]))
        if config["collectors"]["twitter"]["enabled"]:
            self.collectors.append(TwitterCollector(config["collectors"]["twitter"]))
        if config["collectors"]["youtube"]["enabled"]:
            self.collectors.append(YouTubeCollector(config["collectors"]["youtube"]))
        if config["collectors"]["wechat"]["enabled"]:
            self.collectors.append(WeChatCollector(config["collectors"]["wechat"]))

        # 初始化过滤器和摘要器
        self.dedup_filter = DedupFilter()
        self.quality_filter = QualityFilter(config["filters"])
        self.summarizer = LLMSummarizer(config["llm"])
        self.digest_generator = DigestGenerator(config["digest"])
        self.lark = LarkNotifier(config["lark"])
        self.feedback_store = FeedbackStore(config["feedback"]["db_path"])
        self.preference_learner = PreferenceLearner(config["feedback"]["db_path"])
        self.scheduler = Scheduler()

    def run_once(self) -> str:
        """单次运行完整流程，返回生成的简报"""
        logger.info("=" * 50)
        logger.info("开始运行 VC 信息聚合 Agent")
        logger.info("=" * 50)

        # 1. 数据采集
        all_articles = []
        for collector in self.collectors:
            try:
                articles = collector.collect()
                all_articles.extend(articles)
            except Exception as e:
                logger.error(f"采集器 {type(collector).__name__} 异常: {e}")

        logger.info(f"采集完成: 共 {len(all_articles)} 条原始内容")

        if not all_articles:
            logger.warning("未采集到任何内容，生成空简报")
            digest = self.digest_generator.generate([])
            return digest

        # 2. 去重
        unique_articles = self.dedup_filter.filter(all_articles)

        # 3. 质量过滤
        filtered_articles = self.quality_filter.filter(unique_articles)

        # 4. 应用用户偏好调整
        for article in filtered_articles:
            preference_boost = self.preference_learner.adjust_score(article)
            article.quality_score += preference_boost

        # 按综合得分排序
        filtered_articles.sort(
            key=lambda a: a.quality_score + a.relevance_score,
            reverse=True
        )

        # 5. 生成摘要
        logger.info("开始生成摘要...")
        for article in filtered_articles[:self.config["digest"]["max_items"]]:
            try:
                summary = self.summarizer.summarize(article)
                article.summary = summary
            except Exception as e:
                logger.warning(f"摘要生成失败 [{article.title[:30]}]: {e}")
                article.summary = article.content[:100] + "..."

        # 6. 生成简报
        digest = self.digest_generator.generate(filtered_articles)

        # 7. 保存简报到文件
        output_path = self._save_digest(digest)
        logger.info(f"简报已保存: {output_path}")

        # 8. 推送到飞书
        if self.config["lark"].get("enabled"):
            today = datetime.now().strftime("%m月%d日")
            self.lark.send(
                title=f"📊 每日科技投资简报 | {today}",
                content=digest,
                format_type="markdown"
            )

        logger.info("单次运行完成")
        return digest

    def run_daemon(self):
        """守护模式 - 定时运行"""
        logger.info("启动守护模式...")

        # 添加每日定时任务（默认早上 8:00）
        self.scheduler.add_daily_job(
            job_func=self.run_once,
            hour=8,
            minute=0,
            job_id="morning_digest"
        )

        # 也可以添加每小时采集任务（用于实时性更强的平台如 Twitter）
        # self.scheduler.add_interval_job(
        #     job_func=self._light_collect,
        #     minutes=60,
        #     job_id="hourly_collect"
        # )

        self.scheduler.start()
        logger.info("Agent 已启动，按 Ctrl+C 停止")

        try:
            import time
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("收到停止信号")
            self.scheduler.stop()

    def _save_digest(self, digest: str) -> str:
        """保存简报到文件"""
        os.makedirs("sample_output", exist_ok=True)
        today = datetime.now().strftime("%Y%m%d")
        filename = f"sample_output/daily_digest_{today}.md"

        with open(filename, "w", encoding="utf-8") as f:
            f.write(digest)

        return filename

    def test_notify(self):
        """测试飞书推送"""
        if not self.config["lark"].get("enabled"):
            logger.warning("飞书推送未启用，请在 config.yaml 中设置 enabled: true 和 webhook_url")
            return

        self.lark.send_text("🧪 测试消息：VC News Agent 飞书推送配置正常")
        logger.info("测试消息已发送")


def main():
    parser = argparse.ArgumentParser(description="VC 信息聚合 Agent")
    parser.add_argument("--run-once", action="store_true", help="单次运行")
    parser.add_argument("--daemon", action="store_true", help="守护模式")
    parser.add_argument("--test-notify", action="store_true", help="测试飞书推送")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    args = parser.parse_args()

    config = load_config(args.config)
    agent = VCNewsAgent(config)

    if args.test_notify:
        agent.test_notify()
    elif args.daemon:
        agent.run_daemon()
    else:
        # 默认单次运行
        digest = agent.run_once()
        print("\n" + "=" * 50)
        print("简报已生成，请查看文件:")
        print("sample_output/daily_digest_" + datetime.now().strftime("%Y%m%d") + ".md")
        print("=" * 50)


if __name__ == "__main__":
    main()
