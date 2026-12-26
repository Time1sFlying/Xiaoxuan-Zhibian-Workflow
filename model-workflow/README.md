# 校宣智编 · Xiaoxuan Zhibian Workflow

面向学生组织和社团的图文制作原型。用同一份活动材料生成预告、回顾、领取通知、海报和封面，支持导出可编辑的 Word 和 Markdown。


## 一键创作
按[安装说明](model/接口约定.md)准备好依赖。macOS 双击「启动创作中心.command」进入本地试排，Windows 双击 start.bat，进入 [AI 创作中心与预览中心](创作中心.md)。两个系统均可用 `python3 -m model.center --offline` 强制关闭写作和绘图服务，在 Windows 可将 python3 换成 python。从历史稿另存时可以改版式、移动照片、编辑图注、对照 Word 导入预估。独立打开 index.html 仍是离线审稿台。

只想检查已有 Word 时，用新版 Edge 或 Chrome 打开[离线预览页](model/word_preview.html)，拖入 .docx 即可。单独分享空白工具请运行 `python3 -m model.word_preview --blank 离线试排工具.html`，生成的单文件内含样式且不带稿件。

社团预告可选「社团邀约」，将完整活动信息放在短导语和主图之后。观星、绘画和阅读活动可在同一页切换细线、插画与轻量稿，下载选中的 Word。点「检查 5 种宽度」可定位单字落行和长段，点「试改」可先试一句，不改动原稿。「核图与补图」可逐张模拟灰框，按需从 Word 取出配图和位置清单。页面只在本地读取材料，图片能否在秀米显示仍需实际核对。详见[试排说明](创作中心.md#秀米导入前怎么检查)。

测试多份稿件时可用 `node check-word.cjs 导出目录`，一次检查每个 Word 的五档宽度。[批量预检说明](model/接口约定.md#批量预检-word)列出了依赖及 JSON 输出格式。

## 先做一次长文案测试

在本目录按[安装说明](model/接口约定.md)准备 Python 和 Node.js，然后运行 `python3 -m model.trial`。Windows 可用 `python -m model.trial`。命令会打印预览文件的路径。可加 `--article-only` 单独查看带图推文，或加 `--svg-only` 跳过 PNG 转换。

[测试策划案](examples/leaf/长文案策划样例.md)是虚构活动，含两行活动名和 70 字报名说明。使用预写文案和本地插图，无需模型密钥。请检查海报和封面标题是否完整，报名信息是否换行，以及 Word 中能否改字。接入写稿服务前请看[重排与失败处理](model/接口约定.md#只重排不重新写稿)。

自己的策划案也可以直接测。下面的命令只提取活动名、主办方、时间、地点和报名方式，用固定文本试排预告。结果标记为测试稿，不能用于发布。支持常见带字段标签的 DOCX、文本 PDF、TXT 和 Markdown。未指定图片时使用叶片示例图。

```sh
python3 -m model.trial --plan "活动策划案.docx" --art "本地插图.png"
```


## 体验叶脉拓印工坊

按照[模型与导出说明](model/接口约定.md)安装依赖，在 `model-workflow/` 目录运行 `python3 -m model.demo`。打开 `model-output` 最新目录里的「打开预览.html」，即可查看图文和下载文件。演示使用虚构活动、预先生成的文案和插画。换成自己的活动时，需要提供新文案。可选用社团照片、本地插画或生图服务。

## 参与开发

- [浏览器原型](index.html)可直接在本地打开，体验改稿、审核和 Markdown 导出。详见[开发说明](开发说明.md)。从预览中心进入时可以修改并重新调用 Python 排版。
- [模型模块](model/)负责参考稿筛选、事实检查、排版、导出和本地预览。导入秀米后请复核标题样式、加粗和链接，另行设置分享标题、摘要和封面。
- 在本目录运行 `node check.js` 和 `python3 -m unittest discover -s tests` 检查两部分功能。

真实活动材料、采集原文和审稿记录请保存在本地的 `private/` 目录。请勿提交密钥或登录信息。
