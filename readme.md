# Gemini 图片生成 API 文档

基于 FastAPI 和 Playwright 的 Gemini 图片生成 API 服务，支持异步队列模式。

## 功能特性

- ✅ **异步模式**: 立即返回任务ID，通过查询接口获取结果
- ✅ **队列处理**: 支持多个请求排队执行
- ✅ **启动初始化**: 服务启动时打开浏览器并保持
- ✅ **原始 URL**: 返回谷歌图片的原始 HTTPS URL
- ✅ **RESTful API**: 标准的 REST 接口设计
- ✅ **自动文档**: 自动生成 Swagger 文档

## 项目结构

```
banana-spider-api/
├── playwright_gemini.py          # 测试版本（不要修改）
├── gemini_service.py              # Gemini 内部服务类
├── api_models.py                  # API 数据模型
├── api_server.py                  # FastAPI 应用主文件
├── login_gemini_playwright.py     # 登录脚本
├── session/                       # Session 目录
│   └── gemini_storage_state.json  # 登录状态文件
├── requirements.txt               # Python 依赖
└── API_README.md                 # 本文档
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
py -m playwright install chromium
```

### 2. 登录并保存 Session

```bash
py login_gemini_playwright.py
```

在浏览器中登录 Google 账号，然后按回车保存 Session。

### 3. 启动 API 服务

```bash
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

或者使用开发模式（自动重载）：

```bash
uvicorn api_server:app --reload
```

或者直接运行：

```bash
py api_server.py
```

### 4. 访问 API 文档

启动后访问：http://localhost:8000/docs

## API 接口说明

### 1. 提交生图任务

**POST /api/generate**

提交一个图片生成任务，立即返回任务ID。

**请求体**：

```json
{
    "prompt": "一只可爱的熊猫在吃竹子"
}
```

**响应**：

```json
{
    "task_id": "abc-123-def-456",
    "status": "pending",
    "message": "任务已提交，请通过任务ID查询状态"
}
```

**状态码**：
- `200`: 成功

**示例**：

```bash
curl -X POST http://localhost:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "一只可爱的熊猫在吃竹子"}'
```

### 2. 查询任务状态

**GET /api/task/{task_id}**

查询指定任务的状态和结果。

**路径参数**：
- `task_id`: 任务ID

**响应**：

```json
{
    "task_id": "abc-123-def-456",
    "status": "completed",
    "prompt": "一只可爱的熊猫在吃竹子",
    "image_url": "https://lh3.googleusercontent.com/...",
    "error": null,
    "created_at": "2025-11-26T10:00:00",
    "updated_at": "2025-11-26T10:02:30"
}
```

**任务状态**：
- `pending`: 等待中（在队列中）
- `processing`: 处理中（正在生成）
- `completed`: 完成（成功）
- `failed`: 失败（有错误信息）

**状态码**：
- `200`: 成功
- `404`: 任务不存在

**示例**：

```bash
curl http://localhost:8000/api/task/abc-123-def-456
```

### 3. 健康检查

**GET /api/health**

检查服务健康状态。

**响应**：

```json
{
    "status": "healthy",
    "browser_ready": true,
    "queue_size": 2,
    "message": "服务运行正常"
}
```

**示例**：

```bash
curl http://localhost:8000/api/health
```

### 4. 列出任务

**GET /api/tasks**

列出最近的任务（按创建时间倒序）。

**查询参数**：
- `limit`: 返回的任务数量（默认10）

**响应**：

```json
{
    "total": 25,
    "tasks": [
        {
            "task_id": "abc-123",
            "status": "completed",
            "prompt": "一只可爱的熊猫",
            "image_url": "https://...",
            "error": null,
            "created_at": "2025-11-26T10:00:00",
            "updated_at": "2025-11-26T10:02:30"
        }
    ]
}
```

**示例**：

```bash
curl http://localhost:8000/api/tasks?limit=5
```

## 完整使用流程

### Python 示例

```python
import requests
import time

# 1. 提交任务
response = requests.post(
    "http://localhost:8000/api/generate",
    json={"prompt": "一只可爱的熊猫在吃竹子"}
)
data = response.json()
task_id = data["task_id"]
print(f"任务已提交: {task_id}")

# 2. 轮询查询状态
while True:
    response = requests.get(f"http://localhost:8000/api/task/{task_id}")
    task = response.json()
    
    print(f"任务状态: {task['status']}")
    
    if task["status"] == "completed":
        print(f"图片生成成功！")
        print(f"图片 URL: {task['image_url']}")
        break
    elif task["status"] == "failed":
        print(f"图片生成失败: {task['error']}")
        break
    
    # 等待5秒后再次查询
    time.sleep(5)
```

### JavaScript 示例

```javascript
async function generateImage(prompt) {
    // 1. 提交任务
    const response = await fetch('http://localhost:8000/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt })
    });
    const data = await response.json();
    const taskId = data.task_id;
    console.log(`任务已提交: ${taskId}`);
    
    // 2. 轮询查询状态
    while (true) {
        const taskResponse = await fetch(`http://localhost:8000/api/task/${taskId}`);
        const task = await taskResponse.json();
        
        console.log(`任务状态: ${task.status}`);
        
        if (task.status === 'completed') {
            console.log('图片生成成功！');
            console.log(`图片 URL: ${task.image_url}`);
            return task.image_url;
        } else if (task.status === 'failed') {
            console.log(`图片生成失败: ${task.error}`);
            throw new Error(task.error);
        }
        
        // 等待5秒后再次查询
        await new Promise(resolve => setTimeout(resolve, 5000));
    }
}

// 使用
generateImage('一只可爱的熊猫在吃竹子')
    .then(url => console.log('完成:', url))
    .catch(err => console.error('错误:', err));
```

## 工作原理

### 架构图

```
客户端 → FastAPI → 任务队列 → 后台处理器 → Gemini 服务 → 浏览器
                      ↓
                  任务存储（内存）
```

### 工作流程

1. **服务启动**：
   - 初始化 Gemini 服务（启动浏览器）
   - 创建任务队列
   - 启动后台任务处理器

2. **接收请求**：
   - 生成唯一任务ID
   - 创建任务信息并存储
   - 将任务ID放入队列
   - 立即返回任务ID

3. **后台处理**：
   - 从队列中取出任务
   - 调用 Gemini 服务生成图片
   - 更新任务状态
   - 保存图片 URL

4. **查询结果**：
   - 客户端轮询查询任务状态
   - 返回任务信息和图片 URL

## 配置说明

### 修改端口

编辑 `api_server.py`：

```python
uvicorn.run(
    app,
    host="0.0.0.0",
    port=8080,  # 修改为你需要的端口
    log_level="info"
)
```

### 修改超时时间

编辑 `gemini_service.py` 中的 `generate_image_url` 方法：

```python
async def generate_image_url(self, prompt: str, wait_timeout: int = 600):
    # wait_timeout: 等待图片生成的最大时间（秒）
```

### 使用非无头模式（调试）

编辑 `api_server.py`：

```python
gemini_service = GeminiService(headless=False)  # 显示浏览器
```

## 常见问题

### 1. 服务启动失败

**错误信息**：
```
错误: Gemini 服务初始化失败
```

**解决方法**：
1. 确保已运行登录脚本：`py login_gemini_playwright.py`
2. 确保 Session 文件存在：`session/gemini_storage_state.json`
3. 确保 Playwright 浏览器已安装：`py -m playwright install chromium`

### 2. Session 过期

**错误信息**：
```
检测到 Session 已失效
```

**解决方法**：
1. 停止 API 服务（Ctrl+C）
2. 重新登录：`py login_gemini_playwright.py`
3. 重新启动 API 服务

### 3. 任务一直处于 processing 状态

**可能原因**：
- Gemini 生成速度慢
- 网络问题
- 图片检测失败

**解决方法**：
1. 等待更长时间（可能需要几分钟）
2. 检查服务器日志输出
3. 重启 API 服务

### 4. 图片 URL 无法访问

**可能原因**：
- Google 图片 URL 可能有防盗链
- URL 可能有有效期

**解决方法**：
- 在 API 层面增加图片下载和存储功能
- 立即下载图片并保存到本地

## 性能优化

### 1. 队列模式的优势

- 避免并发冲突（单个浏览器实例）
- 按顺序处理，保证稳定性
- 支持多个客户端同时提交任务

### 2. 生成时间

- 典型生成时间：30-120 秒
- 取决于网络速度和 Gemini 服务负载
- 建议客户端设置合理的超时时间

### 3. 资源占用

- 内存：约 200-500 MB（含浏览器）
- CPU：生成时约 10-30%
- 网络：取决于图片大小（通常 1-5 MB）

## 扩展功能

### 1. 添加数据库持久化

可以将任务信息存储到数据库（如 SQLite、MySQL）以实现：
- 任务持久化（服务重启不丢失）
- 任务历史查询
- 统计分析

### 2. 添加图片存储

可以在生成图片后自动下载并存储到本地或云存储：
- 本地存储：`data/img/`
- 云存储：OSS、S3 等

### 3. 添加认证

可以添加 API 认证机制：
- API Key 认证
- JWT Token 认证
- OAuth2 认证

### 4. 添加速率限制

可以添加速率限制防止滥用：
- 限制每个客户端的请求频率
- 限制队列最大长度

## 技术栈

- **FastAPI**: Web 框架
- **Playwright**: 浏览器自动化
- **Pydantic**: 数据验证
- **asyncio**: 异步编程
- **uvicorn**: ASGI 服务器

## 许可证

本项目仅供学习和研究使用。

## 支持

如有问题，请检查：
1. 服务是否正常启动
2. Session 是否有效
3. 网络连接是否正常
4. 查看服务器日志输出

