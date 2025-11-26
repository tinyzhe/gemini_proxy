"""
Gemini 图片生成 API 服务
提供异步队列模式的图片生成接口
"""
import asyncio
import uuid
import os
from contextlib import asynccontextmanager
from typing import Dict
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from gemini_service import GeminiService
from api_models import (
    GenerateRequest,
    GenerateResponse,
    TaskResponse,
    HealthResponse,
    TaskStatus,
    TaskInfo
)


# 全局变量
gemini_service: GeminiService = None
task_queue: asyncio.Queue = None
task_storage: Dict[str, TaskInfo] = {}
background_task: asyncio.Task = None


async def task_processor():
    """
    后台任务处理器
    从队列中取出任务并处理
    """
    global gemini_service, task_queue, task_storage
    
    print("后台任务处理器已启动")
    
    while True:
        try:
            # 从队列中获取任务
            task_id = await task_queue.get()
            
            if task_id not in task_storage:
                print(f"警告: 任务 {task_id} 不存在于存储中")
                task_queue.task_done()
                continue
            
            task_info = task_storage[task_id]
            
            print(f"\n开始处理任务: {task_id}")
            print(f"提示词: {task_info.prompt}")
            
            # 更新状态为处理中
            task_info.update_status(TaskStatus.PROCESSING)
            
            try:
                # 调用 Gemini 服务生成图片
                image_url = await gemini_service.generate_image_url(task_info.prompt)
                
                if image_url:
                    # 成功
                    task_info.update_status(TaskStatus.COMPLETED, image_url=image_url)
                    print(f"任务 {task_id} 完成，图片 URL: {image_url}")
                else:
                    # 失败
                    task_info.update_status(TaskStatus.FAILED, error="未能获取图片 URL")
                    print(f"任务 {task_id} 失败：未能获取图片 URL")
                    
            except Exception as e:
                # 异常
                error_msg = f"生成图片时出错: {str(e)}"
                task_info.update_status(TaskStatus.FAILED, error=error_msg)
                print(f"任务 {task_id} 失败：{error_msg}")
            
            # 标记任务完成
            task_queue.task_done()
            
        except asyncio.CancelledError:
            print("后台任务处理器被取消")
            break
        except Exception as e:
            print(f"后台任务处理器出错: {e}")
            import traceback
            traceback.print_exc()
            await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    """
    global gemini_service, task_queue, background_task
    
    print("=" * 60)
    print("Gemini API 服务启动中...")
    print("=" * 60)
    
    # 初始化任务队列
    task_queue = asyncio.Queue()
    print("任务队列已初始化")
    
    # 初始化 Gemini 服务
    # 通过环境变量 HEADLESS 控制是否显示浏览器（调试时可设置 HEADLESS=false）
    headless_mode = os.getenv("HEADLESS", "false").lower() in ("true", "1", "yes")
    print(f"浏览器模式: {'无头模式' if headless_mode else '显示浏览器'}")
    gemini_service = GeminiService(headless=headless_mode)
    print("正在初始化 Gemini 服务...")
    
    if not await gemini_service.initialize():
        print("\n" + "=" * 60)
        print("错误: Gemini 服务初始化失败")
        print("=" * 60)
        print("请确保:")
        print("1. 已运行登录脚本: py login_gemini_playwright.py")
        print("2. Session 文件存在: session/gemini_storage_state.json")
        print("3. Playwright 浏览器已安装: py -m playwright install chromium")
        print("=" * 60)
        raise RuntimeError("Gemini 服务初始化失败")
    
    print("Gemini 服务初始化成功")
    
    # 启动后台任务处理器
    background_task = asyncio.create_task(task_processor())
    print("后台任务处理器已启动")
    
    print("=" * 60)
    print("Gemini API 服务启动成功！")
    print("API 文档: http://localhost:8000/docs")
    print("=" * 60)
    
    yield
    
    # 关闭时清理
    print("\n" + "=" * 60)
    print("Gemini API 服务关闭中...")
    print("=" * 60)
    
    # 取消后台任务
    if background_task:
        background_task.cancel()
        try:
            await background_task
        except asyncio.CancelledError:
            pass
        print("后台任务处理器已停止")
    
    # 关闭 Gemini 服务
    if gemini_service:
        await gemini_service.shutdown()
    
    print("=" * 60)
    print("Gemini API 服务已关闭")
    print("=" * 60)


# 创建 FastAPI 应用
app = FastAPI(
    title="Gemini 图片生成 API",
    description="基于 Playwright 的 Gemini 图片生成服务",
    version="1.0.0",
    lifespan=lifespan
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Root"])
async def root():
    """根路径"""
    return {
        "message": "Gemini 图片生成 API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/health"
    }


@app.post("/api/generate", response_model=GenerateResponse, tags=["Generate"])
async def generate_image(request: GenerateRequest):
    """
    提交图片生成任务
    
    - **prompt**: 图片生成提示词
    
    返回任务ID，可通过 /api/task/{task_id} 查询状态
    """
    global task_queue, task_storage
    
    # 生成唯一任务ID
    task_id = str(uuid.uuid4())
    
    # 创建任务信息
    task_info = TaskInfo(task_id=task_id, prompt=request.prompt)
    task_storage[task_id] = task_info
    
    # 添加到队列
    await task_queue.put(task_id)
    
    print(f"\n新任务已提交: {task_id}")
    print(f"提示词: {request.prompt}")
    print(f"当前队列大小: {task_queue.qsize()}")
    
    return GenerateResponse(
        task_id=task_id,
        status=TaskStatus.PENDING,
        message="任务已提交，请通过任务ID查询状态"
    )


@app.get("/api/task/{task_id}", response_model=TaskResponse, tags=["Task"])
async def get_task_status(task_id: str):
    """
    查询任务状态
    
    - **task_id**: 任务ID
    
    返回任务的详细信息，包括状态、图片URL等
    """
    global task_storage
    
    if task_id not in task_storage:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    task_info = task_storage[task_id]
    return task_info.to_response()


@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    健康检查
    
    返回服务状态、浏览器就绪状态、队列大小等信息
    """
    global gemini_service, task_queue
    
    browser_ready = gemini_service is not None and gemini_service.is_initialized
    queue_size = task_queue.qsize() if task_queue else 0
    
    status = "healthy" if browser_ready else "unhealthy"
    message = "服务运行正常" if browser_ready else "浏览器未就绪"
    
    return HealthResponse(
        status=status,
        browser_ready=browser_ready,
        queue_size=queue_size,
        message=message
    )


@app.get("/api/tasks", tags=["Task"])
async def list_tasks(limit: int = 10):
    """
    列出最近的任务
    
    - **limit**: 返回的任务数量（默认10）
    """
    global task_storage
    
    # 按创建时间倒序排序
    sorted_tasks = sorted(
        task_storage.values(),
        key=lambda t: t.created_at,
        reverse=True
    )
    
    # 限制返回数量
    tasks = sorted_tasks[:limit]
    
    return {
        "total": len(task_storage),
        "tasks": [task.to_response() for task in tasks]
    }


if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "=" * 60)
    print("启动 Gemini API 服务")
    print("=" * 60)
    print("使用方式:")
    print("  uvicorn api_server:app --host 0.0.0.0 --port 8000")
    print("  或者")
    print("  py api_server.py")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )

