"""
API 数据模型定义
"""
from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum
from datetime import datetime


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"          # 等待中
    PROCESSING = "processing"    # 处理中
    COMPLETED = "completed"      # 完成
    FAILED = "failed"            # 失败


class GenerateRequest(BaseModel):
    """生成图片请求模型"""
    prompt: str = Field(..., description="图片生成提示词", min_length=1, max_length=1000)
    
    class Config:
        json_schema_extra = {
            "example": {
                "prompt": "一只可爱的熊猫在吃竹子"
            }
        }


class GenerateResponse(BaseModel):
    """生成图片响应模型（立即返回）"""
    task_id: str = Field(..., description="任务ID")
    status: TaskStatus = Field(..., description="任务状态")
    message: str = Field(default="任务已提交", description="提示信息")
    
    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "abc-123-def-456",
                "status": "pending",
                "message": "任务已提交"
            }
        }


class TaskResponse(BaseModel):
    """任务查询响应模型"""
    task_id: str = Field(..., description="任务ID")
    status: TaskStatus = Field(..., description="任务状态")
    prompt: str = Field(..., description="提示词")
    image_url: Optional[str] = Field(None, description="谷歌原始图片 URL")
    error: Optional[str] = Field(None, description="错误信息（如果失败）")
    created_at: str = Field(..., description="任务创建时间")
    updated_at: str = Field(..., description="任务更新时间")
    
    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "abc-123-def-456",
                "status": "completed",
                "prompt": "一只可爱的熊猫在吃竹子",
                "image_url": "https://...",
                "error": None,
                "created_at": "2025-11-26T10:00:00",
                "updated_at": "2025-11-26T10:02:30"
            }
        }


class HealthResponse(BaseModel):
    """健康检查响应模型"""
    status: str = Field(..., description="服务状态")
    browser_ready: bool = Field(..., description="浏览器是否就绪")
    queue_size: int = Field(..., description="队列中的任务数")
    message: Optional[str] = Field(None, description="附加信息")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "browser_ready": True,
                "queue_size": 2,
                "message": "服务运行正常"
            }
        }


class TaskInfo:
    """内部任务信息类（用于内存存储）"""
    def __init__(self, task_id: str, prompt: str):
        self.task_id = task_id
        self.prompt = prompt
        self.status = TaskStatus.PENDING
        self.image_url: Optional[str] = None
        self.error: Optional[str] = None
        self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()
    
    def update_status(self, status: TaskStatus, image_url: Optional[str] = None, error: Optional[str] = None):
        """更新任务状态"""
        self.status = status
        if image_url:
            self.image_url = image_url
        if error:
            self.error = error
        self.updated_at = datetime.now().isoformat()
    
    def to_response(self) -> TaskResponse:
        """转换为响应模型"""
        return TaskResponse(
            task_id=self.task_id,
            status=self.status,
            prompt=self.prompt,
            image_url=self.image_url,
            error=self.error,
            created_at=self.created_at,
            updated_at=self.updated_at
        )

