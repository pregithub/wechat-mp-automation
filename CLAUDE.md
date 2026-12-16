# CLAUDE.md

This file provides guidance to Claude Code when working with code in this repository.

## Project Overview

wechat-mp-automation is a WeChat Official Account (微信公众号) operations tool that 参考 personaOps project architecture. It provides a unified system for content planning, publishing, and analytics.

## Quick Start

```bash
# 进入项目目录
cd wechat-mp-automation

# 激活虚拟环境
source .venv/bin/activate

# 运行设置向导
python main.py --mode setup

# 交互式登录
python main.py --mode login

# 发布文章
python main.py --mode full --title "标题" --body "正文内容"

# 查看统计
python main.py --mode stats
```

## CLI Modes

| Mode | Description |
|------|-------------|
| `setup` | 首次设置向导 |
| `login` | 交互式登录公众号 |
| `full` / `publish` | 发布文章到草稿箱 |
| `stats` | 查看运营统计 |

## Architecture

### 目录结构 (参考 personaOps)

```
app/
├── publish/            # 发布模块
│   ├── base.py         # 基础驱动类
│   └── platforms/      # 平台驱动
│       └── wechat_mp/  # 微信公众号驱动
├── runtime/            # 运行时模块
│   └── pipeline.py     # 发布流水线
└── ...

data/
├── auth/               # 认证文件
└── output/             # 输出文件

logs/                   # 日志文件
```

### 核心类

- `BaseDriver` - 平台驱动基类
- `WeChatMPDriver` - 微信公众号驱动
- `ContentPipeline` - 内容发布流水线
- `CaptionSchema` - 结构化文案
- `MediaPackage` - 媒体资源包

## 关键技术

1. **bsk 浏览器自动化**: 使用 bsk 工具进行公众号后台操作
2. **Playwright**: 参考 personaOps 项目的浏览器自动化方案
3. **状态持久化**: 登录状态保存在 data/auth 目录

## 注意事项

- 公众号后台登录 token 需要手动获取
- 发布功能目前只支持保存到草稿箱
- 需要在公众号后台开启 API 权限才能使用部分功能

## Dependencies

- Python 3.x
- bsk (浏览器自动化工具)
- requests (API 调用)
- pyyaml (配置管理)

See README.md for more details.
