"""
微信公众号自动发布工具 - 主入口
"""

import os
import sys
import yaml
import logging
from logging.handlers import RotatingFileHandler

# 添加 src 目录到路径
sys.path.insert(0, os.path.dirname(__file__))

from mp_client import WeChatMPClient
from publisher import ArticlePublisher
from scheduler import PublishScheduler
from browser_publisher import BrowserPublisher

# 配置路径
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, 'config', 'config.yaml')

def load_config():
    """加载配置"""
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)
        
def setup_logging(config):
    """设置日志"""
    log_dir = os.path.join(BASE_DIR, 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = config['logging'].get('file', 'mp_publisher.log')
    if not os.path.isabs(log_file):
        log_file = os.path.join(BASE_DIR, log_file)
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # 文件日志
    handler = RotatingFileHandler(
        log_file, 
        maxBytes=config['logging']['max_bytes'],
        backupCount=config['logging']['backup_count']
    )
    handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    ))
    logger.addHandler(handler)
    
    # 控制台日志
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
    logger.addHandler(console)
    
    return logger

def test_connection(client):
    """测试连接"""
    print("\n🔍 测试微信公众号 API 连接...")
    
    token = client.get_access_token()
    if token:
        print("✅ 连接成功！")
        return True
    else:
        print("❌ 连接失败！请检查 AppID 和 AppSecret")
        return False

def main():
    """主函数"""
    print("=" * 50)
    print("  微信公众号自动发布工具")
    print("=" * 50)
    
    # 加载配置
    config = load_config()
    logger = setup_logging(config)
    logger.info("🚀 程序启动")
    
    # 检查配置
    if not config.get('app_id') or not config.get('app_secret'):
        print("\n❌ 请先配置 AppID 和 AppSecret！")
        print("   编辑 config/config.yaml 文件")
        sys.exit(1)
        
    # 创建客户端
    client = WeChatMPClient(
        app_id=config['app_id'],
        app_secret=config['app_secret']
    )
    
    # 测试连接
    if not test_connection(client):
        sys.exit(1)
    
    # 打印配置信息
    print(f"\n📋 配置信息:")
    print(f"   - 公众号: {config.get('account_name', '未设置')}")
    print(f"   - 自动发布: {config['features']['auto_publish']}")
    print(f"   - 定时发布: {config['features']['scheduled_publish']}")
    
    # 根据配置启动功能
    features = config.get('features', {})
    
    if features.get('scheduled_publish', False):
        # 启动调度器
        publisher = ArticlePublisher(client, config)
        browser_publisher = None
        if config.get('browser_publish', {}).get('enabled'):
            browser_publisher = BrowserPublisher(config)
            print(f"\n🌐 浏览器发表已启用（bsk）")
        scheduler = PublishScheduler(publisher, config, browser_publisher)
        
        print(f"\n⏰ 定时发布已启用")
        print(f"   - 发布时间: {config['publish']['send_time']}")
        print(f"   - 直接发布: {config['publish']['immediate_publish']}")
        
        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            scheduler.stop()
            logger.info("👋 程序已停止")
    else:
        print("\n⚠️ 定时发布未启用")

if __name__ == '__main__':
    main()
