"""
Gemini 登录脚本 - 使用 Playwright 手动登录并保存 Session
基于 session_spider.md 的思路，使用 storageState 保存登录状态
"""
import asyncio
import os
import json
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError


async def login_and_save_session(storage_state_path: str = "session/gemini_storage_state.json"):
    """
    手动登录 Gemini 并保存 Session
    
    Args:
        storage_state_path: storageState 保存路径
    """
    print("=" * 60)
    print("Gemini 登录脚本 - Playwright 版本")
    print("=" * 60)
    print("\n说明:")
    print("1. 浏览器将自动打开")
    print("2. 请在浏览器中手动登录您的 Google 账号")
    print("3. 登录成功后，脚本会自动保存 Session")
    print("4. 之后可以使用保存的 Session 自动登录")
    print("=" * 60)
    
    # 确保 session 目录存在
    os.makedirs(os.path.dirname(storage_state_path), exist_ok=True)
    
    # 检查 Playwright 浏览器是否已安装
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            test_browser = p.chromium.launch(headless=True)
            test_browser.close()
    except Exception as e:
        error_msg = str(e).lower()
        if "executable doesn't exist" in error_msg or "browser" in error_msg:
            print("\n" + "=" * 60)
            print("错误: Playwright 浏览器未安装")
            print("=" * 60)
            print("请先运行以下命令安装 Playwright 浏览器:")
            print("  py -m playwright install chromium")
            print("\n或者安装所有浏览器:")
            print("  py -m playwright install")
            print("=" * 60)
            return False
    
    async with async_playwright() as p:
        # 启动浏览器（有界面，方便手动登录）
        try:
            browser = await p.chromium.launch(
                headless=False,  # 有界面模式，方便手动登录
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                ]
            )
        except Exception as e:
            print("\n" + "=" * 60)
            print("启动浏览器失败")
            print("=" * 60)
            print(f"错误信息: {e}")
            print("\n可能的原因:")
            print("1. Playwright 浏览器未安装")
            print("   解决: py -m playwright install chromium")
            print("2. 端口被占用")
            print("   解决: 关闭其他可能占用端口的程序")
            print("3. 权限问题")
            print("   解决: 以管理员身份运行")
            print("=" * 60)
            return False
        
        # 创建 context（设置合理的 viewport 和 locale）
        context = await browser.new_context(
            viewport={'width': 1440, 'height': 900},
            locale='zh-CN',
            timezone_id='Asia/Shanghai',
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        
        page = await context.new_page()
        
        try:
            # 访问 Gemini 图片生成页面
            url = "https://aistudio.google.com/prompts/new_chat?model=gemini-2.5-flash-image"
            print(f"\n正在访问: {url}")
            await page.goto(url, wait_until='domcontentloaded', timeout=60000)
            
            print("\n等待页面加载...")
            await page.wait_for_load_state('networkidle', timeout=30000)
            
            # 检查当前 URL，判断是否需要登录
            current_url = page.url
            print(f"当前 URL: {current_url}")
            
            if "signin" in current_url or "accounts.google.com" in current_url:
                print("\n检测到需要登录")
                print("请在浏览器中完成登录操作...")
                print("登录完成后，请确保页面跳转到 Gemini 图片生成页面")
                print("然后按回车键继续...")
                input()
            else:
                print("\n看起来已经登录，正在验证登录状态...")
            
            # 等待用户确认登录完成
            print("\n" + "=" * 60)
            print("请确认以下内容:")
            print("1. 您已经成功登录 Google 账号")
            print("2. 页面已加载到 Gemini 图片生成界面")
            print("3. 可以看到输入框和生成按钮")
            print("=" * 60)
            input("\n确认无误后，按回车键保存 Session...")
            
            # 刷新页面状态（确保获取最新 URL）
            await page.wait_for_load_state('networkidle', timeout=10000)
            current_url = page.url
            print(f"\n当前页面 URL: {current_url}")
            
            # 更宽松的登录检测：主要依赖页面元素，而不是 URL
            # 因为 Google 的 URL 可能包含 accounts.google.com 但不是在登录页
            print("\n正在检测登录状态...")
            
            # 尝试查找登录后的页面元素（更可靠的检测方式）
            found_elements = False
            found_selectors = []
            
            try:
                # 尝试多种选择器查找登录后的元素
                selectors = [
                    'textarea[placeholder*="Enter prompt"]',
                    'textarea[placeholder*="prompt"]',
                    'textarea',
                    'button[aria-label*="Generate"]',
                    'button:has-text("Generate")',
                    '[data-testid*="prompt"]',
                    '[role="textbox"]',
                    'div[contenteditable="true"]'
                ]
                
                for selector in selectors:
                    try:
                        element = await page.wait_for_selector(selector, timeout=2000)
                        if element:
                            # 检查元素是否可见
                            is_visible = await element.is_visible()
                            if is_visible:
                                print(f"  ✓ 找到页面元素: {selector}")
                                found_selectors.append(selector)
                                found_elements = True
                    except PlaywrightTimeoutError:
                        continue
                    except Exception as e:
                        # 忽略其他错误，继续尝试
                        continue
                
                if found_elements:
                    print(f"\n✓ 登录状态验证成功！找到 {len(found_selectors)} 个页面元素")
                else:
                    print("\n⚠ 警告: 未找到预期的页面元素")
                    print("  但这可能是页面结构变化，不影响保存 Session")
                    
            except Exception as e:
                print(f"检测页面元素时出错: {e}")
                print("  将继续保存 Session（信任用户确认）")
            
            # 检查 URL（仅作为参考，不强制要求）
            is_explicit_login_page = False
            if "signin" in current_url.lower() and "/signin" in current_url.lower():
                is_explicit_login_page = True
                print(f"\n⚠ 警告: URL 显示在登录页面: {current_url}")
            else:
                # URL 可能包含 accounts.google.com 但不是在登录页（可能是 OAuth 回调等）
                if "accounts.google.com" in current_url:
                    print(f"\nℹ 信息: URL 包含 accounts.google.com（可能是 OAuth 回调，不是登录页）")
                else:
                    print(f"\n✓ URL 检查通过")
            
            # 决策逻辑：如果用户已确认登录，优先信任用户
            # 只有在明确是登录页且找不到任何元素时，才要求二次确认
            if is_explicit_login_page and not found_elements:
                print("\n" + "=" * 60)
                print("检测到可能的问题")
                print("=" * 60)
                print("URL 显示在登录页面，且未找到登录后的页面元素")
                print("\n请确认:")
                print("1. 您是否真的已经登录？")
                print("2. 页面是否已跳转到 Gemini 图片生成界面？")
                
                user_confirm = input("\n如果确定已登录，输入 'yes' 强制保存，否则按回车退出: ").strip().lower()
                if user_confirm != 'yes':
                    print("取消保存 Session")
                    await browser.close()
                    return False
                else:
                    print("根据您的确认，继续保存 Session...")
            else:
                # 找到元素或 URL 正常，直接保存
                print("\n✓ 登录状态验证通过，准备保存 Session...")
            
            # 保存 storageState
            print(f"\n正在保存 Session 到: {storage_state_path}")
            await context.storage_state(path=storage_state_path)
            
            # 验证文件是否保存成功
            if os.path.exists(storage_state_path):
                file_size = os.path.getsize(storage_state_path)
                abs_path = os.path.abspath(storage_state_path)
                print(f"Session 保存成功！")
                print(f"  文件路径: {abs_path}")
                print(f"  文件大小: {file_size} 字节")
                
                # 读取并显示一些基本信息
                try:
                    with open(storage_state_path, 'r', encoding='utf-8') as f:
                        state = json.load(f)
                        cookies_count = len(state.get('cookies', []))
                        origins_count = len(state.get('origins', []))
                        print(f"  - Cookies 数量: {cookies_count}")
                        print(f"  - Origins 数量: {origins_count}")
                except Exception as e:
                    print(f"  - 读取 Session 信息时出错: {e}")
                
                print("\n" + "=" * 60)
                print("登录完成！")
                print("=" * 60)
                print(f"\nSession 已保存到:")
                print(f"  {abs_path}")
                print("\n现在可以使用以下命令生成图片:")
                print("  py playwright_gemini.py \"你的提示词\"")
                return True
            else:
                print("\n错误: Session 文件保存失败")
                print(f"预期路径: {os.path.abspath(storage_state_path)}")
                return False
                
        except Exception as e:
            print(f"\n错误: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            # 询问是否关闭浏览器
            close = input("\n是否关闭浏览器？(y/n，默认y): ").strip().lower()
            if close != 'n':
                await browser.close()
                print("浏览器已关闭")
            else:
                print("浏览器保持打开状态")


async def main():
    """主函数"""
    import sys
    
    # 可以从命令行参数指定 storageState 路径
    storage_path = "session/gemini_storage_state.json"
    if len(sys.argv) > 1:
        storage_path = sys.argv[1]
    
    success = await login_and_save_session(storage_path)
    
    if success:
        print("\n登录脚本执行成功！")
        sys.exit(0)
    else:
        print("\n登录脚本执行失败，请检查错误信息")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

