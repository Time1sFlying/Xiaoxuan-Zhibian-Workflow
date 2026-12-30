# 三组联调

[下载离线联调示例包](../team-offline.zip?raw=true)，解压后双击「打开示例.html」。前端和测试组可以先看 15 组虚构请求与实际返回，无需安装依赖。用自己的材料生成或下载文件时，请启动下方的本机服务。在解压目录运行 `node check-replay.mjs` 可离线验证全部回放。

模型与技术组维护本机服务、模型适配、核对规则、排版和文件导出。前端与素材组决定正式界面、收录哪些旧稿和图片、各社团采用什么样式。测试与文档组定义验收标准、补充用例，记录实际操作并编写使用指南。

下列服务命令都在 `model-workflow` 下运行。[首次环境准备](../../model/接口约定.md#先跑一次演示)完成后，三组可以分别开工，不需要模型、密钥、微信或秀米登录。

| 你要做的事 | 从这里开始 | 交回给其他组的内容 |
|---|---|---|
| 前端试一次真实请求 | `python3 -m model.team_preview`，打开终端显示的地址 | 能发出相同请求的界面和遇到的状态 |
| 接入自己构建的前端 | `python3 -m model.team_preview --ui ../frontend/dist`，路径换成自己的静态构建目录 | 界面代码、实际请求和响应中的状态 |
| 增加社团样式 | 复制 [darkroom](styles/darkroom/pack.json) 所在目录，运行 `python3 -m model.team_styles` | 一个风格包，含声明文件、可选写法统计及有权共享的图片 |
| 验收与复现问题 | `python3 -m model.team_check --full` | 一份能重现问题的虚构测试用例，运行结论和预期差异 |

临时服务不打开浏览器，不读取正式稿库。用 Ctrl+C 正常退出会清空该次稿件，需保留的文件请先下载。真实创作仍可用 `python3 -m model.center --offline`。两种服务均只绑定本机。不要把密钥、个人信息、内部策划或历史稿全文放入此目录。

## 前端组

[演示代码](ui/demo.mjs)提供三种虚构稿型。`team_preview` 默认加载演示，换成可信的 `--ui` 目录后会读取其中的 `index.html` 和常见脚本、样式、字体、图片。请用相对资源或根路径，保留 `/team/`、`/themes/`、`/out/` 和服务接口路径。这里不提供开发服务器热更新、任意文件读取或单页路由回退。开发时可使用哈希路由。要用自有服务器时，把 [team-client.mjs](../../team-client.mjs) 放进自己的构建，在可信的同源反向代理后配置 `createClient({prefix:'/api'})`。后端要求请求的 Host 和 POST Origin 与它实际打印的本机地址一致。浏览器不能直接覆盖 Origin，也不宜开放通配跨域。

下面假定用户已经独立核对并同意使用 `facts`。在真实界面上，勾选确认由人完成。演示中的 `confirmed: true` 仅用于预先核对的虚构输入。

~~~js
import {createClient, packRef} from '/team/client.mjs'
const api = createClient()

// 从文件选择器拿到 file。此步骤只读资料，不会确认或创建项目。
async function openPlan(file) {
  const {text} = await api.readPlan(file)
  const proposal = await api.extract({text})
  return {text, proposal}
}

// 进入写稿前读取目录。保留选中的版本，后续步骤传同一份 job。
async function tryCopy(facts, choice) {
  const {schema, packs, issues} = await api.catalog()
  if (schema !== 'sqtp.team.v1') throw Error('请更新客户端')
  const pack = packs.find(p => p.id === choice && p.mode === facts.mode)
  if (!pack) throw Error('没有匹配稿型的风格包')
  const job = {facts, stylePack: packRef(pack), source: 'rules'}
  const result = await api.preview(job)
  return {job, result, issues}
}

// 只在用户点击导出时调用一次。网络中断时先查看稿库，避免重复建稿。
async function exportOnce({job, result}) {
  if (result.state !== 'ready') throw Error('请先核对试读状态')
  const out = await api.exportDraft(job)
  const key = ['styled','lite','word'].find(k => out.available.includes(k))
  return {out, word: key ? api.fileURL(out,key) : null}
}
~~~

| 调用 | 返回内容或需要前端处理的状态 |
|---|---|
| `status()`、`catalog()`、`formats()` | 服务能力、有效风格与逐包错误、投稿预设和参数范围。使用 `api.assetURL(pack.images.hero)` 获取带代理前缀的主图路径，注意自动选图时该字段为空。 |
| `readPlan(file)` | 传用户在文件选择器选中的单个 File，支持 DOCX、PDF、TXT 和 MD，最多 16 MB。得到 `{text}` 后另行提取。扫描件读不到文字时让用户粘贴。 |
| `extract({text})` | 本机提取。返回 `proof.parts` 时先让用户选场次，原文和所选起始行 `part` 一起重发。 |
| `prepareSource({text,mode,part})`、`checkSource({text,mode,part,id,reply})` | 可选的离线核对。前者整理可交给写手的片段，后者返回原句位置与提醒。自行核实可分享范围，避免原文整份外发。可选 `review[]` 给出 `kind`、`message` 和可定位原句的 `ref`。只作提醒，不自动补入字段。前端逐项勾选，材料变更后旧核对结果失效。 |
| `inspectVoice({mode,texts})`、`illustration({...facts})` | 本机旧稿统计和主图建议。写法取 `card`，画风区分请求值与实际匹配值。 |
| `preview(job)` | `source:"rules"` 跑本地资料稿。改用 `source:"answers"` 试模型时，`needs_answer` 返回 `task`。按顺序在 `job.answers` 追加 `{id:task.id,reply}` 并重发。上限五轮，不自动发给外部服务。 |
| `check`、`ready` | 这两个是成功响应中的业务状态。前者需处理 `errors`，后者可导出。两者都应展示 `warnings`。禁止把通过基础检查解释成人工审核完成。 |
| `exportDraft(job)`、`fileURL(out,key)` | `exported` 后按 `available` 展示可下载项。`styled` 是秀米排版稿，`lite` 是轻量 Word，`word` 是原稿，`proof` 可预估导入，`phone` 为手机试读，`poster` 为海报。 |
| `drafts()` | 取 `items` 中最近的 40 份稿件，只返回编号、标题、稿型、保存时间与 `available`。导出时断线请先找对应稿件，使用 `api.fileURL(item,key)` 重新下载。相同标题可能有多个版本，按编号与时间核对。 |
| `reflow({id,stylePack,articleOnly:true})` | 用同稿型的另一包重新排版，得到新项目编号。原文案不变，不重跑写作或生图。目录 `reflowHero` 为 `keep` 时沿用原图，`replace` 时才更换成包内主图。 |
| 403 或 422 | 前者检查同源地址。后者读取错误消息，检查字段、答卷顺序和版本。素材变更时重新读取目录并让用户重新选择，清空旧答卷再试读。 |

不要用 `/projects` 绘制普通列表。导出结果和 `/projects` 可能含有 `facts.detail` 原始工作笔记，包括稿件里剔除的内部分工。前端只展示当前所需字段，不要把整个项目响应放进共享截图、日志或埋点。

浏览器客户端不会自动提交云端请求。模型服务的私有配置由技术组保管。[完整接口](../../model/接口约定.md)说明写作任务、原文坐标与下载字段。试读文件的独立页面禁止联网，请在前端页面导入客户端。

## 风格素材组

每个包放在 `examples/team/styles/<编号>/pack.json`。编号用小写字母开头，可加数字和短横线，最多 40 位。一个包对应一个稿型。参考 [摄影预告](styles/darkroom/pack.json)、[活动回顾](styles/clubs/pack.json)、[改期通知](styles/updates/pack.json)。

- `schema` 固定为 `sqtp.style.v1`。`name` 填显示名，`mode` 选预告、回顾或通知。`theme` 为 `auto` 或目录中的主题编号。`layout` 可用 `mobile`、`feature`、`letter`、`guide`、`album`。`decoration` 可用 `auto`、`scene`、`slim`、`original`。
- `reader` 复用[投稿格式](../../手机排版.md)。正文和落款字号分别设置 `size` 与 `creditSize`，图前、图后空行设置 `before` 与 `after`，`gap` 为段间距。`xiumiStyle` 设置题签风格，`xiumiFrame` 设置框线。请用 `GET /formats` 的单位和范围。
- 自备图放在包内。可以写 `"assets":{"hero":"hero.jpg","header":"header.png","footer":"footer.png"}`，只列用到的图。每个位置只允许同名的 PNG 或 JPG，单张不超过 2 MB 和 1200 万像素。主图须明确指定 `theme` 作为配色，并如实填写布尔字段 `generatedPhoto`。主图建议 3∶2，文字单独排版，重要主体居中。审核图片授权，移除位置和私人元数据后再放入共享包。
- `voice` 可省略、填写统计对象，或写 `"voice":"voice.json"`。下面命令从示例的四篇虚构旧稿生成同一种统计。用实际材料时仅在授权范围内，将同一组织、同一稿型的 3–25 篇去标识化旧稿放进本机私有目录，每篇一个 UTF-8 Markdown 或 TXT 文件，至少三段正文。只将审核后的统计文件交给同组。更换输出文件名以免覆盖。

~~~sh
python3 -m model.team_styles --samples examples/voice/从问题开始 --mode 预告 --out 写法示例.json
python3 -m model.team_styles
~~~

`GET /team/catalog` 的 `packs` 和 `issues` 分别列出有效包和失败原因。包中格式、统计或图片内容变化后 `revision` 会变化。请求只传 `stylePack:{id,revision}`，不要再传单独的 `reader`、`layout`、`theme`、`voice`、`decoration`、图片或画风选项。未使用包时原有接口照旧。

## 测试与文档组

[首份测试](cases/01-darkroom.json)同时示范了正常保留的内容与不应写进文案的内部安排。可复制到自己的目录再修改。`id` 在该批中唯一，`action` 可选 `preview`、`extract` 或 `evidence`。最后一种依次运行原文片段整理和答复校验，参看[报名入口检查](cases/08-entry.json)。测试工具自动填写本次任务编号和 `batch`，不发送网络请求到外部服务。仅在这套测试文件中，`input.stylePack` 可简写为包编号，由工具取本轮版本。正式前端始终传两个字段。

~~~sh
python3 -m model.team_check
python3 -m model.team_check --full --json
python3 -m model.team_check --cases examples/team/cases
~~~

`expect.http` 对应 HTTP 状态，`expect.state` 对应业务状态。`fields` 支持点号和从 0 开始的数组位置，`contains` 验证正文。`excludes` 同时检查标题、摘要、正文与海报文案。预期 422 时加 `errorContains`。`--full` 对按文件名排序后第一个试读通过的用例做一次真实导出和 Word 下载。若缺少装饰稿，可见 `skipped`，不记作已验证。非零退出码表示有失败。

建议交回最小复现用例、分支和提交、风格包编号及版本、操作系统、预期和实际状态。界面问题另附隐藏个人信息的截图。自动检查覆盖协议和文件，读起来是否自然、图片是否合适、秀米实际导入是否一致，都要另做人工验收。
