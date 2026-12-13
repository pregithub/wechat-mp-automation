"""
微信公众号文章发布器
支持 Markdown 转 HTML，自动发布到草稿箱
"""

import os
import re
import json
import logging
import markdown
from datetime import datetime
from typing import Dict, List, Optional

class ArticlePublisher:
    """公众号文章发布器"""
    
    def __init__(self, client, config: Dict):
        self.client = client
        self.config = config
        self.logger = logging.getLogger('Publisher')
        
    def markdown_to_html(self, md_content: str) -> str:
        """将 Markdown 转换为 HTML"""
        # 扩展配置
        md = markdown.Markdown(
            extensions=['extra', 'codehilite', 'toc', 'tables', 'fenced_code']
        )
        
        # 基础转换
        html = md.convert(md_content)
        
        # 添加样式
        style = """
        <style>
            body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.6; padding: 20px; max-width: 800px; margin: 0 auto; }
            h1, h2, h3 { color: #333; margin-top: 1.5em; }
            h1 { font-size: 24px; border-bottom: 2px solid #007AFF; padding-bottom: 10px; }
            h2 { font-size: 20px; }
            h3 { font-size: 16px; }
            p { margin: 1em 0; }
            code { background: #f5f5f5; padding: 2px 6px; border-radius: 3px; font-family: monospace; }
            pre { background: #f5f5f5; padding: 15px; border-radius: 5px; overflow-x: auto; }
            pre code { background: none; padding: 0; }
            blockquote { border-left: 4px solid #007AFF; margin: 1em 0; padding-left: 15px; color: #666; }
            ul, ol { padding-left: 25px; }
            li { margin: 0.5em 0; }
            table { border-collapse: collapse; width: 100%; margin: 1em 0; }
            th, td { border: 1px solid #ddd; padding: 8px 12px; text-align: left; }
            th { background: #f5f5f5; }
            img { max-width: 100%; height: auto; border-radius: 5px; }
            a { color: #007AFF; }
            hr { border: none; border-top: 1px solid #eee; margin: 2em 0; }
        </style>
        """
        
        return f"<html><head><meta charset='utf-8'>{style}</head><body>{html}</body></html>"
    
    def _ensure_cover(self, article: Dict) -> Dict:
        """封面必填：未提供时回退到默认封面素材"""
        if article.get('thumb_media_id'):
            return article
        
        default_cover = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'assets', 'default_cover.jpg'
        )
        if not os.path.exists(default_cover):
            self.logger.error("❌ 缺少封面素材，且未找到 assets/default_cover.jpg")
            return article
        
        cache_file = os.path.join(os.path.dirname(default_cover), 'cover_cache.json')
        cached = ''
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cached = json.load(f).get('thumb_media_id', '')
            except Exception:
                cached = ''
        
        if cached:
            article['thumb_media_id'] = cached
            return article
        
        result = self.client.upload_thumb(default_cover)
        if result.get('media_id'):
            article['thumb_media_id'] = result['media_id']
            try:
                with open(cache_file, 'w', encoding='utf-8') as f:
                    json.dump({'thumb_media_id': result['media_id']}, f)
            except Exception:
                pass
        else:
            self.logger.error(f"❌ 默认封面上传失败: {result}")
        return article
    
    @staticmethod
    def _units(text: str) -> int:
        """微信按「非ASCII=2、ASCII=1」计长"""
        return sum(2 if ord(ch) > 127 else 1 for ch in (text or ''))
    
    @classmethod
    def _truncate_units(cls, text: str, max_units: int) -> str:
        """按微信计长规则截断，避免切断多字节字符"""
        text = text or ''
        if cls._units(text) <= max_units:
            return text
        out, used = [], 0
        for ch in text:
            w = 2 if ord(ch) > 127 else 1
            if used + w > max_units:
                break
            out.append(ch)
            used += w
        return ''.join(out).rstrip()
    
    def _normalize(self, article: Dict) -> Dict:
        """按微信字段长度限制规范化（实测：title≤128、digest≤240、author≤16）"""
        article['title'] = self._truncate_units(article.get('title', ''), 128)
        article['digest'] = self._truncate_units(article.get('digest', ''), 240)
        article['author'] = self._truncate_units(article.get('author', ''), 16)
        article['content_source_url'] = article.get('content_source_url', '') or ''
        article['show_cover_pic'] = int(article.get('show_cover_pic', 1) or 0)
        return article
    
    def parse_article_from_md(self, md_path: str) -> Dict:
        """从 Markdown 文件解析文章"""
        with open(md_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # 解析 YAML 头部
        defaults = self.config.get('publish', {}).get('default', {})
        article = {
            'title': '',
            'author': defaults.get('author', '杨教练'),
            'content': '',
            'digest': defaults.get('digest', ''),
            'content_source_url': defaults.get('content_source_url', ''),
            'show_cover_pic': defaults.get('show_cover_pic', 1),
            'need_open_comment': int(defaults.get('need_open_comment', 0) or 0),
            'only_fans_can_comment': int(defaults.get('only_fans_can_comment', 0) or 0),
            'thumb_media_id': ''
        }
        
        # 提取标题 (# 标题)
        title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        if title_match:
            article['title'] = title_match.group(1).strip()
            
        # 提取作者 (author: 或 ### 作者)
        author_match = re.search(r'author:\s*(.+)$', content, re.MULTILINE)
        if not author_match:
            author_match = re.search(r'^###\s+作者\s*[：:]\s*(.+)$', content, re.MULTILINE)
        if author_match:
            article['author'] = author_match.group(1).strip()
            
        # 提取摘要 (digest: 或 ### 摘要)
        digest_match = re.search(r'digest:\s*(.+)$', content, re.MULTILINE)
        if not digest_match:
            digest_match = re.search(r'^###\s+摘要\s*[：:]\s*(.+)$', content, re.MULTILINE)
        if digest_match:
            article['digest'] = digest_match.group(1).strip()
            
        # 提取封面图片 (cover: 或 ### 封面)
        cover_match = re.search(r'cover:\s*(.+)$', content, re.MULTILINE)
        if not cover_match:
            cover_match = re.search(r'^###\s+封面\s*[：:]\s*(.+)$', content, re.MULTILINE)
        if cover_match:
            cover_path = cover_match.group(1).strip()
            # 上传封面
            thumb_result = self.client.upload_thumb(cover_path)
            if thumb_result.get('media_id'):
                article['thumb_media_id'] = thumb_result.get('media_id')
                
        # 移除 YAML 头部和元信息，保留正文
        # 移除 --- 包裹的 YAML 头部
        content = re.sub(r'^---[\s\S]*?---\n', '', content)
        # 移除标题行
        content = re.sub(r'^#\s+.+\n', '', content)
        # 移除元信息
        content = re.sub(r'^author:.+\n', '', content, flags=re.MULTILINE)
        content = re.sub(r'^digest:.+\n', '', content, flags=re.MULTILINE)
        content = re.sub(r'^cover:.+\n', '', content, flags=re.MULTILINE)
        content = re.sub(r'^###\s+作者.+\n', '', content, flags=re.MULTILINE)
        content = re.sub(r'^###\s+摘要.+\n', '', content, flags=re.MULTILINE)
        content = re.sub(r'^###\s+封面.+\n', '', content, flags=re.MULTILINE)
        
        article['content'] = self.markdown_to_html(content)
        
        # 自动提取摘要（如果为空）
        if not article['digest']:
            plain_text = content.replace('#', '').replace('*', '').replace('[', '').replace(']', '')
            article['digest'] = plain_text[:120] + '...' if len(plain_text) > 120 else plain_text
            
        return article
        
    def create_article_from_file(self, md_path: str, auto_publish: bool = False) -> Dict:
        """从 Markdown 文件创建并发布文章"""
        self.logger.info(f"📄 正在处理文章: {md_path}")
        
        # 解析文章
        article = self.parse_article_from_md(md_path)
        
        # 验证必要字段
        if not article['title']:
            self.logger.error("❌ 文章缺少标题")
            return {'errcode': -1, 'errmsg': '缺少标题'}
            
        self.logger.info(f"📝 标题: {article['title']}")
        self.logger.info(f"✍️  作者: {article['author']}")
        
        # 创建草稿
        draft_result = self.client.create_draft([self._ensure_cover(self._normalize(article))])
        
        if draft_result.get('errcode') == 0:
            media_id = draft_result.get('media_id')
            self.logger.info(f"✅ 草稿创建成功: {media_id}")
            draft_result['title'] = article['title']
            draft_result['author'] = article['author']
            
            # 如果需要直接发布
            if auto_publish or self.config.get('publish', {}).get('immediate_publish', False):
                publish_result = self.client.publish(media_id)
                publish_result['title'] = article['title']
                return publish_result
                
            return draft_result
        else:
            return draft_result
            
    def create_article_from_content(self, title: str, content: str, author: str = None, 
                                     digest: str = None, cover_path: str = None) -> Dict:
        """从内容创建文章"""
        defaults = self.config.get('publish', {}).get('default', {})
        article = {
            'title': title,
            'author': author or defaults.get('author', '杨教练'),
            'content': self.markdown_to_html(content),
            'digest': digest or '',
            'content_source_url': '',
            'show_cover_pic': 1,
            'need_open_comment': int(defaults.get('need_open_comment', 0) or 0),
            'only_fans_can_comment': int(defaults.get('only_fans_can_comment', 0) or 0),
            'thumb_media_id': ''
        }
        
        # 上传封面
        if cover_path and os.path.exists(cover_path):
            thumb_result = self.client.upload_thumb(cover_path)
            if thumb_result.get('media_id'):
                article['thumb_media_id'] = thumb_result.get('media_id')
                
        # 自动生成摘要
        if not article['digest']:
            plain_text = content.replace('#', '').replace('*', '').replace('[', '').replace(']', '')
            article['digest'] = plain_text[:120] + '...' if len(plain_text) > 120 else plain_text
            
        # 创建草稿
        return self.client.create_draft([self._ensure_cover(self._normalize(article))])
        
    def batch_publish(self, articles_dir: str, auto_publish: bool = False) -> List[Dict]:
        """批量发布文章"""
        results = []
        
        # 获取所有 md 文件
        md_files = [f for f in os.listdir(articles_dir) if f.endswith('.md')]
        
        self.logger.info(f"📁 发现 {len(md_files)} 篇文章")
        
        for md_file in md_files:
            md_path = os.path.join(articles_dir, md_file)
            try:
                result = self.create_article_from_file(md_path, auto_publish)
                results.append({
                    'file': md_file,
                    'result': result
                })
            except Exception as e:
                self.logger.error(f"❌ 处理失败 {md_file}: {e}")
                results.append({
                    'file': md_file,
                    'result': {'errcode': -1, 'errmsg': str(e)}
                })
                
        return results
