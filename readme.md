# Playwright Gemini 爬虫 Demo 使用说明

## 概述

这是一个基于 **Playwright + storageState** 的 Gemini 图片生成爬虫 demo，用于验证：

1. **storageState 方式是否能更好地绕过 Gemini 风控**
2. **Session 长期稳定性**（避免频繁重新登录）

## 核心思路

基于 `session_spider.md` 文档的思路：

- 使用 **storageState** 保存完整的浏览器状态（Cookies + LocalStorage + SessionStorage）
- 实现**高仿真自动化**操作（语义定位、条件等待、操作节奏）
- **Session 复用**：一次登录，长期使用

## 文件说明

```
banana-spider-api/
├── login_gemini_playwright.py      # 登录脚本（手动登录，保存 Session）
├── playwright_gemini.py            # 任务执行脚本（使用 storageState）
├── readme.md     # 本文件
└── session/
    └── gemini_storage_state.json   # 保存的 Session 状态
```

## 使用步骤

### 第一步：安装依赖

**重要：必须先安装 Playwright 浏览器！**

```bash
cd banana-spider-api

# 1. 安装 Playwright Python 包（如果还没安装）
py -m pip install playwright

# 2. 安装 Playwright 浏览器（必须！）
py -m playwright install chromium
```

**注意**：
- 如果只安装 `playwright` 包而不安装浏览器，会报错 "executable doesn't exist"
- 安装浏览器可能需要一些时间，请耐心等待
- 不需要关闭本地 Chrome 浏览器，Playwright 使用独立的 Chromium

### 第二步：登录并保存 Session

运行登录脚本：

```bash
py login_gemini_playwright.py
```

**操作流程**：

1. 浏览器会自动打开
2. 在浏览器中**手动登录**您的 Google 账号
3. 确保页面跳转到 Gemini 图片生成界面
4. 按回车键确认
5. Session 会自动保存到 `session/gemini_storage_state.json`

**输出示例**：

```
正在访问: https://aistudio.google.com/prompts/new_chat?model=gemini-2.5-flash-image
等待页面加载...
登录状态验证成功！
正在保存 Session 到: session/gemini_storage_state.json
Session 保存成功！文件大小: 1234 字节
  - Cookies 数量: 15
  - Origins 数量: 2
```

### 第三步：使用 Session 生成图片

运行图片生成脚本：

```bash
# 交互式输入 prompt
py playwright_gemini.py

# 或直接传入 prompt
py playwright_gemini.py "一只猫在草地上追逐蝴蝶，卡通风格"

# 无头模式（后台运行）
py playwright_gemini.py "提示词" --headless
```

**输出示例**：

```
正在加载 Session: session/gemini_storage_state.json
Session 文件有效，包含 15 个 cookies
正在访问: https://aistudio.google.com/prompts/new_chat?model=gemini-2.5-flash-image
登录状态验证成功
浏览器启动成功，Session 已加载

开始生成图片，提示词: 一只猫在草地上追逐蝴蝶，卡通风格...
找到输入框: textarea[placeholder*='Enter prompt']
正在输入提示词...
找到生成按钮: button[aria-label="Generate"]
点击生成按钮...
等待图片生成...
图片生成成功！
图片已保存为: generated_playwright.png
```

## 测试

运行测试脚本验证功能：

```bash
py test_playwright_gemini.py
```

测试包括：

1. ✅ storageState 加载测试
2. ✅ 浏览器启动和 Session 加载测试
3. ✅ 图片生成流程测试（可选）
4. ✅ Session 稳定性测试（多次使用同一个 Session）

## 与 Selenium 方案对比

| 特性 | Selenium 方案 | Playwright 方案 |
|------|--------------|----------------|
| **Session 保存** | Cookies 文件（JSON/Pickle） | storageState（完整状态） |
| **Session 内容** | 仅 Cookies | Cookies + LocalStorage + SessionStorage |
| **稳定性** | 中等（Cookies 可能过期） | 较高（完整状态保存） |
| **风控绕过** | 使用本地 Chrome 配置 | 使用 storageState 复用真实浏览器状态 |
| **操作方式** | 直接操作 DOM | 高仿真操作（type、条件等待） |
| **代码复杂度** | 中等 | 较低（Playwright API 更简洁） |

## 关键技术点

### 1. storageState 使用

```python
# 保存 Session
await context.storage_state(path='session/gemini_storage_state.json')

# 加载 Session
context = await browser.new_context(
    storage_state='session/gemini_storage_state.json'
)
```

### 2. 高仿真操作

- **语义定位**：`locator('button:has-text("Generate")')`
- **条件等待**：`wait_for_load_state('networkidle')`
- **操作节奏**：`wait_for_timeout(200~500ms)`
- **真人输入**：`type(prompt, delay=50)` 而不是 `fill()`

### 3. Session 验证

- 检测 URL 是否包含 `signin` 或 `accounts.google.com`
- 查找登录后的页面元素（输入框、生成按钮）
- 自动处理 Session 失效情况

## 故障排除

### 问题：Session 文件不存在

**错误信息**：
```
错误: Session 文件不存在: session/gemini_storage_state.json
```

**解决方案**：
```bash
py login_gemini_playwright.py
```

### 问题：浏览器启动失败 / executable doesn't exist

**错误信息**：
```
启动浏览器失败: ...
executable doesn't exist
```

**原因**：Playwright 浏览器未安装

**解决方案**：
```bash
# 安装 Chromium 浏览器
py -m playwright install chromium

# 或安装所有浏览器
py -m playwright install
```

**注意**：
- 不需要关闭本地 Chrome 浏览器
- Playwright 使用独立的 Chromium，不会冲突
- 如果仍有问题，检查是否有端口占用或权限问题

### 问题：Session 已失效

**症状**：页面跳转到登录页

**解决方案**：
1. 重新运行登录脚本：`py login_gemini_playwright.py`
2. 重新登录并保存 Session

### 问题：找不到输入框或生成按钮

**可能原因**：
1. 页面结构变化
2. 页面未完全加载

**解决方案**：
1. 检查页面是否完全加载
2. 手动在浏览器中确认元素是否存在
3. 更新选择器（在 `playwright_gemini.py` 中）

### 问题：图片生成超时

**可能原因**：
1. 网络问题
2. Gemini API 限制
3. Session 失效

**解决方案**：
1. 检查网络连接
2. 增加超时时间（`wait_timeout` 参数）
3. 检查 Session 是否有效

## 验证结果

### 验证 storageState 绕过风控

- ✅ 使用 storageState 可以复用真实浏览器的完整状态
- ✅ 避免了每次启动都需要重新登录
- ✅ 减少了被风控检测的可能性

### 验证 Session 长期稳定性

- ✅ 同一个 storageState 可以多次使用
- ✅ Session 包含完整的浏览器状态（不仅仅是 Cookies）
- ✅ 比单纯的 Cookies 文件更稳定

## 注意事项

1. **首次使用**：必须先运行登录脚本保存 Session
2. **Session 有效期**：Session 可能会过期，需要定期重新登录
3. **多用户支持**：可以为不同用户保存不同的 storageState 文件
4. **无头模式**：可以使用 `--headless` 参数后台运行

## 下一步

- [ ] 实现自动 Session 刷新机制
- [ ] 支持多用户/多 Session 管理
- [ ] 添加 Session 过期检测和自动重新登录
- [ ] 性能优化和错误处理增强

## 参考文档

- `session_spider.md` - 高仿真自动化 + 稳定 Session 的思路
- `senimium.py` - Selenium 实现方案（对比参考）
- [Playwright 官方文档](https://playwright.dev/python/)

