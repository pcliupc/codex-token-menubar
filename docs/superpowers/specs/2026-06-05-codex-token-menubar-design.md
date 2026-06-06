# Codex Token 统计菜单栏工具设计说明

- 日期：2026-06-05
- 目标产物：本地常驻菜单栏小工具
- 目标用户：个人使用 Codex 的重度用户
- 核心目标：**不经过大模型**，直接统计并展示 Codex 的 token 使用情况

> 公开说明：本文档已做路径与环境脱敏；当前仓库实现版本采用滚动窗口 `24h / 7d / 30d / 累计`，以下内容已同步到该口径。

## 1. 目标

做一个运行在本机上的菜单栏小工具，用来展示 Codex 的 token 使用统计，优先解决“我过去 24 小时 / 7 天 / 30 天 / 累计已经用了多少 token”这个问题。

这不是一个聊天能力，也不是一个 Codex 内嵌 skill 的增强版，而是一个独立的小工具。它的主要价值是：

1. 不需要再通过对话触发统计。
2. 不依赖大模型参与计算和解释。
3. 打开速度快，查看成本低。
4. 能用本地索引和缓存避免重复扫描大量 `.jsonl` 文件。

## 2. v1 范围

v1 只做时间维度统计，不把“当前 session 实时统计”作为必做项。

### v1 必须支持

- `24h`
- `7d`
- `30d`
- `累计`

每个维度都展示：

- 总 token
- 输入 token
- 缓存命中输入
- 缓存未命中输入
- 输出 token
- 缓存命中率

### v1 可选支持

- 当前统计区间内消耗最高的前 `N` 个 session
- 最近一次刷新时间
- 手动刷新按钮

### v1 明确不做

- 不做聊天入口
- 不做“为什么高”的自动分析文案
- 不做复杂图表系统
- 不做 Codex 内嵌 panel
- 不做多机同步
- 不做团队级账号聚合

## 3. 产品形态

采用“**菜单栏图标 + 点击弹出面板**”的形态。

### 交互方式

用户打开应用后：

1. 顶部菜单栏出现一个常驻图标。
2. 点击图标，展开一个小面板。
3. 面板中展示：
   - 24h
   - 7d
   - 30d
   - 累计
4. 每个统计块都显示总量和 breakdown。
5. 底部可提供：
   - 刷新按钮
   - 打开详情页按钮
   - 最近刷新时间

### 为什么选菜单栏

相比独立窗口或网页：

- 查看频率高，菜单栏更顺手。
- 不需要额外打开浏览器。
- 更符合“随手看一下今日消耗”的使用场景。
- 本地常驻可顺带做后台增量索引。

## 4. 总体架构

系统拆成三层：

1. **索引层**
2. **存储层**
3. **展示层**

### 4.1 索引层

负责扫描 Codex 本地 session 文件，提取 token 事件，写入数据库。

扫描目标：

- `<codex-home>/sessions/**`
- `<codex-home>/archived_sessions/*`

只解析 `token_count` 相关事件，不处理其他事件内容。

索引层职责：

- 发现新文件
- 增量读取已有文件
- 提取 token 事件
- 计算派生字段
- 写入 SQLite
- 更新日级汇总

### 4.2 存储层

采用 SQLite。

原因：

- 本地可用
- 无服务依赖
- 查询足够快
- 容易做 rollup
- 方便后续扩展

建议至少包含以下表：

#### `sessions`

- `session_id`
- `session_file`
- `thread_name`
- `first_seen_at`
- `last_seen_at`

#### `token_events`

- `session_id`
- `event_ts`
- `input_tokens`
- `cached_input_tokens`
- `uncached_input_tokens`
- `output_tokens`
- `total_tokens`

#### `daily_rollups`

- `date`
- `input_tokens`
- `cached_input_tokens`
- `uncached_input_tokens`
- `output_tokens`
- `total_tokens`

#### `file_checkpoints`

- `session_file`
- `inode`
- `mtime`
- `size`
- `last_offset`
- `last_indexed_at`

### 4.3 展示层

菜单栏 UI 不直接读 `.jsonl`，只读 SQLite。

展示层职责：

- 查询 `24h / 7d / 30d / 累计`
- 展示 totals 和 breakdown
- 触发手动刷新
- 展示最近更新时间
- 可选展示 top sessions

## 5. 数据定义

### 输入 token

直接取：

- `input_tokens`

### 缓存命中输入

直接取：

- `cached_input_tokens`

### 缓存未命中输入

派生：

- `uncached_input_tokens = input_tokens - cached_input_tokens`

### 输出 token

合并：

- `output_tokens + reasoning_output_tokens`

### 总 token

直接取：

- `total_tokens`

### 缓存命中率

派生：

- `cached_input_tokens / input_tokens`

如果 `input_tokens = 0`，则命中率显示为 `0` 或 `--`。

## 6. 索引策略

核心原则：**增量优先，不全量重复扫。**

### 6.1 冷启动

第一次运行时：

1. 扫描所有 session 文件
2. 逐行读取
3. 只挑出 `token_count`
4. 写入 `token_events`
5. 生成 `daily_rollups`
6. 建立 `file_checkpoints`

### 6.2 热更新

后续刷新时：

1. 遍历已知文件
2. 对比 `inode / mtime / size`
3. 如果文件变大，按 `last_offset` 继续读
4. 如果文件被截断或替换，整文件重扫
5. 如果是新文件，完整索引一次
6. 同步更新汇总表

### 6.3 归档移动

如果同一个 session 从 active 目录移动到 archived 目录：

- 通过 `session_id` 去重
- 不能重复入库
- 若文件路径变化，则更新 `sessions.session_file`
- `token_events` 保留原有事件，不重新累计

## 7. 时间区间定义

v1 使用用户本地时区做统计，并统一采用滚动窗口。

### 24h

- 当前时刻向前回溯 24 小时

### 7d

- 当前时刻向前回溯 7 天

### 30d

- 当前时刻向前回溯 30 天

### 累计

- 当前数据库中全部 token 事件累计值

说明：

滚动窗口更适合跨平台小面板场景，能避免自然周 / 自然月在不同时区和切换边界上的理解差异。

## 8. UI 设计

菜单栏弹出面板采用紧凑信息卡布局。

### 顶部区域

- 应用标题：`Codex Token Usage`
- 最近刷新时间
- 刷新按钮

### 主体区域

4 个统计块：

1. 24h
2. 7d
3. 30d
4. 累计

每块展示：

- 总 token
- Input
- Cached
- Uncached
- Output
- Hit Rate

### 底部区域

可选：

- “查看详情”按钮
- “打开数据目录”按钮
- “退出”按钮

### 详情页

v1 如果做详情，只做一个轻量展开页或独立窗口，展示：

- 当前区间 top 5 sessions
- 每个 session 的总量和 breakdown

不做复杂趋势图。

## 9. 技术建议

v1 推荐使用：

- **后端索引器**：Python
- **数据库**：SQLite
- **菜单栏 UI**：PySide6 `QSystemTrayIcon` + 轻量弹出面板

原因：

- Python 处理文件扫描和 SQLite 很顺手
- PySide6 能在 macOS 和 Windows 上共用一套桌面 UI 代码
- tray 图标、弹窗面板、刷新交互都能直接在同一技术栈内完成

## 10. 错误处理

需要处理以下情况：

### 10.1 Codex 数据目录不存在

表现：

- 用户尚未使用过 Codex
- 或本地路径异常

处理：

- UI 提示“未发现 Codex 数据目录”

### 10.2 单个 `.jsonl` 有坏行

处理：

- 跳过坏行
- 记录错误计数
- 不中断整体索引

### 10.3 文件被截断 / 重写

处理：

- 检查 `size < last_offset`
- 触发整文件重扫

### 10.4 session 被移动到 archived

处理：

- 按 `session_id` 去重
- 只更新文件路径映射

## 11. 性能目标

### 冷启动

- 允许较慢，但应可接受
- 首次全量扫描完成后进入正常使用

### 热刷新

- 默认应明显快于全量重扫
- 正常只处理少量新增字节

### UI 响应

- 菜单栏面板打开时，不应触发原始日志扫描
- 打开时只读 SQLite 汇总结果

## 12. 验收标准

交付应满足：

1. 正常使用完全不依赖大模型。
2. 打开菜单栏即可看到 `24h / 7d / 30d / 累计`。
3. 每个区间都有 total 和 breakdown。
4. 后续刷新是增量的，不是每次重扫全部文件。
5. archived session 不重复统计。
6. UI 读取本地数据库，不直接读取 `.jsonl`。
7. 工具可长期常驻，不影响正常使用。

## 13. 风险与应对

### 风险 1：Codex session 文件规模越来越大

应对：

- 用 checkpoint 增量索引
- 预计算 `daily_rollups`
- UI 仅读汇总

### 风险 2：session 文件格式后续变化

应对：

- parser 只依赖 `token_count` 的最小必要字段
- 未识别字段一律忽略
- 保持容错

### 风险 3：菜单栏壳技术选择影响开发速度

应对：

- 先固定数据层设计
- UI 层可替换
- 优先做最小面板，不追求复杂交互

### 风险 4：当前 session 实时统计实现复杂

应对：

- v1 不纳入主目标
- 后续以 best-effort 方式补充

## 14. 推荐实施顺序

1. 做 `.jsonl -> SQLite` 的索引器
2. 做日级汇总和周/月/累计查询
3. 做菜单栏最小 UI
4. 加手动刷新
5. 加 top sessions 详情
6. 再决定是否补当前 session 和趋势图
