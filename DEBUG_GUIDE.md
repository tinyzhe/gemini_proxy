# Gemini API 调试指南

## 问题：浏览器初始化失败

如果遇到 "初始化浏览器失败: Timeout 30000ms exceeded" 错误，请按以下步骤排查：

## 解决方案

### 1. 使用可视化模式启动（推荐用于调试）

**方法 A：使用启动脚本（推荐）**

```bash
py start_api.py --show-browser
```

这会显示浏览器窗口，方便你观察发生了什么。

**方法 B：使用环境变量**

Windows (PowerShell):
```powershell
$env:HEADLESS="false"
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

Windows (CMD):
```cmd
set HEADLESS=false
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

Linux/Mac:
```bash
HEADLESS=false uvicorn api_server:app --host 0.0.0.0 --port 8000
```

### 2. 验证 Session 是否有效

```bash
# 检查 Session 文件是否存在
dir session\gemini_storage_state.json

# 如果不存在或已过期，重新登录
py login_gemini_playwright.py
```

### 3. 检查服务状态

```bash
# 健康检查
py test_api.py --health-only

# 或使用 curl
curl http://localhost:8000/api/health
```

## 启动选项

### 生产模式（无头模式）

```bash
# 方式 1：使用启动脚本
py start_api.py

# 方式 2：直接使用 uvicorn
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

### 调试模式（显示浏览器）

```bash
# 推荐：使用启动脚本
py start_api.py --show-browser

# 开发模式（自动重载 + 显示浏览器）
py start_api.py --show-browser --reload
```

### 开发模式（自动重载代码）

```bash
py start_api.py --reload
```

## 常见问题排查

### 问题 1：页面加载超时

**症状**：
```
等待页面加载...
初始化浏览器失败: Timeout 30000ms exceeded.
```

**原因**：
- Gemini 页面有持续的网络活动
- 网络连接较慢
- 页面加载策略过于严格

**解决方案**：
已在最新版本中优化：
- 使用更宽松的等待策略
- 增加容错处理
- 优先等待关键元素而不是完整页面加载

### 问题 2：Session 已过期

**症状**：
```
检测到 Session 已失效
登录状态验证失败，请重新登录
```

**解决方案**：
```bash
# 停止 API 服务（Ctrl+C）
# 重新登录
py login_gemini_playwright.py
# 重新启动服务
py start_api.py
```

### 问题 3：找不到关键元素

**症状**：
```
警告: 未找到关键元素
登录状态验证失败
```

**可能原因**：
- 页面结构发生变化
- 网络太慢，元素尚未加载
- Gemini 页面更新

**解决方案**：
1. 使用 `--show-browser` 查看实际页面状态
2. 等待更长时间后再试
3. 检查是否有网络问题

### 问题 4：Playwright 浏览器未安装

**症状**：
```
错误: Playwright 浏览器未安装
```

**解决方案**：
```bash
py -m playwright install chromium
```

## 调试技巧

### 1. 查看详细日志

服务启动时会输出详细的初始化日志：

```
Session 验证: 59 cookies, 57 有效, 关键cookies: 3
正在启动浏览器...
正在加载 Session: session/gemini_storage_state.json
正在访问: https://gemini.google.com/app
等待页面加载...
页面资源加载完成
等待关键元素出现...
找到关键元素: div[contenteditable="true"]
正在验证登录状态...
登录状态验证成功: div[contenteditable="true"]
浏览器初始化成功
```

### 2. 使用显示模式观察

```bash
py start_api.py --show-browser
```

观察浏览器：
- 页面是否正常加载
- 是否需要手动登录
- 是否有错误提示

### 3. 测试单个功能

```bash
# 只测试健康检查
py test_api.py --health-only

# 测试完整流程
py test_api.py --prompt "测试图片"
```

### 4. 检查端口占用

```bash
# Windows
netstat -ano | findstr :8000

# 如果端口被占用，更换端口
py start_api.py --port 8001
```

## 性能优化建议

### 1. 减少初始化时间

- 确保网络连接稳定
- 使用有线网络而非 WiFi
- 关闭不必要的网络代理

### 2. 提高生成速度

- 队列模式已是最优方案
- 考虑部署多个服务实例（不同端口）

### 3. 资源管理

- 定期重启服务（释放内存）
- 监控服务器资源使用
- 使用无头模式（节省资源）

## 完整的启动流程

### 第一次使用

```bash
# 1. 安装依赖
pip install -r requirements.txt
py -m playwright install chromium

# 2. 登录
py login_gemini_playwright.py

# 3. 测试启动（显示浏览器）
py start_api.py --show-browser

# 4. 测试 API
py test_api.py --health-only
```

### 日常使用

```bash
# 启动服务（无头模式）
py start_api.py

# 或直接使用 uvicorn
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

## 环境变量说明

- `HEADLESS` - 控制浏览器显示模式
  - `true` / `1` / `yes` - 无头模式（默认）
  - `false` / `0` / `no` - 显示浏览器

示例：
```bash
# Windows PowerShell
$env:HEADLESS="false"

# Windows CMD
set HEADLESS=false

# Linux/Mac
export HEADLESS=false
```

## 获取帮助

如果以上方法都无法解决问题：

1. 查看完整错误日志
2. 确认 Session 文件有效
3. 尝试重新登录
4. 检查网络连接
5. 尝试使用显示模式观察浏览器行为

## 联系支持

问题反馈时请提供：
- 完整的错误日志
- 启动命令
- Session 文件是否存在
- 网络环境信息
- 是否使用代理

