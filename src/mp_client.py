"""
微信公众号 API 客户端
基于微信公众平台 API 实现文章管理功能
"""

import os
import json
import time
import logging
import hashlib
import base64
import requests
from urllib.parse import urlencode
from typing import Dict, List, Optional
import xml.etree.ElementTree as ET

class WeChatMPClient:
    """微信公众号 API 客户端"""
    
    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self.access_token = None
        self.token_expires_at = 0
        self.logger = logging.getLogger('MPClient')
        
    # ============== 基础接口 ==============
    
    def get_access_token(self) -> Optional[str]:
        """获取 access_token"""
        # 检查 token 是否有效
        if self.access_token and time.time() < self.token_expires_at:
            return self.access_token
            
        url = "https://api.weixin.qq.com/cgi-bin/token"
        params = {
            'grant_type': 'client_credential',
            'appid': self.app_id,
            'secret': self.app_secret
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            data = self._decode(response)
            
            if data.get('errcode') is None or data.get('errcode') == 0:
                self.access_token = data['access_token']
                self.token_expires_at = time.time() + data['expires_in'] - 300
                self.logger.info("✅ Access token 获取成功")
                return self.access_token
            else:
                self.logger.error(f"❌ 获取 access token 失败: {data}")
                return None
        except Exception as e:
            self.logger.error(f"❌ 请求失败: {e}")
            return None
            
    @staticmethod
    def _decode(response) -> Dict:
        """微信返回 Content-Type: text/plain，requests 会按 ISO-8859-1 解码导致中文乱码，
        必须显式用 UTF-8 解析响应体。"""
        return json.loads(response.content.decode('utf-8'))
    
    @staticmethod
    def _payload(data) -> bytes:
        """微信不解析请求体里的 \\uXXXX 转义，必须以 UTF-8 原文发送。"""
        return json.dumps(data, ensure_ascii=False).encode('utf-8')
    
    def _send(self, method: str, url: str, params: dict, data=None, as_json: bool = True):
        headers = {'Content-Type': 'application/json; charset=utf-8'} if as_json else None
        body = self._payload(data) if (as_json and data is not None) else data
        if method.upper() == 'GET':
            return requests.get(url, params=params, timeout=30)
        return requests.post(url, params=params, data=body, headers=headers, timeout=30)
    
    def _request(self, method: str, url: str, params=None, data=None, json=True) -> Dict:
        """通用请求方法"""
        if not self.access_token or time.time() >= self.token_expires_at:
            self.get_access_token()
            
        if params is None:
            params = {}
        params['access_token'] = self.access_token
        
        try:
            response = self._send(method, url, params, data, json)
            result = self._decode(response)
            
            if result.get('errcode') in (None, 0):
                return result
            elif result.get('errcode') == 40001:  # token 失效
                self.logger.info("🔄 Token 失效，刷新重试...")
                self.access_token = None
                self.get_access_token()
                params['access_token'] = self.access_token
                response = self._send(method, url, params, data, json)
                return self._decode(response)
            else:
                self.logger.error(f"❌ API 请求失败: {result}")
                return result
                
        except Exception as e:
            self.logger.error(f"❌ 请求异常: {e}")
            return {'errcode': -1, 'errmsg': str(e)}
    
    # ============== 草稿箱接口 ==============
    
    def create_draft(self, articles: List[Dict]) -> Dict:
        """
        新建草稿
        articles: 文章列表，每篇文章包含:
            - title: 标题
            - author: 作者
            - content: 内容 (HTML)
            - digest: 摘要
            - content_source_url: 原文链接
            - show_cover_pic: 是否显示封面
            - thumb_media_id: 封面图片素材ID
        """
        url = "https://api.weixin.qq.com/cgi-bin/draft/add"
        data = {'articles': articles}
        
        result = self._request('POST', url, data=data)
        
        if result.get('errcode') in (None, 0):
            self.logger.info(f"✅ 草稿创建成功，media_id: {result.get('media_id')}")
            return result
        else:
            self.logger.error(f"❌ 草稿创建失败: {result}")
            return result
            
    def get_draft_count(self) -> Dict:
        """获取草稿总数"""
        url = "https://api.weixin.qq.com/cgi-bin/draft/count"
        return self._request('GET', url)
        
    def get_drafts(self, offset: int = 0, count: int = 20) -> Dict:
        """获取草稿列表"""
        url = "https://api.weixin.qq.com/cgi-bin/draft/batchget"
        data = {
            'offset': offset,
            'count': count,
            'no_content': 0  # 1:不返回content, 0:返回content
        }
        return self._request('POST', url, data=data)
        
    def get_draft(self, media_id: str) -> Dict:
        """获取草稿详情"""
        url = "https://api.weixin.qq.com/cgi-bin/draft/get"
        data = {'media_id': media_id}
        return self._request('POST', url, data=data)
        
    def delete_draft(self, media_id: str) -> Dict:
        """删除草稿"""
        url = "https://api.weixin.qq.com/cgi-bin/draft/delete"
        data = {'media_id': media_id}
        return self._request('POST', url, data=data)
    
    # ============== 素材接口 ==============
    
    def upload_image(self, image_path: str) -> Dict:
        """上传图片素材"""
        url = "https://api.weixin.qq.com/cgi-bin/media/uploadimg"
        params = {'access_token': self.get_access_token()}
        
        try:
            with open(image_path, 'rb') as f:
                files = {'media': f}
                response = requests.post(url, params=params, files=files, timeout=60)
                result = self._decode(response)
                
            if result.get('errcode') in (None, 0) or result.get('url'):
                self.logger.info(f"✅ 图片上传成功: {result.get('url')}")
                return result
            else:
                self.logger.error(f"❌ 图片上传失败: {result}")
                return result
        except Exception as e:
            self.logger.error(f"❌ 图片上传异常: {e}")
            return {'errcode': -1, 'errmsg': str(e)}
            
    def upload_thumb(self, thumb_path: str) -> Dict:
        """上传封面图片素材（草稿箱 thumb_media_id 需来自永久图片素材）"""
        url = "https://api.weixin.qq.com/cgi-bin/material/add_material"
        params = {
            'access_token': self.get_access_token(),
            'type': 'image'
        }
        
        try:
            with open(thumb_path, 'rb') as f:
                files = {'media': f}
                response = requests.post(url, params=params, files=files, timeout=60)
                result = self._decode(response)
                
            if result.get('errcode') == 0 or result.get('media_id'):
                media_id = result.get('media_id') or result.get('thumb_media_id')
                result['media_id'] = media_id
                self.logger.info(f"✅ 封面上传成功, media_id: {media_id}")
                return result
            else:
                self.logger.error(f"❌ 封面上传失败: {result}")
                return result
        except Exception as e:
            self.logger.error(f"❌ 封面上传异常: {e}")
            return {'errcode': -1, 'errmsg': str(e)}
    
    # ============== 发布接口 ==============
    
    def publish(self, media_id: str, article_index: int = 0) -> Dict:
        """
        发布草稿
        media_id: 草稿media_id
        article_index: 多篇时第几篇，从0开始
        """
        url = "https://api.weixin.qq.com/cgi-bin/freepublish/submit"
        data = {
            'media_id': media_id,
            'article_index': article_index
        }
        result = self._request('POST', url, data=data)
        
        if result.get('errcode') in (None, 0):
            self.logger.info(f"✅ 发布任务提交成功: {result.get('publish_id')}")
        elif result.get('errcode') == 48001:
            self.logger.error(
                "❌ 发布接口未授权(48001)：自2025年7月起，个人主体账号已回收 freepublish 权限。"
                "草稿已就绪，请到 mp.weixin.qq.com 后台手动发布。"
            )
        else:
            self.logger.error(f"❌ 发布失败: {result}")
            
        return result
        
    def get_publish_status(self, publish_id) -> Dict:
        """查询发布任务状态"""
        url = "https://api.weixin.qq.com/cgi-bin/freepublish/get"
        data = {'publish_id': publish_id}
        return self._request('POST', url, data=data)
    
    # ============== 数据接口 ==============
    
    def get_article_stats(self, begin_date: str, end_date: str) -> Dict:
        """获取文章统计数据"""
        url = "https://api.weixin.qq.com/cgi-bin/article/wordcount"
        data = {
            'begin_date': begin_date,
            'end_date': end_date
        }
        return self._request('POST', url, data=data)
        
    def get_user_summary(self, begin_date: str, end_date: str) -> Dict:
        """获取用户增减数据"""
        url = "https://api.weixin.qq.com/cgi-bin/user/summary"
        data = {
            'begin_date': begin_date,
            'end_date': end_date
        }
        return self._request('POST', url, data=data)
        
    def get_article_list(self, offset: int = 0, count: int = 20) -> Dict:
        """获取草稿列表"""
        url = "https://api.weixin.qq.com/cgi-bin/article/list"
        data = {
            'offset': offset,
            'count': count
        }
        return self._request('POST', url, data=data)
