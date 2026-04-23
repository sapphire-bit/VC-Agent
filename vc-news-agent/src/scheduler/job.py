import logging
from typing import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)


class Scheduler:
    """
    定时任务调度器 - 基于 APScheduler
    支持每天固定时间运行简报生成任务
    """

    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.jobs = {}

    def add_daily_job(self, job_func: Callable, hour: int = 8, minute: int = 0, job_id: str = "daily_digest"):
        """添加每日定时任务"""
        trigger = CronTrigger(hour=hour, minute=minute)

        job = self.scheduler.add_job(
            func=job_func,
            trigger=trigger,
            id=job_id,
            replace_existing=True,
            misfire_grace_time=3600,  # 容错1小时
        )

        self.jobs[job_id] = job
        logger.info(f"已添加每日任务 [{job_id}]: {hour:02d}:{minute:02d}")
        return job

    def add_interval_job(self, job_func: Callable, minutes: int = 30, job_id: str = "interval_job"):
        """添加间隔任务"""
        from apscheduler.triggers.interval import IntervalTrigger

        trigger = IntervalTrigger(minutes=minutes)
        job = self.scheduler.add_job(
            func=job_func,
            trigger=trigger,
            id=job_id,
            replace_existing=True,
        )

        self.jobs[job_id] = job
        logger.info(f"已添加间隔任务 [{job_id}]: 每 {minutes} 分钟")
        return job

    def start(self):
        """启动调度器"""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("调度器已启动")

    def stop(self):
        """停止调度器"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("调度器已停止")

    def list_jobs(self):
        """列出所有任务"""
        return self.scheduler.get_jobs()
