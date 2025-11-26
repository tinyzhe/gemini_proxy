"""
API 测试脚本
用于测试 Gemini 图片生成 API
"""
import requests
import time
import sys


def test_api(prompt: str = "一只可爱的熊猫在吃竹子", base_url: str = "http://localhost:8000"):
    """
    测试 API 完整流程
    
    Args:
        prompt: 图片生成提示词
        base_url: API 服务地址
    """
    print("=" * 60)
    print("Gemini API 测试")
    print("=" * 60)
    print(f"API 地址: {base_url}")
    print(f"提示词: {prompt}")
    print("=" * 60)
    
    # 1. 健康检查
    print("\n1. 健康检查...")
    try:
        response = requests.get(f"{base_url}/api/health", timeout=5)
        if response.status_code == 200:
            health = response.json()
            print(f"   状态: {health['status']}")
            print(f"   浏览器就绪: {health['browser_ready']}")
            print(f"   队列大小: {health['queue_size']}")
            
            if not health['browser_ready']:
                print("\n错误: 浏览器未就绪，请检查服务是否正常启动")
                return False
        else:
            print(f"   错误: 健康检查失败 (HTTP {response.status_code})")
            return False
    except requests.exceptions.ConnectionError:
        print(f"\n错误: 无法连接到 API 服务 ({base_url})")
        print("请确保 API 服务已启动:")
        print("  uvicorn api_server:app --host 0.0.0.0 --port 8000")
        return False
    except Exception as e:
        print(f"   错误: {e}")
        return False
    
    # 2. 提交生图任务
    print("\n2. 提交生图任务...")
    try:
        response = requests.post(
            f"{base_url}/api/generate",
            json={"prompt": prompt},
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            task_id = data["task_id"]
            print(f"   任务ID: {task_id}")
            print(f"   状态: {data['status']}")
        else:
            print(f"   错误: 提交任务失败 (HTTP {response.status_code})")
            print(f"   响应: {response.text}")
            return False
    except Exception as e:
        print(f"   错误: {e}")
        return False
    
    # 3. 轮询查询任务状态
    print("\n3. 查询任务状态...")
    print("   (可能需要几分钟，请耐心等待)")
    
    max_wait = 600  # 最大等待时间（秒）
    check_interval = 5  # 检查间隔（秒）
    start_time = time.time()
    last_status = None
    
    while time.time() - start_time < max_wait:
        try:
            response = requests.get(f"{base_url}/api/task/{task_id}", timeout=10)
            
            if response.status_code == 200:
                task = response.json()
                current_status = task['status']
                
                # 只在状态变化时输出
                if current_status != last_status:
                    elapsed = int(time.time() - start_time)
                    print(f"   [{elapsed}s] 状态: {current_status}")
                    last_status = current_status
                
                # 检查是否完成
                if current_status == "completed":
                    print("\n✓ 图片生成成功！")
                    print("=" * 60)
                    print(f"任务ID: {task['task_id']}")
                    print(f"提示词: {task['prompt']}")
                    print(f"图片 URL: {task['image_url']}")
                    print(f"创建时间: {task['created_at']}")
                    print(f"完成时间: {task['updated_at']}")
                    print("=" * 60)
                    return True
                
                elif current_status == "failed":
                    print("\n✗ 图片生成失败")
                    print("=" * 60)
                    print(f"任务ID: {task['task_id']}")
                    print(f"错误信息: {task['error']}")
                    print("=" * 60)
                    return False
                
                # 继续等待
                time.sleep(check_interval)
                
            elif response.status_code == 404:
                print(f"   错误: 任务不存在 ({task_id})")
                return False
            else:
                print(f"   错误: 查询任务失败 (HTTP {response.status_code})")
                return False
                
        except Exception as e:
            print(f"   错误: {e}")
            time.sleep(check_interval)
    
    # 超时
    print(f"\n✗ 超时: 任务在 {max_wait} 秒内未完成")
    print("   任务可能仍在处理中，可以稍后查询:")
    print(f"   curl {base_url}/api/task/{task_id}")
    return False


def test_health_only(base_url: str = "http://localhost:8000"):
    """仅测试健康检查"""
    print("=" * 60)
    print("健康检查")
    print("=" * 60)
    
    try:
        response = requests.get(f"{base_url}/api/health", timeout=5)
        if response.status_code == 200:
            health = response.json()
            print(f"状态: {health['status']}")
            print(f"浏览器就绪: {health['browser_ready']}")
            print(f"队列大小: {health['queue_size']}")
            print(f"消息: {health.get('message', 'N/A')}")
            return health['browser_ready']
        else:
            print(f"错误: HTTP {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print(f"错误: 无法连接到 API 服务 ({base_url})")
        return False
    except Exception as e:
        print(f"错误: {e}")
        return False


def test_list_tasks(base_url: str = "http://localhost:8000", limit: int = 5):
    """测试列出任务"""
    print("=" * 60)
    print(f"列出最近 {limit} 个任务")
    print("=" * 60)
    
    try:
        response = requests.get(f"{base_url}/api/tasks?limit={limit}", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"总任务数: {data['total']}")
            print(f"\n最近的任务:")
            
            for i, task in enumerate(data['tasks'], 1):
                print(f"\n{i}. 任务ID: {task['task_id']}")
                print(f"   状态: {task['status']}")
                print(f"   提示词: {task['prompt'][:50]}...")
                if task['image_url']:
                    print(f"   图片 URL: {task['image_url'][:80]}...")
                print(f"   创建时间: {task['created_at']}")
            
            return True
        else:
            print(f"错误: HTTP {response.status_code}")
            return False
    except Exception as e:
        print(f"错误: {e}")
        return False


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="测试 Gemini API")
    parser.add_argument("--url", default="http://localhost:8000", help="API 服务地址")
    parser.add_argument("--prompt", default="一只可爱的熊猫在吃竹子", help="图片生成提示词")
    parser.add_argument("--health-only", action="store_true", help="仅测试健康检查")
    parser.add_argument("--list-tasks", action="store_true", help="列出最近的任务")
    
    args = parser.parse_args()
    
    if args.health_only:
        success = test_health_only(args.url)
    elif args.list_tasks:
        success = test_list_tasks(args.url)
    else:
        success = test_api(args.prompt, args.url)
    
    sys.exit(0 if success else 1)

