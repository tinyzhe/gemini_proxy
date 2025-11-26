"""
API 服务启动脚本
提供更友好的启动方式和配置选项
"""
import os
import sys
import subprocess


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="启动 Gemini API 服务")
    parser.add_argument("--port", type=int, default=8000, help="端口号（默认 8000）")
    parser.add_argument("--host", default="0.0.0.0", help="主机地址（默认 0.0.0.0）")
    parser.add_argument("--show-browser", action="store_true", help="显示浏览器（调试模式）")
    parser.add_argument("--reload", action="store_true", help="启用自动重载（开发模式）")
    
    args = parser.parse_args()
    
    # 设置环境变量
    if args.show_browser:
        os.environ["HEADLESS"] = "false"
        print("✓ 浏览器将以可见模式启动（方便调试）")
    else:
        os.environ["HEADLESS"] = "true"
        print("✓ 浏览器将以无头模式启动")
    
    print("=" * 60)
    print("Gemini API 服务启动")
    print("=" * 60)
    print(f"主机: {args.host}")
    print(f"端口: {args.port}")
    print(f"浏览器模式: {'显示' if args.show_browser else '无头'}")
    print(f"自动重载: {'启用' if args.reload else '禁用'}")
    print("=" * 60)
    print()
    print("提示:")
    print("  - API 文档: http://localhost:{}/docs".format(args.port))
    print("  - 健康检查: http://localhost:{}/api/health".format(args.port))
    print("  - 按 Ctrl+C 停止服务")
    print("=" * 60)
    print()
    
    # 构建启动命令
    cmd = [
        sys.executable, "-m", "uvicorn",
        "api_server:app",
        "--host", args.host,
        "--port", str(args.port),
    ]
    
    if args.reload:
        cmd.append("--reload")
    
    # 启动服务
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\n\n服务已停止")
    except Exception as e:
        print(f"\n\n错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

