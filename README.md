# Link快览 - URL内容预览工具

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)

基于 wxPython + Flask 的桌面应用，用于预览和下载网络上的各种类型文件。

## ✨ 功能特性

- 🖼️ **图片预览** - 支持 JPG、PNG、WebP、GIF、SVG 等常见图片格式
- 🎬 **视频预览** - 支持 MP4、WebM、AVI、MKV 等视频格式
- 🎵 **音频播放** - 支持 MP3、WAV、FLAC、AAC 等音频格式
- 📄 **PDF 预览** - 内嵌 PDF 阅读器
- 📃 **文档预览** - 通过 Office Online 预览 Word/Excel/PPT
- 📝 **文本查看** - 支持代码高亮显示
- 📦 **批量探测** - 支持批量添加多个 URL
- 🔄 **视频转码** - 自动检测并转码 HEVC 等不兼容编码
- 💾 **一键保存** - 支持将文件保存到本地

## 🛠️ 技术栈

- **GUI**: wxPython 4.2+
- **Web 引擎**: Microsoft Edge WebView2
- **后端**: Flask 2.0+
- **网络请求**: requests
- **视频转码**: ffmpeg

## 📦 安装依赖

```bash
# 安装 Python 依赖
pip install wxpython flask requests

# 安装 ffmpeg（用于视频转码功能）
# Windows: 下载 https://ffmpeg.org/download.html 并添加到 PATH
# 或放在项目根目录下（ffmpeg.exe）
```

## 🚀 运行

```bash
python desktop_app.py
```

## 📁 项目结构

```
Link快览/
├── LICENSE              # MIT 许可证
├── README.md            # 项目说明文档
├── requirements.txt     # Python 依赖列表
├── config.py            # 配置管理模块
├── desktop_app.py       # 主应用入口
├── build.spec           # PyInstaller 打包配置
├── build.bat            # 打包脚本
└── templates/
    └── index.html       # Web 界面模板
```

## 🎯 使用方法

1. **单个添加**: 在输入框中输入 URL，点击「添加」按钮
2. **批量添加**: 切换到「批量添加」标签，每行输入一个 URL，点击「批量探测并添加」
3. **预览**: 点击左侧列表中的 URL，右侧会显示预览内容
4. **保存**: 点击「保存到本地」按钮，选择保存位置

## 🔧 配置说明

配置文件 `config.py` 包含以下主要配置项：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `FLASK_PORT` | Flask 服务端口 | 5678 |
| `MAX_DOWNLOAD_SIZE` | 最大下载大小 | 500MB |
| `TRANSCODE_TIMEOUT` | 视频转码超时时间 | 10分钟 |

## 📝 开发说明

### 打包

```bash
# 使用 PyInstaller 打包
pyinstaller build.spec
```

打包后的可执行文件位于 `dist/` 目录下。

### 注意事项

- 需要安装 Microsoft Edge WebView2 Runtime
- ffmpeg 可执行文件需单独下载（用于视频转码）

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！请查看 [CONTRIBUTING.md](CONTRIBUTING.md) 了解贡献指南。

## 📜 许可证

MIT License - 详见 [LICENSE](LICENSE) 文件

## 💝 支持与感谢

如果你觉得这个工具对你有帮助，欢迎通过以下方式支持开发者：

### 支付宝打赏

如果你觉得这个工具对你有帮助，欢迎扫码打赏支持开发者！

![支付宝收款码](https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=Alipay%20payment%20QR%20code%20with%20blue%20background%20Chinese%20style%20clean%20design&image_size=square)

### 微信打赏

微信用户可以扫码支持：

![微信收款码](https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=WeChat%20payment%20QR%20code%20with%20green%20background%20Chinese%20style%20clean%20design&image_size=square)

### 感谢

感谢所有使用和支持这个项目的用户！你的支持是我持续开发的动力。

如果项目帮到了你，欢迎：
- ⭐ 给项目点个 Star
- 📢 分享给你的朋友
- 🐛 报告 Bug 或提出建议

---

*Made with ❤️ by aking007*