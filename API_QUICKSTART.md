# Gemini API 快速开始

## 3 步启动 API 服务

### 1. 登录并保存 Session

```bash
py login_gemini_playwright.py
```

在浏览器中登录 Google 账号，然后按回车保存。

### 2. 启动 API 服务

**推荐方式（使用启动脚本）：**

```bash
# 生产模式（无头模式）
py start_api.py

# 调试模式（显示浏览器，方便观察）
py start_api.py --show-browser

# 开发模式（自动重载 + 显示浏览器）
py start_api.py --show-browser --reload
```

**传统方式：**

```bash
# 无头模式
uvicorn api_server:app --host 0.0.0.0 --port 8000

# 显示浏览器（Windows PowerShell）
$env:HEADLESS="false"
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

看到以下信息说明启动成功：

```
浏览器初始化成功
Gemini API 服务启动成功！
API 文档: http://localhost:8000/docs
```

**⚠️ 如果浏览器初始化失败**，请查看 `DEBUG_GUIDE.md`

### 3. 测试 API

**方法一：使用测试脚本**

```bash
py test_api.py --prompt "一只可爱的熊猫"
```

**方法二：使用 curl**

```bash
# 提交任务
curl -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "一只可爱的熊猫"}'

# 返回示例：{"task_id": "abc-123", "status": "pending", ...}

# 查询任务状态（替换 abc-123 为实际的 task_id）
curl http://localhost:8000/api/task/abc-123
```

**方法三：使用 Swagger UI**

访问：http://localhost:8000/docs

## 核心 API

### POST /api/generate - 提交生图任务

```json
请求: {"prompt": "一只可爱的熊猫"}
响应: {"task_id": "...", "status": "pending"}
```

### GET /api/task/{task_id} - 查询任务状态

```json
响应: {
  "task_id": "...",
  "status": "completed",
  "image_url": "https://...",
  "prompt": "...",
  "created_at": "...",
  "updated_at": "..."
}
```

### GET /api/health - 健康检查

```json
响应: {
  "status": "healthy",
  "browser_ready": true,
  "queue_size": 0
}
```

## 任务状态说明

- `pending` - 等待中（在队列中）
- `processing` - 处理中（正在生成）
- `completed` - 完成（成功，包含 image_url）
- `failed` - 失败（包含 error 错误信息）

## 常见问题

### Q: 服务启动失败？

**检查清单**：
1. 是否已登录：`py login_gemini_playwright.py`
2. Session 文件是否存在：`session/gemini_storage_state.json`
3. Playwright 浏览器是否安装：`py -m playwright install chromium`

### Q: 任务一直是 pending 状态？

可能原因：
- 前面有其他任务正在处理（队列模式）
- 查看服务器日志了解处理进度

### Q: 任务变成 failed 状态？

查看 error 字段了解失败原因：

```bash
curl http://localhost:8000/api/task/{task_id} | grep error
```

### Q: Session 过期了？

重新登录：

```bash
# 停止 API 服务（Ctrl+C）
py login_gemini_playwright.py
# 重新启动 API 服务
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

## 文件说明

- `gemini_service.py` - Gemini 服务（内部调用）
- `api_models.py` - 数据模型定义
- `api_server.py` - FastAPI 应用主文件
- `test_api.py` - API 测试脚本
- `API_README.md` - 详细文档

## 下一步

- 查看完整文档：`API_README.md`
- 访问 Swagger UI：http://localhost:8000/docs
- 查看 Redoc 文档：http://localhost:8000/redoc

