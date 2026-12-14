# 工作台架构

研流采用本地客户端与嵌入式服务的组合。桌面窗口和浏览器共享同一套前端及 HTTP 接口。产品网站可独立部署。

| 层级 | 入口 | 主要职责 |
| --- | --- | --- |
| 产品网站 | [apps/site](../../apps/site) | 静态页面、SVG 演示、合成 CSV 下载 |
| 实验界面 | [apps/web/src](../../apps/web/src) | Vue 组件、实验选择状态、ECharts 绘图 |
| 本地服务 | [apps/api/researchflow](../../apps/api/researchflow) | FastAPI 路由、CSV 解析、持久化和导出 |
| Windows 桌面 | [apps/desktop](../../apps/desktop) | 分配本机端口，启动服务，管理 WebView2 窗口 |

## 数据如何流动

1. **导入**　前端将文件及实验元数据作为 multipart 表单提交给 `POST /api/runs`。服务读取原始字节，计算 SHA-256。解析器按 CSV 规则读取记录，保留物理行号与原始文本。
2. **持久化**　SQLite 的 `runs` 表保存元数据、文件哈希与完整字节。每轮数据在 `observations` 中以 `(run_id, epoch)` 定位。两张表在同一事务内写入。
3. **比较**　页面取两次实验指标名的交集与轮次的并集。曲线在缺失位置断开。选择某个轮次后，组件按实验 ID 读取对应数值。
4. **回查**　来源接口按实验 ID、epoch 和指标名查询，返回原始表头、数据行、列号与文件哈希。导出接口使用相同的列定位方法生成长表。

## 进程与数据位置

Windows 启动器将一个已绑定的回环套接字交给 Uvicorn。服务就绪后，WebView2 从同一地址加载页面和 API。退出时关闭服务线程并释放端口。浏览器模式使用相同服务，端口可通过命令行指定。

SQLite 保存实验快照，浏览器按来源地址保存最近的选择。生产页面由 FastAPI 提供，开发时 Vite 代理 `/api`。GitHub Pages 使用 `apps/site` 的独立静态文件。

相关资料见[接口契约](api.md)、[开发与验收](development.md)以及[产品路线](../product/roadmap.md)。
