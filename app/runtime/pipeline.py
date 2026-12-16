"""
内容发布流水线
参考 personaOps 项目的 runtime 架构
"""

import os
import json
import logging
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from app.publish.base import BaseDriver, CaptionSchema, MediaPackage, PublishResult

logger = logging.getLogger("Pipeline")


@dataclass
class ExecutionRecord:
    """执行记录"""
    timestamp: str
    mode: str
    platform: str
    caption_title: str
    result: bool
    post_id: Optional[str] = None
    error: Optional[str] = None
    duration_ms: int = 0


@dataclass
class PipelineConfig:
    """流水线配置"""
    platform: str = "wechat_mp"
    account: str = "default"
    mock_mode: bool = True
    headless: bool = True
    
    # 发布配置
    auto_save_draft: bool = True
    auto_publish: bool = False
    
    # 内容配置
    default_author: str = "杨教练"
    enable_comment: bool = True
    
    # 文件路径
    auth_dir: str = "data/auth"
    output_dir: str = "data/output"
    log_dir: str = "logs"


class ContentPipeline:
    """
    内容发布流水线
    负责协调各个模块完成内容发布
    """
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.driver: Optional[BaseDriver] = None
        self.execution_history: List[ExecutionRecord] = []
        
        # 确保目录存在
        for dir_path in [config.auth_dir, config.output_dir, config.log_dir]:
            os.makedirs(dir_path, exist_ok=True)
    
    def _load_driver(self):
        """加载平台驱动"""
        if self.driver:
            return
        
        if self.config.platform == "wechat_mp":
            from app.publish.platforms.wechat_mp import WeChatMPDriver
            self.driver = WeChatMPDriver(
                headless=self.config.headless,
                mock_mode=self.config.mock_mode
            )
        else:
            raise ValueError(f"Unsupported platform: {self.config.platform}")
    
    def _check_login(self) -> bool:
        """检查登录状态"""
        self._load_driver()
        
        auth_file = os.path.join(
            self.config.auth_dir,
            f"{self.config.platform}_{self.config.account}.json"
        )
        
        if self.config.mock_mode:
            return True
        
        # 尝试加载 token
        token = None
        if os.path.exists(auth_file):
            try:
                with open(auth_file, 'r') as f:
                    data = json.load(f)
                    token = data.get("token")
            except:
                pass
        
        if token:
            return self.driver.login({"token": token, "account": self.config.account})
        
        return False
    
    def login(self) -> bool:
        """交互式登录"""
        self._load_driver()
        
        logger.info(f"Starting interactive login for {self.config.platform}...")
        
        try:
            result = self.driver.interactive_login(self.config.account)
            if result:
                logger.info("✅ Login successful!")
            return result
        except Exception as e:
            logger.error(f"Login failed: {e}")
            return False
    
    def publish(self, media_package: MediaPackage, caption: CaptionSchema) -> PublishResult:
        """
        发布内容
        """
        start_time = time.time()
        
        # 检查登录
        if not self._check_login():
            return PublishResult(
                success=False,
                platform=self.config.platform,
                error="Not logged in. Please run login() first."
            )
        
        # 构建认证数据
        auth_data = {
            "account": self.config.account,
            "token": None  # 从保存的文件中读取
        }
        
        # 加载 token
        auth_file = os.path.join(
            self.config.auth_dir,
            f"{self.config.platform}_{self.config.account}.json"
        )
        if os.path.exists(auth_file):
            try:
                with open(auth_file, 'r') as f:
                    data = json.load(f)
                    auth_data["token"] = data.get("token")
            except:
                pass
        
        # 执行发布
        logger.info(f"Publishing: {caption.title}")
        result = self.driver.publish(media_package, caption, auth_data)
        
        # 记录执行历史
        duration_ms = int((time.time() - start_time) * 1000)
        record = ExecutionRecord(
            timestamp=datetime.now().isoformat(),
            mode="full",
            platform=self.config.platform,
            caption_title=caption.title,
            result=result.success,
            post_id=result.post_id,
            error=result.error,
            duration_ms=duration_ms
        )
        self.execution_history.append(record)
        
        # 保存执行记录
        self._save_execution_record(record)
        
        return result
    
    def _save_execution_record(self, record: ExecutionRecord):
        """保存执行记录"""
        output_file = os.path.join(
            self.config.output_dir,
            f"execution_{record.timestamp.replace(':', '-')}.json"
        )
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "timestamp": record.timestamp,
                    "mode": record.mode,
                    "platform": record.platform,
                    "caption_title": record.caption_title,
                    "result": record.result,
                    "post_id": record.post_id,
                    "error": record.error,
                    "duration_ms": record.duration_ms
                }, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save execution record: {e}")
    
    def get_history(self) -> List[ExecutionRecord]:
        """获取执行历史"""
        return self.execution_history
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total = len(self.execution_history)
        success = sum(1 for r in self.execution_history if r.result)
        
        return {
            "total_executions": total,
            "successful": success,
            "failed": total - success,
            "success_rate": success / total if total > 0 else 0
        }


def create_pipeline(
    platform: str = "wechat_mp",
    account: str = "default",
    mock_mode: bool = True
) -> ContentPipeline:
    """创建流水线实例"""
    config = PipelineConfig(
        platform=platform,
        account=account,
        mock_mode=mock_mode
    )
    return ContentPipeline(config)
