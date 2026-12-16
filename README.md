# 微信公众号运营工具

> 参考 [personaOps](https://github.com/pregithub/personaOps) 项目架构开发的微信公众号运营自动化工具。

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-green.svg)](https://www.python.org/)

## 功能特性

- 📝 **内容发布**: 支持创建文章并保存到草稿箱
- 🔐 **交互式登录**: 通过 bsk 浏览器自动化完成微信登录
- 📊 **数据统计**: 查看账号运营数据
- 🎯 **标准化架构**: 参考 personaOps 的模块化设计

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置

编辑 `config/config.yaml` 文件，配置公众号 AppID 和 AppSecret：

```yaml
app_id: "your_app_id"
app_secret: "your_app_secret"
account_name: "你的公众号名称"
```

### 使用方式

```bash
# 首次设置
python main.py --mode setup

# 交互式登录
python main.py --mode login

# 发布文章
python main.py --mode full --title "文章标题" --body "文章正文"

# 查看统计
python main.py --mode stats
```

## 项目架构

```
wechat-mp-automation/
├── app/
│   ├── publish/              # 发布模块
│   │   ├── base.py          # 基础驱动类
│   │   └── platforms/       # 平台驱动
│   │       └── wechat_mp/  # 微信公众号驱动
│   └── runtime/             # 运行时模块
│       └── pipeline.py     # 发布流水线
├── config/                   # 配置文件
├── data/                     # 数据目录
│   ├── auth/                # 认证文件
│   └── output/              # 输出文件
├── logs/                     # 日志文件
├── main.py                   # CLI 入口
└── README.md
```

### 核心模块

| 模块 | 说明 |
|------|------|
| `BaseDriver` | 平台驱动基类，定义统一接口 |
| `WeChatMPDriver` | 微信公众号驱动实现 |
| `ContentPipeline` | 内容发布流水线 |
| `CaptionSchema` | 结构化文案 |
| `MediaPackage` | 媒体资源包 |

## CLI 选项

| 选项 | 说明 |
|------|------|
| `--mode setup` | 首次设置向导 |
| `--mode login` | 交互式登录 |
| `--mode full` | 发布文章到草稿箱 |
| `--mode stats` | 查看运营统计 |
| `--title, -t` | 文章标题 |
| `--body, -b` | 文章正文 |
| `--account, -a` | 账号名称 (默认: default) |
| `--mock` | 使用模拟模式 |
| `--verbose, -v` | 详细输出 |

## 使用示例

### 1. 登录公众号

```bash
python main.py --mode login
```

会打开浏览器让你扫码登录，登录后在浏览器地址栏复制 token 值输入。

### 2. 发布文章

```bash
python main.py --mode full \
  --title "女儿给妈妈做了一个AI小礼物" \
  --body "昨晚吃完饭，6岁半的女儿突然说：爸爸，我想给妈妈做个礼物..."
```

### 3. 查看统计

```bash
python main.py --mode stats
```

## 开发参考

### personaOps 项目

本项目参考 [personaOps](https://github.com/pregithub/personaOps) 项目的架构设计，包括：

- 统一的驱动基类 (`BaseDriver`)
- 流水线编排模式 (`ContentPipeline`)
- 状态持久化方案
- CLI 接口设计

### bsk 浏览器自动化

使用 bsk 工具进行公众号后台操作：

```bash
# 打开页面
bsk open "https://mp.weixin.qq.com/..."

# 点击元素
bsk click "@e45"

# 填写表单
bsk fill "@e46" --value "杨教练"
```

## 注意事项

1. **API 权限**: 部分功能需要公众号后台开启 API 权限
2. **登录状态**: token 有效期有限，需要定期重新登录
3. **草稿箱**: 当前版本只支持保存到草稿箱，不支持直接群发

## 许可证

MIT License - see LICENSE file for details.
