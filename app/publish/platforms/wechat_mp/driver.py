"""
微信公众号发布驱动
使用 bsk 浏览器自动化
参考 personaOps xhs driver 架构
"""

import os
import time
import json
import logging
import subprocess
import re
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from app.publish.base import BaseDriver, CaptionSchema, MediaPackage, PublishResult

logger = logging.getLogger("WeChatMPDriver")

# 公众号后台 URL
WECHAT_MP_HOME_URL = "https://mp.weixin.qq.com/cgi-bin/home?t=home/index&lang=zh_CN&token={token}"
WECHAT_MP_EDITOR_URL = "https://mp.weixin.qq.com/cgi-bin/appmsg?t=appmsg_edit_v2&action=edit&isnew=1&type=10&token={token}"
WECHAT_MP_DRAFT_URL = "https://mp.weixin.qq.com/cgi-bin/draft"


class WeChatMPDriver(BaseDriver):
    """
    微信公众号发布驱动
    支持通过 bsk 浏览器自动化创建和发布文章
    """
    
    def __init__(self, headless: bool = True, mock_mode: bool = False):
        super().__init__(headless, mock_mode)
        self.token = None
        self.session_id = None
        self.tab_id = None
    
    def login(self, auth_data: Dict[str, Any]) -> bool:
        """
        验证登录状态
        auth_data 预期包含 'token' 和 'session_id'
        """
        if self.mock_mode:
            return True
        
        self.token = auth_data.get("token")
        if not self.token:
            # 尝试从认证文件读取
            auth_file = self._get_auth_path(auth_data.get("account", "default"))
            if os.path.exists(auth_file):
                try:
                    with open(auth_file, 'r') as f:
                        data = json.load(f)
                        self.token = data.get("token")
                except:
                    pass
        
        if self.token:
            logger.info(f"Verified session for WeChat MP")
            return True
        return False
    
    def _get_auth_path(self, account: str = "default") -> str:
        """获取认证文件路径"""
        project_root = Path(__file__).resolve().parents[5]
        data_dir = project_root / "data" / "auth"
        data_dir.mkdir(parents=True, exist_ok=True)
        return str(data_dir / f"wechat_mp_{account}.json")
    
    def interactive_login(self, account: str = "default") -> bool:
        """
        交互式登录 - 通过 bsk 打开浏览器让用户登录
        """
        auth_file = self._get_auth_path(account)
        
        logger.info("🧭 Opening browser for WeChat MP login...")
        
        try:
            # 使用 bsk 打开公众号首页
            result = subprocess.run(
                ["bsk", "open", "https://mp.weixin.qq.com/"],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                # 保存 token（用户登录后需要手动获取）
                print("\n" + "=" * 50)
                print("📝 Please log in to WeChat MP in the browser")
                print("   登录后在浏览器地址栏中复制 token= 后面的值")
                print("=" * 50)
                print("\n✅ Logged in? Please enter the token from URL:")
                token_input = input().strip()
                
                if token_input:
                    # 保存认证信息
                    auth_data = {
                        "token": token_input,
                        "account": account,
                        "timestamp": time.time()
                    }
                    with open(auth_file, 'w', encoding='utf-8') as f:
                        json.dump(auth_data, f, indent=2, ensure_ascii=False)
                    
                    self.token = token_input
                    logger.info(f"✅ Login successful! Token saved to: {auth_file}")
                    return True
            
            return False
        except Exception as e:
            logger.error(f"Login error: {e}")
            return False
    
    def _run_bsk_command(self, command: List[str], timeout: int = 30) -> str:
        """运行 bsk 命令"""
        try:
            result = subprocess.run(
                ["bsk"] + command,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.stdout
        except subprocess.TimeoutExpired:
            logger.error(f"bsk command timeout: {' '.join(command)}")
            return ""
        except Exception as e:
            logger.error(f"bsk command error: {e}")
            return ""
    
    def _ensure_browser_session(self, token: str) -> bool:
        """确保浏览器会话有效"""
        # 尝试打开首页并检查是否需要登录
        output = self._run_bsk_command([
            "open",
            f"https://mp.weixin.qq.com/cgi-bin/home?t=home/index&lang=zh_CN&token={token}"
        ])
        
        if "请重新登录" in output or "登录" in output:
            logger.warning("Session expired, need to re-login")
            return False
        
        return True
    
    def _fill_title(self, title: str) -> bool:
        """填写标题"""
        output = self._run_bsk_command(["click", "@e45"])
        time.sleep(0.5)
        output = self._run_bsk_command(["fill", "@e45", "--value", title])
        return "ok" in output
    
    def _fill_author(self, author: str) -> bool:
        """填写作者"""
        output = self._run_bsk_command(["click", "@e46"])
        time.sleep(0.5)
        output = self._run_bsk_command(["fill", "@e46", "--value", author])
        return "ok" in output
    
    def _import_content_via_document(self) -> bool:
        """通过文档导入功能导入内容"""
        # 点击文档导入按钮
        output = self._run_bsk_command(["click", "--selector", ".import_file"])
        time.sleep(1)
        
        # 检查是否弹出导入对话框
        output = self._run_bsk_command(["sync"])
        if "文档导入" in output:
            # TODO: 实现文件上传
            logger.info("Document import dialog opened")
            return True
        return False
    
    def _save_to_draft(self) -> bool:
        """保存到草稿箱"""
        output = self._run_bsk_command(["click", "@e84"])
        time.sleep(2)
        
        # 检查是否保存成功
        output = self._run_bsk_command(["sync"])
        if "手动保存" in output or "已保存" in output:
            return True
        return False
    
    def _get_current_draft_count(self) -> int:
        """获取当前草稿数量"""
        # 这个功能需要 API 支持
        return 0
    
    def publish(self, media_package: MediaPackage, caption: CaptionSchema, auth_data: Dict[str, Any]) -> PublishResult:
        """
        发布内容到微信公众号草稿箱
        """
        if self.mock_mode:
            logger.info(f"[MOCK] Publishing: {caption.title}")
            return PublishResult(
                success=True,
                platform="wechat_mp",
                post_id="mock_post_id",
                post_url="https://mp.weixin.qq.com/cgi-bin/draft"
            )
        
        token = auth_data.get("token") or self.token
        if not token:
            return PublishResult(
                success=False,
                platform="wechat_mp",
                error="No token provided. Please login first."
            )
        
        try:
            # 步骤 1: 打开编辑器页面
            logger.info("Opening editor...")
            output = self._run_bsk_command(["open", WECHAT_MP_EDITOR_URL.format(token=token)])
            time.sleep(3)
            
            # 步骤 2: 填写标题
            logger.info("Filling title...")
            if not self._fill_title(caption.title):
                return PublishResult(success=False, platform="wechat_mp", error="Failed to fill title")
            
            # 步骤 3: 填写作者
            logger.info("Filling author...")
            author = media_package.author if hasattr(media_package, 'author') else "杨教练"
            if not self._fill_author(author):
                return PublishResult(success=False, platform="wechat_mp", error="Failed to fill author")
            
            # 步骤 4: 导入正文内容
            logger.info("Importing content...")
            # TODO: 实现完整的文档导入或粘贴功能
            
            # 步骤 5: 保存到草稿箱
            logger.info("Saving to draft...")
            if not self._save_to_draft():
                return PublishResult(success=False, platform="wechat_mp", error="Failed to save draft")
            
            logger.info(f"✅ Article saved to draft: {caption.title}")
            return PublishResult(
                success=True,
                platform="wechat_mp",
                post_id="draft_created",
                post_url=WECHAT_MP_DRAFT_URL
            )
            
        except Exception as e:
            logger.error(f"Publish error: {e}")
            return PublishResult(success=False, platform="wechat_mp", error=str(e))
    
    def fetch_account_stats(self, auth_file: str = None) -> Dict[str, Any]:
        """获取账号统计数据（通过 API）"""
        if self.mock_mode:
            return {
                "followers": 19,
                "total_articles": 16,
                "total_views": 100,
                "success": True
            }
        
        # TODO: 通过微信公众号 API 获取统计数据
        return {"success": False, "error": "Not implemented"}
    
    def update_profile(self, profile_data: Dict[str, Any], auth_data: Dict[str, Any]) -> bool:
        """更新账号资料"""
        # TODO: 实现资料更新
        return False


# 便捷函数
def create_driver(mock_mode: bool = False) -> WeChatMPDriver:
    """创建驱动实例"""
    return WeChatMPDriver(mock_mode=mock_mode)
