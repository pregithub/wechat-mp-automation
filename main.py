#!/usr/bin/env python3
"""
微信公众号运营工具 - CLI 入口
参考 personaOps 项目架构

使用方式:
    python main.py --mode full --title "文章标题" --content "文章内容"
    python main.py --mode login
    python main.py --mode stats
"""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from typing import Optional

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.runtime import ContentPipeline, PipelineConfig
from app.publish.base import CaptionSchema, MediaPackage


def setup_logging(verbose: bool = False):
    """设置日志"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(PROJECT_ROOT / "logs" / "wechat_mp.log")
        ]
    )


def handle_login(args):
    """处理登录"""
    print("=" * 50)
    print("  微信公众号登录")
    print("=" * 50)
    
    config = PipelineConfig(
        platform="wechat_mp",
        account=args.account,
        mock_mode=args.mock
    )
    
    pipeline = ContentPipeline(config)
    
    if pipeline.login():
        print("\n✅ 登录成功！")
        return 0
    else:
        print("\n❌ 登录失败")
        return 1


def handle_publish(args):
    """处理发布"""
    print("=" * 50)
    print("  微信公众号发布")
    print("=" * 50)
    
    # 构建媒体包
    media_package = MediaPackage(
        title=args.title or "默认标题",
        content=args.content or "",
        cover_image=args.cover
    )
    
    # 构建文案
    caption = CaptionSchema(
        title=args.title or "默认标题",
        body=args.body or args.content or "",
        hashtags=args.hashtags.split(",") if args.hashtags else []
    )
    
    # 创建流水线
    config = PipelineConfig(
        platform="wechat_mp",
        account=args.account,
        mock_mode=args.mock
    )
    
    pipeline = ContentPipeline(config)
    
    # 执行发布
    print(f"\n📝 正在发布: {caption.title}")
    result = pipeline.publish(media_package, caption)
    
    if result.success:
        print(f"\n✅ 发布成功!")
        print(f"   Post ID: {result.post_id}")
        print(f"   URL: {result.post_url}")
        return 0
    else:
        print(f"\n❌ 发布失败: {result.error}")
        return 1


def handle_stats(args):
    """处理统计"""
    print("=" * 50)
    print("  账号统计")
    print("=" * 50)
    
    config = PipelineConfig(
        platform="wechat_mp",
        account=args.account,
        mock_mode=args.mock
    )
    
    pipeline = ContentPipeline(config)
    
    # 显示统计信息
    stats = pipeline.get_stats()
    
    print(f"\n📊 统计信息:")
    print(f"   总执行次数: {stats['total_executions']}")
    print(f"   成功次数: {stats['successful']}")
    print(f"   失败次数: {stats['failed']}")
    print(f"   成功率: {stats['success_rate']:.1%}")
    
    return 0


def handle_setup(args):
    """处理设置向导"""
    print("=" * 50)
    print("  首次设置向导")
    print("=" * 50)
    
    print("\n请选择操作:")
    print("1. 登录公众号")
    print("2. 查看当前配置")
    print("3. 退出")
    
    choice = input("\n请输入选项 (1-3): ").strip()
    
    if choice == "1":
        return handle_login(argparse.Namespace(account="default", mock=False))
    elif choice == "2":
        print("\n当前配置:")
        print("  - 公众号: 极境领航")
        print("  - 默认作者: 杨教练")
        print("  - 开启评论: 是")
        return 0
    else:
        return 0


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="微信公众号运营工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python main.py --mode login                    # 交互式登录
  python main.py --mode full --title "标题" --body "正文"  # 发布文章
  python main.py --mode stats                    # 查看统计
  python main.py --mode setup                    # 设置向导
        """
    )
    
    parser.add_argument(
        "--mode", "-m",
        choices=["full", "login", "publish", "stats", "setup"],
        default="setup",
        help="运行模式"
    )
    
    parser.add_argument("--title", "-t", help="文章标题")
    parser.add_argument("--body", "-b", help="文章正文（支持换行）")
    parser.add_argument("--content", "-c", help="文章内容（与 body 等效）")
    parser.add_argument("--hashtags", help="话题标签，逗号分隔")
    parser.add_argument("--cover", help="封面图片路径")
    
    parser.add_argument("--account", "-a", default="default", help="账号名称")
    parser.add_argument("--mock", action="store_true", help="使用模拟模式")
    parser.add_argument("--verbose", "-v", action="store_true", help="详细输出")
    
    args = parser.parse_args()
    
    # 设置日志
    setup_logging(args.verbose)
    
    # 根据模式执行
    if args.mode == "setup":
        return handle_setup(args)
    elif args.mode == "login":
        return handle_login(args)
    elif args.mode == "publish" or args.mode == "full":
        return handle_publish(args)
    elif args.mode == "stats":
        return handle_stats(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
