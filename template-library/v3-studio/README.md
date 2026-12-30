# 校宣智编 V3 · 从同一篇稿件到三种构图

[完整成品总览](cases.png) · [同稿构图实验](compare.png) · [给 GPT 的任务](GPT.md) · [主题配置](v3.json)

解压后用浏览器打开 index.html。所有活动、时间、署名均为虚构示例，保留待审核标志。素材为原创矢量图，离线打开无需账号。图文预览内嵌图片，带图稿可在 Word 中继续改写。请在公众号手机预览中检查图片间距和裁切后再发布。

| 示例 | 版式选择 | 容易踩的坑 |
|---|---|---|
| A 机器人开放日 | radar / lead，先看小车轨迹，标题在图下，横封面左文右图 | 如果活动名称比图更重要，改用 B。关键信息不要放在图的边缘 |
| B 湖畔共读会 | folio / frame，标题居中，主图留边，横封面左图右文 | 书名过长时让副题解释内容，避免把标题嵌入插画 |
| C 草地音乐会 | pulse / split，深色标题带与插画分离，横封面上图下文 | 横封面裁去原图上下部分，人物合照优先用 A 或 B |

## 在工作台使用

切换到共享仓库 codex/template-library 分支，按仓库说明启动 model-workflow/start.bat。关闭 AI 绘图，在本地主视觉区选雷达实验室、折页来信或节拍现场。生成新稿会使用对应插图。已有稿件在免模型重排的配色列表中选择新主题，保留旧图和正文，需要替换主视觉时另选 art 中的 PNG。勾选仅推文时不会生成海报。方封面和秀米居中裁切封面沿用原来的安全布局。

工作台读取 model-workflow/themes/v3.json 和同目录的三张 PNG。学习包 v3.json 是同一份配置的快照。使用本分支的渲染代码后才能识别 composition，旧工作台仅复制 JSON 不会新增按钮。修改已有主题的 ink、accent、paper（六位十六进制）、divider（line 或 ginkgo）、series 或 composition（lead、frame、split），保存工作台中的配置并重启。建议保持三个主题键不变。

## 复现与二次开发

安装仓库原依赖后，在仓库根目录执行 python template-library/v3-studio/replay.py 。将三个案例保存为本地新项目，不调用付费接口。也可在解压目录运行 python replay.py 工作流目录路径，传入本分支 model-workflow 的实际路径。脚本只接受三个预设，强制关闭 AI，写入新项目，不覆盖原稿。请勿把未经核实的案例改成真实通知。
每个 cases 子目录提供 input.json、Markdown、HTML、DOCX、海报、横封面、方封面。compare 目录只固定同一份资料、图和配色切换 composition。art 提供 1500×1000 PNG 及可编辑 SVG。
