# 贡献指南

感谢你有兴趣为 Link快览 项目贡献代码！请阅读以下指南，了解如何参与贡献。

## 📋 贡献流程

1. **Fork 项目** - 在 GitHub 上 Fork 本项目到你的账号
2. **克隆仓库** - 将 Fork 的仓库克隆到本地
3. **创建分支** - 基于 `main` 分支创建新分支
4. **提交更改** - 提交你的代码更改
5. **推送分支** - 将分支推送到你的 Fork
6. **创建 PR** - 在 GitHub 上创建 Pull Request

## 🔧 开发环境

```bash
# 克隆仓库
git clone https://github.com/your-username/linkpeek.git
cd linkpeek

# 创建虚拟环境
python -m venv venv
venv\Scripts\activate  # Windows
# 或
source venv/bin/activate  # macOS/Linux

# 安装依赖
pip install wxpython flask requests
```

## 📝 代码规范

- 使用 Python 3.10+ 语法
- 遵循 PEP 8 代码风格
- 使用类型注解
- 保持代码简洁清晰
- 添加必要的注释

## 🧪 测试

```bash
# 语法检查
python -m py_compile desktop_app.py config.py

# 运行应用测试
python desktop_app.py
```

## 📄 提交信息规范

请使用清晰的提交信息，格式如下：

```
<类型>: <简短描述>

<详细描述（可选）>
```

类型说明：
- `feat`: 新增功能
- `fix`: 修复 bug
- `docs`: 文档更新
- `style`: 代码格式调整
- `refactor`: 代码重构
- `test`: 测试相关
- `chore`: 构建/工具相关

示例：
```
feat: 添加批量 URL 探测功能

- 新增 api/probe_batch 接口
- 前端支持批量输入多个 URL
- 分批并发探测，每批 15 个
```

## 🤝 行为准则

请遵守 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) 中的行为准则。

## 📮 联系我们

如有问题或建议，欢迎提交 Issue 或发送邮件。

感谢你的贡献！🎉