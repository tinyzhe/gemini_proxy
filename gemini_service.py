"""
Gemini 图片生成服务 - 内部调用版本
用于 FastAPI 接口，返回图片 URL 而不是 base64
"""
import asyncio
import os
import json
import time
from typing import Optional
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError


class GeminiService:
    """Gemini 图片生成服务类（用于 API 内部调用）"""
    
    def __init__(self, storage_state_path: str = "session/gemini_storage_state.json", headless: bool = True):
        """
        初始化服务
        
        Args:
            storage_state_path: storageState 文件路径
            headless: 是否使用无头模式（API 模式默认 True）
        """
        self.storage_state_path = storage_state_path
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.is_initialized = False
    
    async def _check_session_valid(self) -> bool:
        """检查 Session 是否有效"""
        abs_path = os.path.abspath(self.storage_state_path)
        if not os.path.exists(self.storage_state_path):
            print(f"错误: Session 文件不存在: {abs_path}")
            print("请先运行: py login_gemini_playwright.py")
            return False
        
        try:
            with open(self.storage_state_path, 'r', encoding='utf-8') as f:
                state = json.load(f)
                cookies = state.get('cookies', [])
                if not cookies:
                    print("警告: Session 文件中没有 cookies")
                    return False
                
                # 检查关键 cookies
                important_cookies = ['__Secure-3PSID', '__Secure-3PSIDCC', '__Secure-1PSID']
                cookie_names = [c.get('name', '') for c in cookies]
                found_important = [name for name in important_cookies if name in cookie_names]
                
                # 检查是否过期
                current_time = time.time()
                valid_cookies = sum(1 for c in cookies if c.get('expires', -1) <= 0 or c.get('expires', -1) > current_time)
                
                print(f"Session 验证: {len(cookies)} cookies, {valid_cookies} 有效, 关键cookies: {len(found_important)}")
                return valid_cookies > 0
                
        except Exception as e:
            print(f"错误: 读取 Session 文件失败: {e}")
            return False
    
    async def _verify_login_status(self) -> bool:
        """验证登录状态"""
        if not self.page:
            return False
        
        current_url = self.page.url
        
        # 检查是否在登录页
        if "signin" in current_url.lower():
            print("检测到 Session 已失效")
            return False
        
        try:
            # 等待页面加载（可选，避免超时影响）
            try:
                await self.page.wait_for_load_state('load', timeout=10000)
            except Exception:
                pass  # 忽略超时，继续验证
            
            await asyncio.sleep(2)
            
            # 查找登录后的页面元素
            gemini_selectors = [
                'div[contenteditable="true"]',
                'button[aria-label*="Send"]',
                '[role="textbox"]',
                'textarea',
            ]
            
            for selector in gemini_selectors:
                try:
                    element = await self.page.wait_for_selector(selector, timeout=5000)
                    if element and await element.is_visible():
                        print(f"登录状态验证成功: {selector}")
                        return True
                except PlaywrightTimeoutError:
                    continue
            
            print("警告: 未找到预期的页面元素，但可能登录已成功")
            # 如果不在登录页，认为登录成功
            current_url = self.page.url
            return "signin" not in current_url.lower()
            
        except Exception as e:
            print(f"验证登录状态时出错: {e}")
            return False
    
    async def initialize(self) -> bool:
        """
        初始化浏览器（启动时调用一次）
        
        Returns:
            bool: 初始化是否成功
        """
        if self.is_initialized:
            print("服务已初始化，跳过")
            return True
        
        # 检查 Session 文件
        if not await self._check_session_valid():
            return False
        
        try:
            # 启动 Playwright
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
            
            # 使用 storageState 创建 context
            print(f"正在加载 Session: {self.storage_state_path}")
            self.context = await self.browser.new_context(
                storage_state=self.storage_state_path,
                viewport={'width': 1440, 'height': 900},
                locale='zh-CN',
                timezone_id='Asia/Shanghai',
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            
            self.page = await self.context.new_page()
            
            # 访问 Gemini 页面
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
                'button[aria-label*="Send"]',
                '[role="textbox"]',
                'textarea',
            ]
            
            element_found = False
            for selector in key_selectors:
                try:
                    await self.page.wait_for_selector(selector, timeout=15000)
                    print(f"找到关键元素: {selector}")
                    element_found = True
                    break
                except PlaywrightTimeoutError:
                    continue
            
            if not element_found:
                print("警告: 未找到关键元素，但继续执行...")
            
            # 额外等待，确保页面完全渲染
            await asyncio.sleep(3)
            
            # 验证登录状态
            print("正在验证登录状态...")
            if not await self._verify_login_status():
                print("登录状态验证失败，请重新登录")
                return False
            
            self.is_initialized = True
            print("浏览器初始化成功")
            return True
                
        except Exception as e:
            print(f"初始化浏览器失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def _switch_to_image_mode(self):
        """切换到图片生成模式"""
        try:
            print("正在切换到生成图片模式...")
            
            # 查找模式切换按钮
            button_container_selectors = [
                'div[class*="toolbar"]',
                'div[class*="sidebar"]',
                '[role="toolbar"]',
            ]
            
            mode_button = None
            
            for container_selector in button_container_selectors:
                try:
                    containers = await self.page.query_selector_all(container_selector)
                    for container in containers:
                        buttons = await container.query_selector_all('button')
                        if len(buttons) >= 2:
                            candidate = buttons[1]
                            if await candidate.is_visible():
                                mode_button = candidate
                                break
                        if mode_button:
                            break
                    if mode_button:
                        break
                except Exception:
                    continue
            
            if mode_button:
                await mode_button.click()
                print("已切换到生成图片模式")
                await asyncio.sleep(2)
            else:
                print("警告: 未找到模式切换按钮（可能已在图片模式）")
                
        except Exception as e:
            print(f"切换模式时出错: {e}")
    
    async def generate_image_url(self, prompt: str, wait_timeout: int = 300) -> Optional[str]:
        """
        生成图片并返回原始 URL
        
        Args:
            prompt: 图片生成提示词
            wait_timeout: 等待图片生成的最大时间（秒）
        
        Returns:
            图片的原始 URL，如果失败返回 None
        """
        if not self.page or not self.is_initialized:
            print("错误: 服务未初始化，请先调用 initialize()")
            return None
        
        try:
            print(f"\n开始生成图片，提示词: {prompt[:50]}...")
            
            # 切换到图片生成模式
            await self._switch_to_image_mode()
            
            # 查找输入框
            print("正在查找提示词输入框...")
            prompt_selectors = [
                "div[contenteditable='true']",
                "textarea[aria-label*='message']",
                "[role='textbox']",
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
            
            # 输入提示词
            print("正在输入提示词...")
            await prompt_input.click()
            await asyncio.sleep(0.3)
            
            # 清空输入框
            try:
                if await prompt_input.evaluate('el => el.tagName === "DIV"'):
                    await prompt_input.evaluate('el => el.textContent = ""')
                else:
                    await prompt_input.fill('')
            except Exception:
                await prompt_input.fill('')
            
            await asyncio.sleep(0.2)
            await prompt_input.type(prompt, delay=50)
            await asyncio.sleep(0.5)
            
            # 查找发送按钮
            print("正在查找发送按钮...")
            generate_selectors = [
                'button[aria-label*="Send"]',
                'button[aria-label*="发送"]',
                'button:has-text("Send")',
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
            
            # 点击生成按钮
            await asyncio.sleep(0.3)
            print("点击生成按钮...")
            await generate_button.click()
            
            # 等待图片生成（轮询检测）
            print("等待图片生成...")
            max_wait = wait_timeout
            start_time = time.time()
            last_check_time = start_time
            
            while time.time() - start_time < max_wait:
                elapsed = time.time() - start_time
                
                # 每10秒输出一次进度
                if time.time() - last_check_time >= 10:
                    print(f"  已等待 {int(elapsed)} 秒，继续检测...")
                    last_check_time = time.time()
                
                # 查找图片（返回 URL）
                image_url = await self._extract_image_url()
                if image_url:
                    print(f"图片生成成功！URL: {image_url}")
                    return image_url
                
                await asyncio.sleep(2)
            
            # 超时
            print(f"\n等待图片生成超时（{max_wait}秒）")
            return None
            
        except Exception as e:
            print(f"生成图片时出错: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def _extract_image_url(self) -> Optional[str]:
        """
        从页面中提取图片 URL
        
        Returns:
            图片的原始 URL（优先返回 HTTPS URL）
        """
        try:
            # 1. 查找 HTTPS URL 图片（优先）
            image_selectors = [
                'img[src^="https://"]',
                'img[src^="http://"]',
                '[class*="message"] img',
                '[class*="response"] img',
                '[class*="content"] img',
            ]
            
            for selector in image_selectors:
                try:
                    images = await self.page.query_selector_all(selector)
                    # 从最新的开始检查
                    for img in reversed(images):
                        try:
                            src = await img.get_attribute('src')
                            if not src:
                                continue
                            
                            # 检查图片是否可见
                            is_visible = await img.is_visible()
                            if not is_visible:
                                continue
                            
                            # 检查图片尺寸，过滤小图标
                            bounding_box = await img.bounding_box()
                            if bounding_box:
                                if bounding_box['width'] < 50 or bounding_box['height'] < 50:
                                    continue
                            
                            # 优先返回 HTTPS URL
                            if src.startswith('http://') or src.startswith('https://'):
                                return src
                        except Exception:
                            continue
                except Exception:
                    continue
            
            # 2. 检查右上角文件夹
            folder_url = await self._check_folder_images()
            if folder_url:
                return folder_url
            
            return None
            
        except Exception as e:
            print(f"提取图片 URL 时出错: {e}")
            return None
    
    async def _check_folder_images(self) -> Optional[str]:
        """检查右上角文件夹中的图片"""
        try:
            folder_selectors = [
                'button[aria-label*="folder"]',
                'button[aria-label*="Files"]',
                '[class*="folder"] button',
            ]
            
            folder_button = None
            for selector in folder_selectors:
                try:
                    folder_button = await self.page.query_selector(selector)
                    if folder_button and await folder_button.is_visible():
                        break
                except Exception:
                    continue
            
            if folder_button:
                await folder_button.click()
                await asyncio.sleep(2)
                
                # 查找文件夹中的图片
                folder_image_selectors = [
                    'img[src^="http"]',
                    '[class*="image"] img',
                ]
                
                for selector in folder_image_selectors:
                    try:
                        images = await self.page.query_selector_all(selector)
                        if images:
                            for latest_img in reversed(images):
                                try:
                                    src = await latest_img.get_attribute('src')
                                    if src and src.startswith('http'):
                                        is_visible = await latest_img.is_visible()
                                        if is_visible:
                                            bounding_box = await latest_img.bounding_box()
                                            if bounding_box and bounding_box['width'] >= 50:
                                                # 关闭文件夹
                                                try:
                                                    close_button = await self.page.query_selector('button[aria-label*="close"]')
                                                    if close_button:
                                                        await close_button.click()
                                                except Exception:
                                                    pass
                                                return src
                                except Exception:
                                    continue
                    except Exception:
                        continue
                
                # 关闭文件夹
                try:
                    close_button = await self.page.query_selector('button[aria-label*="close"]')
                    if close_button:
                        await close_button.click()
                except Exception:
                    pass
            
            return None
        except Exception:
            return None
    
    async def shutdown(self):
        """关闭服务（应用关闭时调用）"""
        print("正在关闭 Gemini 服务...")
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
        self.is_initialized = False
        print("服务已关闭")

