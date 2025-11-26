"""
Gemini 图片生成脚本 - 使用 Playwright + storageState
基于 session_spider.md 的思路，实现高仿真自动化
"""
import asyncio
import base64
import os
import json
import time
from typing import Optional
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError


class PlaywrightGeminiGenerator:
    """使用 Playwright + storageState 的 Gemini 图片生成器"""
    
    def __init__(self, storage_state_path: str = "session/gemini_storage_state.json", headless: bool = False):
        """
        初始化生成器
        
        Args:
            storage_state_path: storageState 文件路径
            headless: 是否使用无头模式
        """
        self.storage_state_path = storage_state_path
        self.headless = headless
        self.playwright = None  # Playwright 实例
        self.browser = None
        self.context = None
        self.page = None
    
    async def _check_session_valid(self) -> bool:
        """检查 Session 是否有效（验证 cookies 有效性）"""
        abs_path = os.path.abspath(self.storage_state_path)
        if not os.path.exists(self.storage_state_path):
            print("\n" + "=" * 60)
            print("错误: Session 文件不存在")
            print("=" * 60)
            print(f"Session 文件路径: {abs_path}")
            print("\n请先运行登录脚本保存 Session:")
            print("  py login_gemini_playwright.py")
            print("\n登录脚本会:")
            print("  1. 打开浏览器")
            print("  2. 让您手动登录 Google 账号")
            print("  3. 自动保存 Session 到上述路径")
            print("=" * 60)
            return False
        
        # 显示 Session 文件位置
        print(f"\n找到 Session 文件: {abs_path}")
        
        # 验证 Session 文件内容
        try:
            with open(self.storage_state_path, 'r', encoding='utf-8') as f:
                state = json.load(f)
                cookies = state.get('cookies', [])
                if not cookies:
                    print("警告: Session 文件中没有 cookies")
                    return False
                
                # 检查关键 cookies 是否存在
                important_cookies = [
                    '__Secure-3PSID',
                    '__Secure-3PSIDCC',
                    '__Secure-1PSID',
                    'SID',
                    'HSID',
                    'SSID'
                ]
                
                cookie_names = [c.get('name', '') for c in cookies]
                found_important = [name for name in important_cookies if name in cookie_names]
                
                # 检查 cookies 是否过期
                current_time = time.time()
                valid_cookies = 0
                expired_cookies = 0
                
                for cookie in cookies:
                    expiry = cookie.get('expires', -1)
                    if expiry > 0:
                        if expiry > current_time:
                            valid_cookies += 1
                        else:
                            expired_cookies += 1
                    else:
                        # 没有过期时间的 cookie（session cookie）视为有效
                        valid_cookies += 1
                
                print(f"Session 文件包含 {len(cookies)} 个 cookies")
                print(f"  - 有效 cookies: {valid_cookies}")
                if expired_cookies > 0:
                    print(f"  - 已过期 cookies: {expired_cookies}")
                
                if found_important:
                    print(f"  - 找到关键 cookies: {', '.join(found_important)}")
                else:
                    print("  - 警告: 未找到关键 cookies，Session 可能无效")
                
                # 如果所有 cookies 都过期，认为 Session 无效
                if expired_cookies > 0 and valid_cookies == 0:
                    print("\n错误: 所有 cookies 已过期，Session 无效")
                    print("请重新运行登录脚本: py login_gemini_playwright.py")
                    return False
                
                return True
        except Exception as e:
            print(f"错误: 读取 Session 文件失败: {e}")
            return False
    
    async def _verify_login_status(self) -> bool:
        """验证当前登录状态（更严格的检测，适配 gemini.google.com/app）"""
        if not self.page:
            return False
        
        current_url = self.page.url
        
        # 检查是否被重定向到登录页
        if "signin" in current_url.lower() or "/signin" in current_url.lower():
            print("检测到 Session 已失效，需要重新登录")
            print("请运行: py login_gemini_playwright.py")
            return False
        
        # 尝试查找登录后的页面元素（Gemini 页面）
        try:
            # 等待页面加载（使用 load 状态，避免 networkidle 超时）
            try:
                await self.page.wait_for_load_state('load', timeout=10000)
            except Exception:
                # 如果 load 超时，继续执行
                pass
            await asyncio.sleep(2)  # 额外等待，确保页面完全渲染
            
            # 首先检查是否有登录按钮（未登录标志）
            login_button_selectors = [
                'button:has-text("Sign in")',
                'button:has-text("登录")',
                'a[href*="signin"]',
                'a:has-text("Sign in")',
                'a:has-text("登录")',
                '[data-testid*="signin"]',
                '[aria-label*="Sign in"]',
                '[aria-label*="登录"]'
            ]
            
            for selector in login_button_selectors:
                try:
                    login_btn = await self.page.query_selector(selector)
                    if login_btn:
                        is_visible = await login_btn.is_visible()
                        if is_visible:
                            print(f"检测到登录按钮（未登录标志）: {selector}")
                            print("Session 已失效，需要重新登录")
                            print("请运行: py login_gemini_playwright.py")
                            return False
                except Exception:
                    continue
            
            # 查找登录后的页面元素（Gemini 页面）
            gemini_selectors = [
                'div[contenteditable="true"]',  # Gemini 主要输入框
                'textarea[aria-label*="message"]',
                'textarea[aria-label*="Message"]',
                'button[aria-label*="Send"]',
                'button:has-text("Send")',
                '[role="textbox"]',
                'textarea'
            ]
            
            found = False
            found_selector = None
            max_retries = 3
            
            # 增加重试机制
            for retry in range(max_retries):
                for selector in gemini_selectors:
                    try:
                        element = await self.page.wait_for_selector(selector, timeout=3000)
                        if element:
                            is_visible = await element.is_visible()
                            if is_visible:
                                found_selector = selector
                                found = True
                                break
                    except PlaywrightTimeoutError:
                        continue
                
                if found:
                    break
                
                if retry < max_retries - 1:
                    print(f"未找到登录元素，重试 {retry + 1}/{max_retries}...")
                    await asyncio.sleep(2)
            
            if found:
                print(f"登录状态验证成功（找到元素: {found_selector}）")
                return True
            else:
                print("警告: 未找到预期的页面元素")
                print("当前 URL:", current_url)
                # 保存截图用于调试
                try:
                    debug_screenshot = "debug_login_status.png"
                    await self.page.screenshot(path=debug_screenshot)
                    print(f"已保存调试截图: {debug_screenshot}")
                except Exception:
                    pass
                return False  # 改为返回 False，更严格
        except Exception as e:
            print(f"验证登录状态时出错: {e}")
            # 保存截图用于调试
            try:
                debug_screenshot = "debug_login_error.png"
                await self.page.screenshot(path=debug_screenshot)
                print(f"已保存错误截图: {debug_screenshot}")
            except Exception:
                pass
            return False
    
    async def _handle_session_expired(self) -> bool:
        """
        处理 Session 失效的情况
        
        Returns:
            bool: 是否成功恢复 Session
        """
        print("\n" + "=" * 60)
        print("Session 失效处理")
        print("=" * 60)
        print("检测到 Session 已失效，需要重新登录")
        print("\n选项:")
        print("1. 手动运行登录脚本: py login_gemini_playwright.py")
        print("2. 自动尝试刷新页面（可能无效）")
        
        choice = input("\n请选择 (1/2，默认1): ").strip()
        
        if choice == '2':
            print("尝试刷新页面...")
            try:
                await self.page.reload(wait_until='networkidle', timeout=30000)
                await asyncio.sleep(3)
                if await self._verify_login_status():
                    print("刷新成功，Session 已恢复")
                    return True
            except Exception as e:
                print(f"刷新失败: {e}")
        
        print("\n请运行登录脚本重新登录:")
        print("  py login_gemini_playwright.py")
        return False
    
    async def _extract_image_from_blob(self, blob_url: str) -> Optional[str]:
        """从 blob URL 提取 base64 图片数据"""
        try:
            # 使用 evaluate 在页面上下文中获取 blob 数据
            base64_data = await self.page.evaluate("""
                async (blobUrl) => {
                    try {
                        const response = await fetch(blobUrl);
                        const blob = await response.blob();
                        return new Promise((resolve, reject) => {
                            const reader = new FileReader();
                            reader.onloadend = () => {
                                const base64 = reader.result.split(',')[1];
                                resolve(base64);
                            };
                            reader.onerror = reject;
                            reader.readAsDataURL(blob);
                        });
                    } catch (e) {
                        return null;
                    }
                }
            """, blob_url)
            return base64_data
        except Exception as e:
            print(f"从 blob URL 提取图片失败: {e}")
            return None
    
    async def _extract_image_from_canvas(self, canvas_element) -> Optional[str]:
        """从 canvas 元素提取 base64 图片数据"""
        try:
            base64_data = await canvas_element.evaluate("""
                (canvas) => {
                    try {
                        return canvas.toDataURL('image/png').split(',')[1];
                    } catch (e) {
                        return null;
                    }
                }
            """)
            return base64_data
        except Exception as e:
            print(f"从 canvas 提取图片失败: {e}")
            return None
    
    async def _extract_image_from_url(self, image_url: str) -> Optional[str]:
        """从 HTTPS URL 下载并转换为 base64"""
        try:
            print(f"正在下载图片: {image_url}")
            # 使用 Playwright 的 request 功能下载图片
            response = await self.page.request.get(image_url, timeout=30000)
            if response.ok:
                image_data = await response.body()
                base64_data = base64.b64encode(image_data).decode('utf-8')
                print(f"图片下载成功，大小: {len(image_data)} 字节")
                return base64_data
            else:
                print(f"下载图片失败: HTTP {response.status}")
                return None
        except Exception as e:
            print(f"从 URL 下载图片失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def _wait_for_image_load(self, img_element, timeout: int = 10) -> bool:
        """等待图片加载完成"""
        try:
            # 检查图片是否已加载
            is_loaded = await img_element.evaluate("""
                (img) => {
                    return img.complete && img.naturalHeight !== 0;
                }
            """)
            
            if is_loaded:
                return True
            
            # 等待 load 事件
            await img_element.wait_for_element_state('stable', timeout=timeout * 1000)
            return True
        except Exception as e:
            print(f"等待图片加载失败: {e}")
            return False
    
    async def _save_image(self, base64_data: str, image_url: str = "") -> Optional[str]:
        """
        保存图片到 data/img 目录
        
        Args:
            base64_data: base64 编码的图片数据
            image_url: 图片 URL（用于日志）
        
        Returns:
            保存的文件路径，如果失败返回 None
        """
        try:
            # 创建 data/img 目录
            img_dir = "data/img"
            os.makedirs(img_dir, exist_ok=True)
            
            # 生成文件名（使用时间戳）
            timestamp = int(time.time())
            filename = f"generated_{timestamp}.png"
            filepath = os.path.join(img_dir, filename)
            
            # 解码并保存图片
            image_bytes = base64.b64decode(base64_data)
            with open(filepath, "wb") as f:
                f.write(image_bytes)
            
            abs_path = os.path.abspath(filepath)
            print(f"图片 URL: {image_url if image_url else 'N/A'}")
            print(f"图片大小: {len(image_bytes)} 字节")
            return abs_path
        except Exception as e:
            print(f"保存图片失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def _check_folder_images(self) -> Optional[tuple]:
        """
        检查右上角文件夹中的图片
        
        Returns:
            (base64_data, image_url) 元组，如果未找到返回 None
        """
        try:
            # 查找右上角文件夹按钮
            folder_selectors = [
                'button[aria-label*="folder"]',
                'button[aria-label*="文件夹"]',
                'button[aria-label*="Files"]',
                'button[aria-label*="文件"]',
                '[data-testid*="folder"]',
                '[class*="folder"] button',
                '[class*="files"] button',
                'button[aria-label*="Open"]',
                'button[aria-label*="打开"]',
            ]
            
            folder_button = None
            for selector in folder_selectors:
                try:
                    folder_button = await self.page.query_selector(selector)
                    if folder_button:
                        is_visible = await folder_button.is_visible()
                        if is_visible:
                            print(f"找到文件夹按钮: {selector}")
                            break
                except Exception:
                    continue
            
            if folder_button:
                # 点击文件夹按钮打开文件夹
                await folder_button.click()
                await asyncio.sleep(2)  # 等待文件夹打开
                
                # 在文件夹中查找图片
                folder_image_selectors = [
                    'img[src*="data:image"]',
                    'img[src^="blob:"]',
                    'img[src^="http"]',
                    '[class*="image"] img',
                    '[class*="thumbnail"] img',
                    '[class*="preview"] img',
                ]
                
                for selector in folder_image_selectors:
                    try:
                        images = await self.page.query_selector_all(selector)
                        # 获取最新的图片（最后一个，通常是刚生成的）
                        if images:
                            for latest_img in reversed(images):  # 从最新的开始
                                try:
                                    src = await latest_img.get_attribute('src')
                                    if not src:
                                        continue
                                    
                                    # 检查图片是否可见且尺寸合理
                                    is_visible = await latest_img.is_visible()
                                    if not is_visible:
                                        continue
                                    
                                    bounding_box = await latest_img.bounding_box()
                                    if bounding_box and (bounding_box['width'] < 50 or bounding_box['height'] < 50):
                                        continue
                                    
                                    print(f"在文件夹中找到图片: {src}")
                                    
                                    # 提取图片数据
                                    base64_data = None
                                    if src.startswith('data:image'):
                                        print(f"图片 URL: {src[:200]}..." if len(src) > 200 else f"图片 URL: {src}")
                                        if 'base64,' in src:
                                            base64_data = src.split('base64,')[1]
                                        else:
                                            base64_data = src.replace('data:image/png;base64,', '').replace('data:image/jpeg;base64,', '').replace('data:image/webp;base64,', '')
                                    elif src.startswith('blob:'):
                                        print(f"图片 URL: {src}")
                                        await self._wait_for_image_load(latest_img)
                                        base64_data = await self._extract_image_from_blob(src)
                                    elif src.startswith('http'):
                                        print(f"图片 URL: {src}")
                                        await self._wait_for_image_load(latest_img)
                                        base64_data = await self._extract_image_from_url(src)
                                    
                                    if base64_data:
                                        # 关闭文件夹
                                        try:
                                            close_button = await self.page.query_selector('button[aria-label*="close"], button[aria-label*="关闭"], button[aria-label*="Close"], button[aria-label*="×"]')
                                            if close_button:
                                                await close_button.click()
                                                await asyncio.sleep(0.5)
                                        except Exception:
                                            pass
                                        return (base64_data, src)
                                except Exception:
                                    continue
                    except Exception:
                        continue
                
                # 关闭文件夹
                try:
                    close_button = await self.page.query_selector('button[aria-label*="close"], button[aria-label*="关闭"], button[aria-label*="Close"], button[aria-label*="×"]')
                    if close_button:
                        await close_button.click()
                except Exception:
                    pass
            
            return None
        except Exception as e:
            print(f"检查文件夹图片时出错: {e}")
            return None
    
    async def _check_playwright_browser(self) -> bool:
        """检查 Playwright 浏览器是否已安装"""
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                # 尝试启动浏览器来检查是否已安装
                browser = p.chromium.launch(headless=True)
                browser.close()
            return True
        except Exception as e:
            error_msg = str(e).lower()
            if "executable doesn't exist" in error_msg or "browser" in error_msg:
                print("\n" + "=" * 60)
                print("错误: Playwright 浏览器未安装")
                print("=" * 60)
                print("请运行以下命令安装 Playwright 浏览器:")
                print("  py -m playwright install chromium")
                print("\n或者安装所有浏览器:")
                print("  py -m playwright install")
                print("=" * 60)
                return False
            return True
    
    async def start_browser(self) -> bool:
        """启动浏览器并加载 Session"""
        # 检查 Session 文件
        if not await self._check_session_valid():
            return False
        
        # 检查 Playwright 浏览器是否已安装
        if not await self._check_playwright_browser():
            return False
        
        try:
            # 启动 Playwright（不使用 async with，保持实例存活）
            if self.playwright is None:
                self.playwright = await async_playwright().start()
            
            print("正在启动浏览器...")
            self.browser = await self.playwright.chromium.launch(
                headless=self.headless,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                ]
            )
            
            # 使用 storageState 创建 context（关键：复用登录状态）
            print(f"正在加载 Session: {self.storage_state_path}")
            self.context = await self.browser.new_context(
                storage_state=self.storage_state_path,  # 使用保存的 Session
                viewport={'width': 1440, 'height': 900},
                locale='zh-CN',
                timezone_id='Asia/Shanghai',
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            
            self.page = await self.context.new_page()
            
            # 访问 Gemini 页面（使用 gemini.google.com/app，风控更宽松）
            url = "https://gemini.google.com/app"
            print(f"正在访问: {url}")
            await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
            
            # 等待页面加载（使用更宽松的策略，避免 networkidle 超时）
            print("等待页面加载...")
            try:
                # 先等待 load 状态（页面资源加载完成）
                await self.page.wait_for_load_state('load', timeout=30000)
                print("页面资源加载完成")
            except Exception as e:
                print(f"等待 load 状态超时，继续执行: {e}")
            
            # 等待关键元素出现（更可靠的判断方式）
            print("等待关键元素出现...")
            key_selectors = [
                'div[contenteditable="true"]',
                'textarea[aria-label*="message"]',
                'textarea[aria-label*="Message"]',
                'button[aria-label*="Send"]',
                '[role="textbox"]',
                'textarea'
            ]
            
            element_found = False
            for selector in key_selectors:
                try:
                    await self.page.wait_for_selector(selector, timeout=10000)
                    print(f"找到关键元素: {selector}")
                    element_found = True
                    break
                except PlaywrightTimeoutError:
                    continue
            
            if not element_found:
                print("警告: 未找到关键元素，但继续执行...")
            
            # 额外等待，确保页面完全渲染
            await asyncio.sleep(2)
            
            # 验证登录状态
            print("正在验证登录状态...")
            if not await self._verify_login_status():
                print("\n" + "=" * 60)
                print("登录状态验证失败")
                print("=" * 60)
                print("可能的原因:")
                print("1. Session 已过期")
                print("2. 需要重新登录")
                print("3. 页面加载不完整")
                print("\n解决方案:")
                print("请运行登录脚本重新登录:")
                print("  py login_gemini_playwright.py")
                print("=" * 60)
                # 尝试处理 Session 失效
                if not await self._handle_session_expired():
                    return False
            
            print("浏览器启动成功，Session 已加载")
            return True
                
        except Exception as e:
            print("\n" + "=" * 60)
            print("启动浏览器失败")
            print("=" * 60)
            print(f"错误信息: {e}")
            print("\n可能的原因:")
            print("1. Playwright 浏览器未安装")
            print("   解决: py -m playwright install chromium")
            print("2. 端口被占用（通常不需要关闭本地浏览器）")
            print("   解决: 检查是否有其他程序占用端口")
            print("3. 权限问题")
            print("   解决: 以管理员身份运行")
            print("=" * 60)
            import traceback
            traceback.print_exc()
            return False
    
    async def generate_image(self, prompt: str, wait_timeout: int = 300) -> Optional[str]:
        """
        生成图片并返回 base64 数据
        
        Args:
            prompt: 图片生成提示词
            wait_timeout: 等待图片生成的最大时间（秒）
        
        Returns:
            base64 编码的图片数据，如果失败返回 None
        """
        if not self.page:
            print("错误: 浏览器未启动，请先调用 start_browser()")
            return None
        
        try:
            print(f"\n开始生成图片，提示词: {prompt[:50]}...")
            
            # 切换到生成图片模式（点击对话框左边第二个按钮）
            print("正在切换到生成图片模式...")
            try:
                # 查找对话框左侧的按钮组（第二个按钮通常是图片生成模式）
                # 先尝试找到按钮容器
                button_container_selectors = [
                    'div[class*="toolbar"]',
                    'div[class*="sidebar"]',
                    'div[class*="panel"]',
                    'div[class*="mode"]',
                    'div[class*="button-group"]',
                    '[role="toolbar"]',
                    '[role="group"]',
                ]
                
                mode_button = None
                
                # 方法1: 通过按钮容器查找第二个按钮
                for container_selector in button_container_selectors:
                    try:
                        containers = await self.page.query_selector_all(container_selector)
                        for container in containers:
                            buttons = await container.query_selector_all('button, [role="button"]')
                            if len(buttons) >= 2:
                                # 选择第二个按钮
                                candidate = buttons[1]
                                is_visible = await candidate.is_visible()
                                if is_visible:
                                    # 检查按钮文本或aria-label
                                    btn_text = await candidate.inner_text()
                                    aria_label = await candidate.get_attribute('aria-label') or ''
                                    if 'image' in btn_text.lower() or '图片' in btn_text or 'image' in aria_label.lower() or '图片' in aria_label:
                                        mode_button = candidate
                                        print(f"找到图片模式按钮: {btn_text or aria_label}")
                                        break
                                    # 如果第二个按钮没有明确标识，也尝试点击（可能是位置固定的）
                                    elif not mode_button:
                                        mode_button = candidate
                                        print(f"找到对话框左侧第二个按钮（位置）")
                            if mode_button:
                                break
                        if mode_button:
                            break
                    except Exception:
                        continue
                
                # 方法2: 直接查找所有按钮，选择第二个
                if not mode_button:
                    try:
                        # 查找对话框区域的所有按钮
                        dialog_buttons = await self.page.query_selector_all('div[class*="chat"], div[class*="conversation"], div[class*="dialog"] button, [role="button"]')
                        # 过滤可见的按钮
                        visible_buttons = []
                        for btn in dialog_buttons:
                            try:
                                if await btn.is_visible():
                                    visible_buttons.append(btn)
                            except Exception:
                                continue
                        
                        if len(visible_buttons) >= 2:
                            mode_button = visible_buttons[1]
                            print("找到对话框左侧第二个按钮（通过位置）")
                    except Exception:
                        pass
                
                # 方法3: 通过文本或aria-label查找
                if not mode_button:
                    mode_button_selectors = [
                        'button[aria-label*="Image"]',
                        'button[aria-label*="图片"]',
                        'button[aria-label*="Generate image"]',
                        'button[aria-label*="生成图片"]',
                        '[data-testid*="image"]',
                        '[role="button"]:has-text("Image")',
                        '[role="button"]:has-text("图片")',
                    ]
                    
                    for selector in mode_button_selectors:
                        try:
                            btn = await self.page.query_selector(selector)
                            if btn and await btn.is_visible():
                                mode_button = btn
                                print(f"找到图片模式按钮: {selector}")
                                break
                        except Exception:
                            continue
                
                if mode_button:
                    await mode_button.click()
                    print("已切换到生成图片模式")
                    await asyncio.sleep(2)  # 等待模式切换完成
                else:
                    print("警告: 未找到模式切换按钮，继续执行（可能已在图片模式）")
            except Exception as e:
                print(f"切换模式时出错，继续执行: {e}")
            
            # 高仿真操作：查找输入框（适配 Gemini 页面）
            print("正在查找提示词输入框...")
            prompt_selectors = [
                # Gemini 页面常用的选择器
                "div[contenteditable='true']",  # Gemini 主要使用 contenteditable
                "textarea[aria-label*='message']",
                "textarea[aria-label*='Message']",
                "textarea[aria-label*='prompt']",
                "[role='textbox']",
                "textarea[placeholder*='Enter']",
                "textarea[placeholder*='Type']",
                "textarea",  # 通用选择器
            ]
            
            prompt_input = None
            for selector in prompt_selectors:
                try:
                    prompt_input = await self.page.wait_for_selector(selector, timeout=5000)
                    if prompt_input:
                        print(f"找到输入框: {selector}")
                        break
                except PlaywrightTimeoutError:
                    continue
            
            if not prompt_input:
                print("错误: 未找到提示词输入框")
                return None
            
            # 高仿真操作：点击输入框，然后使用 type() 模拟真人输入
            print("正在输入提示词...")
            await prompt_input.click()
            await asyncio.sleep(0.3)  # 模拟人停顿
            
            # 清空输入框（适配 contenteditable 和 textarea）
            try:
                if await prompt_input.evaluate('el => el.tagName === "DIV"'):
                    # contenteditable div
                    await prompt_input.evaluate('el => el.textContent = ""')
                else:
                    # textarea
                    await prompt_input.fill('')
            except Exception:
                # 备用方法
                await prompt_input.fill('')
            
            await asyncio.sleep(0.2)
            
            # 使用 type() 而不是 fill()，模拟真人输入（带延迟）
            await prompt_input.type(prompt, delay=50)  # 每个字符延迟 50ms
            await asyncio.sleep(0.5)  # 输入完成后停顿
            
            # 高仿真操作：查找发送按钮（Gemini 页面使用 Send 按钮）
            print("正在查找发送按钮...")
            generate_selectors = [
                'button[aria-label*="Send"]',
                'button[aria-label*="发送"]',
                'button[data-testid*="send"]',
                'button:has-text("Send")',
                'button:has-text("发送")',
                'button[type="submit"]',
                # 备用选择器
                'button[aria-label*="Generate"]',
                'button:has-text("Generate")',
            ]
            
            generate_button = None
            for selector in generate_selectors:
                try:
                    generate_button = await self.page.wait_for_selector(selector, timeout=5000)
                    if generate_button:
                        print(f"找到生成按钮: {selector}")
                        break
                except PlaywrightTimeoutError:
                    continue
            
            if not generate_button:
                print("错误: 未找到生成按钮")
                return None
            
            # 高仿真操作：点击按钮前停顿
            await asyncio.sleep(0.3)
            print("点击生成按钮...")
            await generate_button.click()
            
            # 等待图片生成（轮询检测）
            print("等待图片生成...")
            max_wait = wait_timeout
            start_time = time.time()
            last_check_time = start_time
            check_count = 0
            
            # 检测生成进度指示器
            loading_selectors = [
                '[class*="loading"]',
                '[class*="spinner"]',
                '[class*="progress"]',
                '[aria-label*="Loading"]',
                '[aria-label*="生成中"]',
                '[data-testid*="loading"]'
            ]
            
            while time.time() - start_time < max_wait:
                check_count += 1
                elapsed = time.time() - start_time
                
                # 每10秒输出一次进度
                if time.time() - last_check_time >= 10:
                    print(f"  已等待 {int(elapsed)} 秒，继续检测...")
                    last_check_time = time.time()
                
                # 检查是否还在生成中
                is_loading = False
                for selector in loading_selectors:
                    try:
                        loading_elem = await self.page.query_selector(selector)
                        if loading_elem and await loading_elem.is_visible():
                            is_loading = True
                            break
                    except Exception:
                        continue
                
                # 查找生成的图片（增强版：支持多种格式）
                # 1. 查找 base64 图片
                image_selectors = [
                    'img[src*="data:image"]',
                    'img[src^="data:image/png"]',
                    'img[src^="data:image/jpeg"]',
                    'img[src^="data:image/webp"]',
                    '[class*="message"] img',
                    '[class*="response"] img',
                    '[class*="content"] img',
                    'img[alt*="Generated image"]',
                    'img[alt*="generated"]',
                ]
                
                for selector in image_selectors:
                    try:
                        images = await self.page.query_selector_all(selector)
                        for img in images:
                            try:
                                src = await img.get_attribute('src')
                                if not src:
                                    continue
                                
                                # 检查图片是否可见
                                is_visible = await img.is_visible()
                                if not is_visible:
                                    continue
                                
                                # 检查图片尺寸，过滤掉太小的图标
                                bounding_box = await img.bounding_box()
                                if bounding_box:
                                    if bounding_box['width'] < 50 or bounding_box['height'] < 50:
                                        continue
                                
                                base64_data = None
                                
                                # 处理 base64 图片
                                if src.startswith('data:image'):
                                    print(f"找到 base64 图片（在对话框中）")
                                    print(f"图片 URL: {src[:200]}..." if len(src) > 200 else f"图片 URL: {src}")
                                    if 'base64,' in src:
                                        base64_data = src.split('base64,')[1]
                                    else:
                                        base64_data = src.replace('data:image/png;base64,', '').replace('data:image/jpeg;base64,', '').replace('data:image/webp;base64,', '')
                                
                                # 处理 blob URL 图片
                                elif src.startswith('blob:'):
                                    print(f"找到 blob URL 图片（在对话框中）: {src}")
                                    await self._wait_for_image_load(img)
                                    base64_data = await self._extract_image_from_blob(src)
                                
                                # 处理 HTTPS URL 图片
                                elif src.startswith('http://') or src.startswith('https://'):
                                    print(f"找到 URL 图片（在对话框中）: {src}")
                                    await self._wait_for_image_load(img)
                                    base64_data = await self._extract_image_from_url(src)
                                
                                if base64_data:
                                    print("图片生成成功！")
                                    # 保存图片到 data/img 目录
                                    image_url = src
                                    saved_path = await self._save_image(base64_data, image_url)
                                    if saved_path:
                                        print(f"图片已保存到: {saved_path}")
                                    return base64_data
                            except Exception as e:
                                continue
                    except Exception:
                        continue
                
                # 2. 查找 canvas 元素
                try:
                    canvases = await self.page.query_selector_all('canvas')
                    for canvas in canvases:
                        try:
                            is_visible = await canvas.is_visible()
                            if is_visible:
                                bounding_box = await canvas.bounding_box()
                                if bounding_box and bounding_box['width'] > 50 and bounding_box['height'] > 50:
                                    print("找到 canvas 图片，正在提取...")
                                    base64_data = await self._extract_image_from_canvas(canvas)
                                    if base64_data:
                                        print("图片生成成功！（从 canvas 获取）")
                                        saved_path = await self._save_image(base64_data, "canvas")
                                        if saved_path:
                                            print(f"图片已保存到: {saved_path}")
                                        return base64_data
                        except Exception:
                            continue
                except Exception:
                    pass
                
                # 3. 查找背景图片（通过 CSS）
                try:
                    # 查找可能包含背景图片的元素
                    bg_elements = await self.page.query_selector_all('[style*="background-image"], [class*="image"], [class*="picture"]')
                    for elem in bg_elements:
                        try:
                            style = await elem.get_attribute('style')
                            if style and 'background-image' in style:
                                # 提取 URL
                                import re
                                url_match = re.search(r'url\(["\']?([^"\']+)["\']?\)', style)
                                if url_match:
                                    bg_url = url_match.group(1)
                                    base64_data = None
                                    if bg_url.startswith('data:image'):
                                        print("找到背景 base64 图片")
                                        if 'base64,' in bg_url:
                                            base64_data = bg_url.split('base64,')[1]
                                    elif bg_url.startswith('http'):
                                        print(f"找到背景 URL 图片: {bg_url}")
                                        base64_data = await self._extract_image_from_url(bg_url)
                                    
                                    if base64_data:
                                        saved_path = await self._save_image(base64_data, bg_url)
                                        if saved_path:
                                            print(f"图片已保存到: {saved_path}")
                                        return base64_data
                        except Exception:
                            continue
                except Exception:
                    pass
                
                # 4. 检查右上角文件夹中的图片
                try:
                    folder_result = await self._check_folder_images()
                    if folder_result:
                        base64_data, image_url = folder_result
                        print("图片生成成功！（从文件夹获取）")
                        print(f"图片 URL: {image_url}")
                        saved_path = await self._save_image(base64_data, image_url)
                        if saved_path:
                            print(f"图片已保存到: {saved_path}")
                        return base64_data
                except Exception as e:
                    print(f"检查文件夹图片时出错: {e}")
                
                # 5. 检查 iframe 中的图片
                try:
                    iframes = await self.page.query_selector_all('iframe')
                    for iframe in iframes:
                        try:
                            iframe_content = await iframe.content_frame()
                            if iframe_content:
                                iframe_images = await iframe_content.query_selector_all('img')
                                for img in iframe_images:
                                    src = await img.get_attribute('src')
                                    if src and (src.startswith('data:image') or src.startswith('blob:') or src.startswith('http')):
                                        is_visible = await img.is_visible()
                                        if is_visible:
                                            base64_data = None
                                            if src.startswith('data:image'):
                                                if 'base64,' in src:
                                                    base64_data = src.split('base64,')[1]
                                            elif src.startswith('blob:'):
                                                base64_data = await self._extract_image_from_blob(src)
                                            elif src.startswith('http'):
                                                base64_data = await self._extract_image_from_url(src)
                                            
                                            if base64_data:
                                                print("图片生成成功！（从 iframe 获取）")
                                                print(f"图片 URL: {src}")
                                                saved_path = await self._save_image(base64_data, src)
                                                if saved_path:
                                                    print(f"图片已保存到: {saved_path}")
                                                return base64_data
                        except Exception:
                            continue
                except Exception:
                    pass
                
                # 检查错误信息
                try:
                    error_selectors = [
                        '[data-test-id="error-message"]',
                        '.error',
                        '[role="alert"]',
                        '[class*="error"]'
                    ]
                    for selector in error_selectors:
                        error_elem = await self.page.query_selector(selector)
                        if error_elem:
                            error_text = await error_elem.inner_text()
                            if error_text:
                                print(f"检测到错误信息: {error_text}")
                except Exception:
                    pass
                
                # 等待一段时间后再次检查
                await asyncio.sleep(2)
            
            # 超时后保存调试信息
            print(f"\n等待图片生成超时（{max_wait}秒）")
            print("正在保存调试信息...")
            try:
                debug_screenshot = f"debug_image_timeout_{int(time.time())}.png"
                await self.page.screenshot(path=debug_screenshot, full_page=True)
                print(f"已保存调试截图: {debug_screenshot}")
                
                # 输出所有图片元素信息
                all_images = await self.page.query_selector_all('img, canvas')
                print(f"\n找到 {len(all_images)} 个图片/画布元素:")
                for i, elem in enumerate(all_images[:10]):  # 只显示前10个
                    try:
                        tag = await elem.evaluate('el => el.tagName')
                        src = await elem.get_attribute('src') if tag == 'IMG' else None
                        is_visible = await elem.is_visible()
                        bbox = await elem.bounding_box()
                        print(f"  {i+1}. {tag} - visible: {is_visible}, src: {src[:50] if src else 'N/A'}...")
                        if bbox:
                            print(f"     尺寸: {bbox['width']}x{bbox['height']}")
                    except Exception:
                        pass
            except Exception as e:
                print(f"保存调试信息失败: {e}")
            
            return None
            
        except Exception as e:
            print(f"生成图片时出错: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def close(self):
        """关闭浏览器和 Playwright 实例"""
        if self.page:
            await self.page.close()
            self.page = None
        if self.context:
            await self.context.close()
            self.context = None
        if self.browser:
            await self.browser.close()
            self.browser = None
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None
        print("浏览器已关闭")


async def main():
    """主函数"""
    import sys
    
    # 解析命令行参数
    headless = '--headless' in sys.argv
    storage_path = "session/gemini_storage_state.json"
    abs_storage_path = os.path.abspath(storage_path)
    
    # 显示 Session 文件位置
    print("=" * 60)
    print("Gemini 图片生成工具 - Playwright 版本")
    print("=" * 60)
    print(f"Session 文件路径: {abs_storage_path}")
    
    # 检查 Session 文件是否存在
    if not os.path.exists(storage_path):
        print(f"\n[警告] Session 文件不存在")
        print("请先运行登录脚本:")
        print("  py login_gemini_playwright.py")
        print("\n登录脚本会保存 Session 到上述路径")
        sys.exit(1)
    
    # 获取 prompt
    if len(sys.argv) > 1 and not sys.argv[1].startswith('--'):
        prompt = sys.argv[1]
        print(f"\n提示词: {prompt}")
    else:
        prompt = input("\n请输入图片生成提示词 (prompt): ").strip()
        
        if not prompt:
            print("提示词不能为空，退出")
            sys.exit(1)
    
    print("=" * 60)
    
    # 创建生成器
    generator = PlaywrightGeminiGenerator(
        storage_state_path=storage_path,
        headless=headless
    )
    
    try:
        # 启动浏览器
        if not await generator.start_browser():
            print("\n浏览器启动失败")
            print(f"\n提示:")
            print(f"1. 确保已运行登录脚本: py login_gemini_playwright.py")
            print(f"2. 确保 Session 文件存在: {abs_storage_path}")
            print(f"3. 检查 Playwright 浏览器是否已安装: py -m playwright install chromium")
            sys.exit(1)
        
        # 生成图片（图片已在 generate_image 方法中保存到 data/img）
        image_b64 = await generator.generate_image(prompt)
        
        if image_b64:
            print("\n图片生成并保存成功！")
        else:
            print("\n未能获取图片，请检查浏览器中的状态")
    
    finally:
        # 询问是否关闭浏览器
        if not headless:
            close = input("\n是否关闭浏览器？(y/n，默认y): ").strip().lower()
            if close != 'n':
                await generator.close()
        else:
            await generator.close()


if __name__ == "__main__":
    asyncio.run(main())

