# CraftLink 客户端 Web UI 重构

本次将客户端默认界面改为 **EXE 内嵌 WebView 桌面窗口**（不是跳转外部浏览器），同时保留完整联机核心、已有配置和 CustomTkinter 兼容入口。改动不触碰 `client/mclink/core/` 的网络协议实现，也不改变原有 `MC-Link` 配置目录和 `client_id`。

## 运行方式

```powershell
# 默认：由 EXE 创建内嵌 WebView 桌面窗口
python -B client/main.py

# 仅启动本机 Web 服务，不创建内嵌窗口
python -B client/main.py --no-browser

# 开发调试：显式改用外部浏览器（不是默认交付行为）
python -B client/main.py --external-browser

# 指定本机端口；默认 0 表示由系统分配空闲端口
python -B client/main.py --ui-port 8766

# 显式使用旧版 CustomTkinter 兼容界面
python -B client/main.py --native-ui

# 协议、原生兼容层和真实 Web/API 自检
python -B client/main.py --self-test
```

## 架构

- `client/mclink/webui/runtime.py`：无 Tk 的轻量变量/控件状态模型，以及单线程事件泵。
- `client/mclink/webui/app.py`：控制器适配、状态 DTO、动作白名单、登录/改名/凭据、内嵌 WebView 窗口和退出生命周期。
- `client/mclink/webui/server.py`：仅回环监听的 HTTP 服务、静态资源白名单、随机能力令牌、Origin/Host 校验和安全响应头。
- `client/mclink/webui/assets/`：全新浏览器设计系统与五页应用，无 CDN、框架或前端构建依赖。

Web 层不把浏览器表单直接交给网络核心。已有 `ClientController` 仍负责已提交配置、房间锁、Owner/Host 权限、模式切换、游客身份、STARTED 上报和恢复状态机。控制器调用与后台结果都通过同一个事件泵，避免跨线程操作 Tk。

## 安全边界

- 仅允许 `127.0.0.1` / `localhost`，默认端口由系统分配，不监听 LAN/WAN。
- 每次启动生成独立随机 token；内嵌窗口中的前端读取后立即清理启动 URL，后续请求使用 `X-CraftLink-Token`。
- token 不进入状态、日志或 `localStorage`；仅在当前标签页的 `sessionStorage` 存活。
- API 校验 token、Host、Origin、Sec-Fetch-Site、JSON 类型和请求大小；所有动作使用固定白名单，没有通用方法调用或任意文件读取。
- CSP 禁止内联脚本、外部资源、对象、框架与 base URI 注入；API 禁止缓存，frame 被禁止。
- 密码只通过本机 POST 使用；只有主动打开登录框时才按需读取保存的凭据，绝不进入周期状态。
- 登录和改名串行执行，防止并发请求覆盖账号会话或凭据。

## 界面

新界面不是旧桌面的换皮：顶部品牌与导航、非对称连接主舞台、房间指挥区、底部开始/停止操作坞，以及移动端底部导航。五页功能完整保留：

1. 联机工作台：状态、地址、模式、房间、成员与 Host 操作。
2. 房间大厅：刷新、选中、双击/键盘加入、完整房间状态。
3. 连接状态：14 项实时字段与逐对端链路详情。
4. 运行日志：复制、下载、清空、打开配置目录。
5. 设置与账号：服务器、三个独立提交项、登录/切换账号、登出、改名、三种语言与三种主题。

登录、改名、成员和危险确认均为 Web 对话框；不会在后台创建不可见原生模态框。

## 修复的确定性问题

- 补齐 `MODE_SWITCH_SILENT_MAX_S` / `HOST_GONE_DEFER_MAX_S`，避免恢复路径 `NameError`。
- 修复改名确认引用不存在的 `RENAME_*` 属性。
- 退出只在后台清理一次，移除 UI 线程的重复 LEAVE/presence/logout。
- `STARTED` 改为单工作线程串行、最新值合并和换房隔离，避免旧状态覆盖新状态。
- 非法服务器端口不再静默改成 19100；空值才使用默认端口，非法值明确报错。
- 删除房间按钮统一由 Owner 权限决定，不再被另一个刷新函数重新放开。
- 配置 JSON 按字段校验类型，损坏字段单独回退，保留其他有效配置与 `client_id`。
- 非 Windows 单实例锁先创建目录；日志初始化加锁并立即验证文件打开；UI 日志队列有界。
- 异步任务支持取消，关闭窗口后忽略迟到结果，登录 busy 时忽略重复回车。
- 凭据与配置目录统一，写入采用 flush/fsync + `os.replace` 原子替换。
- 凭据格式升级，HMAC 覆盖格式、应用版本、规范化用户名、salt、nonce 和 blob；旧格式按既有更新策略失效。
- 两个 EXE 全部通过冻结自检后才统一发布，避免第一个成功、第二个失败留下混合版本。

## 验证工具

```powershell
# 全部测试（包含 Web API、配置、凭据、并发和原有核心回归）
python -B tests/run_all.py

# 仅 Web/bugfix 测试
python -B -m unittest -v tests.test_webui tests.test_client_bugfixes

# 真实控制器的离线浏览器预览（只替换远端 fixture）
python -B scripts/client_web_preview.py --port 8766

# 启动研究浏览器后运行响应式与交互检查
node scripts/client_web_browser_audit.mjs

# 极端数据预览与布局压力检查
python -B scripts/client_web_preview.py --port 8780 --worst
node scripts/ui_layout_audit.mjs
# 默认报告写入 logs/ui-layout-audit.json。

# 按指定视口捕获实际渲染图
node scripts/capture_viewport.mjs 390 844 home logs/mobile-home.png

# 原生兼容入口检查
python -B scripts/audit_ui.py

# Windows 冻结 EXE 构建与自检
python -B scripts/build_client.py
```

预览不会访问真实中继或账号。构建产物、报告、token 和预览配置目录均位于忽略目录，不进入源码提交。

## 建房后房间面板修复

- 后端房间负载不再下发引擎内部属性。`owner_name`、`host_name`、`world_players`、`is_owner`、`is_host`、`own_name` 等一律改为展示字段；身份只保留一个归一化的 `role`（owner / host / member）。
- 工作台房间面板使用**固定字段列表**（房间名、房主、主机、房间内在线、已加入世界、状态），不再用动态键追加，避免任何原始字段混入界面。
- 房间面板补上一句人话身份说明：房主是否持有主机位、成员由谁持位、未认领时的下一步提示。
- 主舞台与房间卡改为等高栅格，轨道可视化收敛到右侧固定宽度，消除建房后的大片空白。
- 客户端专属文案拥有独立英文表，中文界面显示中文、英文界面显示英文，不再互相覆盖。

## 布局复核与修正

- 房间目录固定为 6 个用户列：房间名、房主、主机、房间内在线、已加入世界、状态。房间 token 仅保存在 `data-room`，不再被动态扩成额外单元格；表头与数据行严格同构。
- 房间操作区改为顶部精简命令栏，不再让 280px 说明侧栏挤占表格；目录在桌面全宽展示，手机端改为逐房间信息卡。
- 运行状态脚本生成的类名与样式系统统一为 `status-item-label` / `status-item-value`，恢复正确的标签颜色和字号层级。
- 自动验收增加六列断言、容器溢出、命令区高度、状态排版和交互控件尺寸检查。
- 冻结窗口验收使用独立 `CRAFTLINK_INSTANCE_KEY` 锁命名空间，可与正在使用的桌面客户端共存；生产默认锁名不变，也不会为测试关闭用户实例。

## 全新视觉系统与连接详情

- 建立独立的 Connection Studio 设计令牌：深空背景、青绿状态色、玻璃材质、统一圆角/阴影/字距，以及完整亮色主题。
- 删除装饰性英文小标题，改为中文主标题与明确说明；状态指标按会话与角色、通路与网络、房间与流量分组，标签 14px、数值 17px。
- 连接详情从动态表格改为逐对端卡片：名称、状态与路径徽章、完整定义列表、备用中继、RTT、阶段与通道等结构化字段；空值不渲染，未知键归入“其他指标”。
- 动效遵循统一 `--ease-out` 曲线，页面/对话框过渡不超过 300ms，交互只使用 transform 与 opacity；轨道与地址脉冲尊重 `prefers-reduced-motion`。
- 移动端提供底部导航和独立操作坞，内容预留滚动空间；房间列表在窄屏自动变成信息卡，日志长行强制换行。
- 新增 `scripts/ui_worst_case.py` 极端夹具与 `scripts/ui_layout_audit.mjs`：10 个宽度 × 5 页检查溢出、裁剪、过小点击目标及房间容器内部滚动。

## 面板排版与窗口遮挡最终修复

- 服务端账号表改为七列：账号状态合并禁用与在线、最近登录合并时间与 IP，表头 12px、正文 13px，操作表单使用自适应间距；720px 以下改为完整账号卡片。
- 操作坞与底部导航新增真实相交检测：任意可见按钮、链接或输入框被覆盖时自动淡出；接近页面底部和打开对话框时同步让位，恢复后不丢失操作能力。
- 对话框、页面和账号行使用短时透明度/位移动效；轨道、地址脉冲与状态过渡遵循 `--ease-out` / `--ease-in-out`，并完整支持 `prefers-reduced-motion`。
- `scripts/client_overlay_audit.mjs` 对五页滚动底部、登录/成员窗口执行真实命中测试；`scripts/panel_inspect.mjs` 检查账号表列宽、字号与操作按钮位置。

## 本次验收记录

- 最终完整回归 **133 项测试全部通过**。
- 真实 Chromium 完成 **25 组检查**（五页 × 五种视口），覆盖 320px 最小宽度、顶部/底部导航、操作坞、成员与登录对话框、语言主题、日志下载；无 JavaScript 异常和页面横向溢出。
- 真实 WebView2 内嵌窗口验证通过：`scripts/embedded_window_smoke.py` 直接读取原生窗口 DOM，确认首页、顶部导航和操作坞渲染成功，未调用外部浏览器，窗口退出清理完成。
- 新版 HTTP/API 测试覆盖未授权、错误 Host/Origin、路径遍历、动作白名单、配置提交、成员、日志、凭据按需读取和关闭清理。
- 原有 CustomTkinter 审计通过：5 页、3 主题、3 语言、3 对话框、表单状态保留和成员行复用。
- 两套 Windows EXE 均完成 PyInstaller 构建和真实冻结自检，确认 Web 静态资源和无窗口服务被打包。
- 默认参数启动冻结 EXE 后，确认原生窗口标题为 `CraftLink · Connection Studio`，并通过 `CloseMainWindow()` 正常退出；`scripts/check_embedded_window.ps1` 可重复执行此验收。窗口 `closed` 事件显式进入控制器清理，应用退出也会反向销毁窗口，两个方向均不会留下后台进程。
- 网络核心文件保持基线哈希；控制器只通过审查后的 allowlist 记录上述确定性 bug 修复。
