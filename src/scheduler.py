"""
定时发布任务调度器
"""

import os
import logging
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

class PublishScheduler:
    """定时发布调度器"""
    
    def __init__(self, publisher, config: dict):
        self.publisher = publisher
        self.config = config
        self.logger = logging.getLogger('Scheduler')
        self.scheduler = BlockingScheduler()
        
    def check_and_publish_pending(self):
        """检查并发布待发布文章"""
        articles_dir = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), 
            'articles', 'pending'
        )
        
        if not os.path.exists(articles_dir):
            self.logger.info("📭 暂无待发布文章")
            return
            
        # 获取所有待发布的 md 文件
        md_files = [f for f in os.listdir(articles_dir) if f.endswith('.md')]
        
        if not md_files:
            self.logger.info("📭 暂无待发布文章")
            return
            
        self.logger.info(f"📋 发现 {len(md_files)} 篇待发布文章")
        
        # 获取发布设置
        publish_config = self.config.get('publish', {})
        auto_publish = publish_config.get('immediate_publish', False)
        
        for md_file in md_files:
            md_path = os.path.join(articles_dir, md_file)
            try:
                result = self.publisher.create_article_from_file(md_path, auto_publish)
                
                if result.get('errcode') == 0:
                    # 发布成功后移动到已发布目录
                    published_dir = os.path.join(
                        os.path.dirname(articles_dir), 
                        'published'
                    )
                    os.makedirs(published_dir, exist_ok=True)
                    
                    # 添加时间戳
                    new_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{md_file}"
                    os.rename(md_path, os.path.join(published_dir, new_name))
                    
                    self.logger.info(f"✅ 已发布: {md_file}")
                else:
                    self.logger.error(f"❌ 发布失败: {md_file}, {result}")
                    
            except Exception as e:
                self.logger.error(f"❌ 处理异常: {md_file}, {e}")
                
    def daily_publish_task(self):
        """每日定时发布任务"""
        self.logger.info("⏰ 执行每日定时发布任务")
        self.check_and_publish_pending()
        
    def start(self):
        """启动调度器"""
        if not self.config.get('scheduler', {}).get('enabled', True):
            self.logger.info("⏸️ 调度器已禁用")
            return
            
        scheduler_config = self.config.get('scheduler', {})
        publish_config = self.config.get('publish', {})
        
        # 设置定时发布时间
        send_time = publish_config.get('send_time', '08:00')
        hour, minute = map(int, send_time.split(':'))
        
        # 添加每日定时任务
        self.scheduler.add_job(
            self.daily_publish_task,
            CronTrigger(hour=hour, minute=minute),
            id='daily_publish',
            name='每日定时发布'
        )
        
        # 添加间隔检查任务
        check_interval = scheduler_config.get('check_interval', 60)
        self.scheduler.add_job(
            self.check_and_publish_pending,
            IntervalTrigger(minutes=check_interval),
            id='check_pending',
            name='检查待发布文章'
        )
        
        self.logger.info(f"🚀 调度器已启动")
        self.logger.info(f"⏰ 定时发布时间: 每天 {send_time}")
        self.logger.info(f"🔄 检查间隔: {check_interval} 分钟")
        
        self.scheduler.start()
        
    def stop(self):
        """停止调度器"""
        self.scheduler.shutdown()
        self.logger.info("⏹️ 调度器已停止")
