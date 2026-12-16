"""
基础发布驱动基类
参考 personaOps 项目架构
"""

import os
import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

logger = logging.getLogger("BaseDriver")


@dataclass
class CaptionSchema:
    """结构化文案"""
    title: str
    body: str
    hashtags: List[str] = None
    
    def __post_init__(self):
        if self.hashtags is None:
            self.hashtags = []
    
    def to_string(self) -> str:
        """转换为完整文案"""
        parts = [self.title, "", self.body]
        if self.hashtags:
            parts.append("")
            parts.append(" ".join(self.hashtags))
        return "\n".join(parts)


@dataclass
class MediaPackage:
    """媒体资源包"""
    title: str
    content: str
    cover_image: Optional[str] = None
    images: List[str] = None
    videos: List[str] = None
    
    def __post_init__(self):
        if self.images is None:
            self.images = []
        if self.videos is None:
            self.videos = []


@dataclass
class PublishResult:
    """发布结果"""
    success: bool
    platform: str
    post_id: Optional[str] = None
    post_url: Optional[str] = None
    error: Optional[str] = None
    raw_response: Dict = None
    
    def __post_init__(self):
        if self.raw_response is None:
            self.raw_response = {}


class BaseDriver(ABC):
    """
    平台发布驱动基类
    所有平台驱动都应继承此类
    """
    
    def __init__(self, headless: bool = True, mock_mode: bool = False):
        self.headless = headless
        self.mock_mode = mock_mode
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    def login(self, auth_data: Dict[str, Any]) -> bool:
        """
        验证登录状态
        Args:
            auth_data: 认证数据，包含 auth_file 等
        Returns:
            bool: 是否已登录
        """
        pass
    
    @abstractmethod
    def publish(self, media_package: MediaPackage, caption: CaptionSchema, auth_data: Dict[str, Any]) -> PublishResult:
        """
        发布内容
        Args:
            media_package: 媒体资源包
            caption: 结构化文案
            auth_data: 认证数据
        Returns:
            PublishResult: 发布结果
        """
        pass
    
    def _get_auth_path(self, account: str, platform: str = "wechat_mp") -> str:
        """获取认证文件路径"""
        project_root = Path(__file__).resolve().parents[3]
        data_dir = project_root / "data" / "auth"
        data_dir.mkdir(parents=True, exist_ok=True)
        return str(data_dir / f"{platform}_{account}.json")
    
    def _auth_state_has_session(self, auth_file: str) -> bool:
        """检查认证状态文件是否包含有效会话"""
        if self.mock_mode:
            return True
        
        if not os.path.exists(auth_file):
            return False
        
        try:
            with open(auth_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            cookies = data.get("cookies", [])
            return len(cookies) > 0
        except Exception as e:
            self.logger.error(f"Error checking session in {auth_file}: {e}")
            return False
    
    def interactive_login(self, account: str = "default") -> bool:
        """
        交互式登录 - 打开浏览器让用户手动登录
        需要在子类中实现
        """
        raise NotImplementedError("Subclass must implement interactive_login")
    
    def fetch_account_stats(self, auth_file: str = None) -> Dict[str, Any]:
        """
        获取账号统计数据
        需要在子类中实现
        """
        raise NotImplementedError("Subclass must implement fetch_account_stats")
