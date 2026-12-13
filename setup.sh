#!/bin/bash

echo "========================================"
echo "  微信公众号自动发布工具 - 安装脚本"
echo "========================================"

# 检查 Python 版本
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "📌 Python 版本: $python_version"

# 安装依赖
echo "📦 安装依赖包..."
pip3 install -r requirements.txt

echo ""
echo "========================================"
echo "  安装完成！"
echo "========================================"
echo ""
echo "下一步："
echo "1. 编辑 config/config.yaml 填入公众号凭证"
echo "2. 在 articles/pending 目录放入 Markdown 文章"
echo "3. 运行 python3 src/main.py 启动工具"
echo ""
echo "获取公众号凭证的方法："
echo "  1. 访问 https://mp.weixin.qq.com/"
echo "  2. 登录公众号后，点击「开发」- 「开发设置」"
echo "  3. 获取 AppID 和 AppSecret"
echo ""
