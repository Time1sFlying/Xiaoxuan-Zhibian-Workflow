# 公众号短稿 · 逐句试写与成稿评估

一段活动资料里往往只有一句需要重写。先让编辑程序筛掉后台安排，锁住分工、数量、报名和选择权，再让模型试一组标题、海报短句和少量带编号的改句。原材料始终单独保存。逐句退回有风险或不如本地改法的建议，模型不必重写全篇。

复制整篇稿件给模型后再让另一个模型打分，很难从最终结果里知道事实是谁改掉的。这里分两次读。先读未经拼装的模型提案，再读不同程序生成的完整推文。前者判断模型能力，后者判断用户会拿到什么。

## 轮换公开策划材料

在 `model-workflow` 下使用整理好的本地材料。不需要模型、密钥或浏览器。`sources.json` 是记录数组。每条要有唯一的 `id`、`title`、`school`、`kind`、`split`、相对路径 `path` 和清理后的 UTF-8 原文 `sha256`。另外保存校方出处和清理说明，便于核实。成员联系方式、活动群和策划书原件留在本地。

- `kind` 区分策划书、策划案、活动方案和活动通知。通知单独作对照。`split` 可选轮换、开发、留出、多场、缺项、长文。
- 默认每轮 4 份，跳过开发、留出和通知。固定同一来源表和每轮数量，依次增加轮次。轮次用尽时停止。想从上次接着跑，用同一份来源表，新增材料建立下一批来源表。
- `--group review` 选除留出外的样本。`--group holdout` 只用于冻结方案后的复测。`--notices` 允许加入通知。`--report` 写入新的本地 JSON，只统计字段是否有候选和冲突提示。先核对原文再评价正确率。

~~~sh
pool=../private/research/公开策划1229
python3 -m training.writing.plan_pool "$pool/sources.json" --round 1
python3 -m training.writing.plan_pool "$pool/sources.json" --round 2 --report "$pool/第二轮提取.json"
~~~

## 用同一份稿比较画风和排版

先按[试写接口](../../model/接口约定.md#跨模型试写与导出)确认公开事实，完成 `source=answers` 的答卷或使用 `source=rules` 的资料稿。普通预告可选 `lineStrategy=sections` 保留短稿，或 `lineStrategy=developed` 在同一次写稿里提议补充细节。需要带投稿格式并能生成排版稿。`--replay` 离线读取任务，每个活动只写一次，再从同一场景换图重排，调用完即清理临时目录。

~~~sh
pool=../private/research/公开策划1229
python3 -m training.writing.edition_book "$pool/试读清单.json" "$pool/试读册.html" --replay
~~~

清单为 1 到 16 条记录的 JSON 数组。以下用虚构活动举例，`job` 指向清单目录内的本地试写任务。可附 `url` 指向 HTTPS 公开来源。默认画风按场景推荐，指定 `default` 时须与本次可用的 `photo`、`anime`、`illustration` 或 `graphic` 对应。

~~~json
[
  {
    "name": "草坪弹唱",
    "school": "示例大学",
    "kind": "策划书",
    "tip": "从最后一排看向台上的吉他。",
    "note": "需要核对观众入场时间。",
    "job": "runs/guitar/answers-job.json"
  }
]
~~~

已经有多份成品时省略 `--replay`，把 `job` 换成 `"folders": {"anime": "作品一", "photo": "作品二"}`，指定 `"default": "anime"`，可选 `rules` 指向资料稿试读返回的 JSON。程序核对各画风的活动事实和正文一致，从各自的 Word 预览读取对应文件，检查推荐稿与源文件一致。换画风后仍要看实际裁切和图注。试读册内含原文和可下载的 Word，分享前确认内容与使用范围。

希望读者对照写手首次建议时，在清单项显式增加 `proposal`。只放已检查可公开的字符串，必填 `title`，可选 `summary`、`body`、`poster`、`note`，每项最多 5,000 个字符。正文多段用空行隔开。省略此项时不会从答卷里自动取未采用的提案。

要[比较同一篇的两个篇幅](../../model/接口约定.md#按内容分节和适度展开)，用 `--replay`，把 `job` 指向展开稿任务，清单项中另加 `"shortJob": "runs/guitar/short.json"`。两个任务的 `facts, reader, layout, theme, artStyle, decoration, voice, style` 必须相同。正文允许在原段之间增添独立文字，也可以保持原样。程序逐段核对顺序，拒绝替换、删段、重复以及改动标题、备选标题、摘要或海报文案。`shortJob` 与 `proposal` 每项只能选一种。字数含标点，跳过活动名独立行、小标题和以粗体标记开头的信息行。页面比较文案，下载的是所选画风与版式的成稿 Word。

以下检查都不请求线上服务。前一条比较一组正误条件，核对有效句是否被保留、错误句是否被拦截。后一条需预装 Edge 和上述 Word 预检依赖，检查每款 Word 在各档手机宽度的加载、截断和下载，并将截图写进指定目录。条件样例参与过规则开发，统计仅供回归。

~~~sh
python3 -m training.writing.condition_trials
node test-editions.mjs "$pool/试读册.html" "$pool/试读检查"
~~~

## 试一篇短稿

在 `model-workflow` 目录运行。以下任务使用虚构的摄影社活动。两次生成写入不同的新目录，保留原始结果。

~~~sh
python3 -m model.plan_test examples/voice/相册里的老地方.md --guided --reader club --layout letter --rules-only --out private/读稿/摄影社资料
python3 -m model.plan_test examples/voice/相册里的老地方.md --guided --reader club --layout letter --line-edit --out private/读稿/摄影社试写
~~~

第二条需要已有的本机 9B 模型。没有权重时只跑第一条即可。打开试跑记录的编排复核部分，检查逐句核对、取舍理由和海报重点。看「默认生成」中的稿件和手机试读，尤其核对 **每组** 挑一张、**校友** 讲故事、**可以只听**、**凭确认邮件入场**。再读两版的标题、摘要和完整报名段。

- 本机逐句试写是可选项。不启动云端千问，不加载工作坊权重。没有填写 API 密钥也能运行。
- 已选择线上写作或经 Python 传入写作函数时，打开分步编排后同样优先使用逐句协议。长文、已经分好小节的完整稿和专用工作坊按各自路径处理。保留原文和明确变更的短通知跳过普通模型试写。
- 生成阶段最多给出七个可改位置。模型可只提标题和短句。标题、海报和正文分别验收。程序不会把模型未提到的原句视为应当删除。
- “采纳”表示建议通过程序检查。仍需编辑读一遍上下文。主客体颠倒、否定范围、暗示已开放报名、同义替换后变了语气，靠字符串比对都可能漏掉。

## 测完整工作流

用 [scenes.py](scenes.py) 的 18 个开发场景调试。另留 12 道题，改程序前把题目和两个目录固定，等评完再看新题。文件均为虚构练习，不混入真实策划书。历史文章的写法实验另有 `--split profiles`，和开发题有重合，不计入新题。

~~~sh
python3 -m training.writing.run private/测试/规则 --mode rules --split unseen
python3 -m training.writing.run private/测试/基座 --mode adapter --split unseen --seed 42
python3 -m training.writing.blind prepare private/测试/盲读 规则=private/测试/规则 基座=private/测试/基座 --split unseen
~~~

`adapter` 这里指通过 Python 接口调用本机原始模型写作并复核。它没有加载本轮 LoRA。换成 `reviewer` 只让模型参与复核。所有请求都用同一个已装好的千问，复用常驻进程。每场保存输入、原始回答、实际调用次数、成稿及导出检查。耗时不含首次启动，与网页单次独立请求不同。批量结果含全文，请留在自己的 `private` 目录。

分发 `read.jsonl` 和 `rubric.json`，隐藏 `mapping.json`。完全相同的候选只读一遍。依次在 `ratings.tsv` 填编号、A/B/C 和一句理由，三列用制表符分开。每题的原材料、报名和标题都应对读。A 可以试读，B 需小改，C 需回查事实或重写。缺号、重号和空评语不会出统计。

~~~sh
python3 -m training.writing.blind score private/测试/盲读 private/测试/盲读/ratings.tsv private/测试/结果.json
~~~

换模型要保持材料、提示、随机种子和采样条件一致。更改程序后再用旧题验证时标记为回归检查。只有真实同学填过的票才称作学生试读。

## 单独练习和检验改句

[改句练习.tsv](改句练习.tsv) 为 80 条原创练习，分为 60 条训练、10 条验证、10 条测试。训练里有 11 条应保留原句。最后一栏是给评阅者的提示，不传给模型。原社团推文、用户上传的策划书、旧稿统计文件都不在这个训练集中。数据生成只需项目 Python 环境。

~~~sh
python3 -m training.writing.prepare private/改句/数据
python3 -m training.writing.evaluate cases private/改句/数据 private/改句/提问.json
~~~

下面几步只适用于有兼容 MLX 环境和 4 位量化 Qwen3.5-9B 的 Apple 芯片 Mac。沿用[工作坊的训练器](../workshop/train.py)。冻结主模型，仅学习末层的注意力和前馈模块、倒数第二层的前馈模块上的秩 8 参数。优化时只计参考回答中的词元，以验证集损失选择检查点。若验证集没有改善，则没有可供比较的权重，保留原模型。不要把训练记录、原始模型或权重加进共享包。

~~~sh
private/local-writer/.venv/bin/python -I training/workshop/train.py private/改句/数据 private/改句/权重 --depth 2 --epochs 3 --rate 0.000035 --check-all
private/local-writer/.venv/bin/python -I training/workshop/sample.py private/改句/提问.json private/改句/权重 private/改句/回答 --seeds 42 93
python3 -m training.writing.evaluate pair private/改句/数据 private/改句/回答 private/改句/盲读
~~~

同一批提示在加载权重前后各生成两次。先按匿名编号评标题、海报第二行和改句，每次可见本次资料。不得替模型润色后再打分。填写 `ratings.tsv` 后按上一节的命令汇总，将输入输出目录换成 `private/改句`。最后再看 `metrics.json` 的结构、编号和匹配检查。参考写法只是可用解之一。精确匹配、损失下降和文案更好是不同的判断。

单次编辑反馈写在试用记录中，只有核实事实并经过本人认可后才作新练习。保留针对原错误的反例，在新一轮使用没见过的活动。
## 两套起题试验

面向短篇来稿，再试一套负担较小的任务。程序选择一个角度，给出本场能改的句子。题目交给写手，海报副句由本地资料拟。正文可返回空数组。实际使用的 v2 指令不会给另一个活动的成稿作范文。它在提问前和接收结果时使用同一份可编辑编号。

~~~sh
python3 -m model.plan_test examples/voice/相册里的老地方.md --guided --reader club --layout letter --focus --out private/读稿/摄影社起题
~~~

这条用本机 9B 基座。与 `--line-edit` 二选一。用 `--guided --rules-only` 可复测完全不用模型的资料稿。语气偏好、同号旧稿写法和投稿平台的字号各自独立生效。

### 复现仅有标题与改句的训练

[焦点练习.tsv](焦点练习.tsv) 提供 42 条额外的原创练习，配合上轮训练和验证中的 70 条。保留旧训练指令 v1，以便复现。共 84 条训练、16 条验证、12 条新测试，训练集中有 23 条参考正文应保持不变。上轮 10 条测试不参与。权重、缓存、采样结果和匿名分组表均留在本机。

~~~sh
python3 -m training.writing.focus private/起题/数据
python3 -m training.writing.evaluate cases private/起题/数据 private/起题/提问.json
private/local-writer/.venv/bin/python -I training/workshop/train.py private/起题/数据 private/起题/权重 --depth 2 --epochs 2 --rate 0.00003 --check-all
private/local-writer/.venv/bin/python -I training/workshop/sample.py private/起题/提问.json private/起题/权重 private/起题/回答 --seeds 42 93
python3 -m training.writing.evaluate pair private/起题/数据 private/起题/回答 private/起题/盲读 --focus
~~~

验证损失只用来选检查点。按匿名编号读模型原始回答，还要处理成稿交给另一轮读者。训练器用 MLX，本机的成稿对照只在指定 `--focus-weights` 时装入受信任的本地短稿权重。复核排版和海报时切回基座。提示开头、随机种子、输入长度和实际使用的权重随调用写入各题的记录。没有合适环境就跳过训练部分。

### 同一题先读正文，再看整套交付

[第二轮 16 场虚构活动](field.py) 可长期用作回归。读过结果、改过程序后，请另留新题做第一次比较。版本和试题都保留一份固定快照。下例在新目录生成两套相同材料，第一套不用模型，第二套通过本机适配器写作并复核。对比微调时，在最后一条生成命令中加入 `--focus-weights private/起题/权重`，换一个新输出目录，保留基座组。所有命令从 `model-workflow` 运行。

~~~sh
python3 -m training.writing.run private/成稿/资料 --mode rules --split field
python3 -m training.writing.run private/成稿/起题 --mode adapter --split field --focus --seed 42
python3 -m training.writing.blind prepare private/成稿/看正文 资料=private/成稿/资料 起题=private/成稿/起题 --split field --body-only --seed 2518001
python3 -m training.writing.blind prepare private/成稿/看整套 资料=private/成稿/资料 起题=private/成稿/起题 --split field --seed 9602134
python3 -m training.writing.panel private/成稿/看正文 private/成稿/看整套 --reader private/成稿/同学试读.html --report private/成稿/反馈汇总.html
~~~

只把「同学试读.html」交给读者。先核对页面中都为可以分享的练习，尤其注意模型输出。页面不含流程映射、评分或调用日志。读者可跳题、选多份并列或选「都还要改」。两轮的甲乙顺序分别打乱，相同的稿件只出现一次。活动资料仍可展开查看。离开前导出反馈文件，继续试读时载入该文件。页面不联网，没有后台，导出和回收均由本人操作。

组织者打开「反馈汇总.html」，一次选中全部反馈。也可在两轮的 `ratings.tsv` 都填完后，重新生成带 `--graded` 的组织者报告，另选新文件名。保留原来两轮的题目和编号即可读回同一组反馈。编辑初评和读者选择分开统计。命令行也能计票。

~~~sh
python3 -m training.writing.panel private/成稿/看正文 private/成稿/看整套 --tally private/回收/*.json
node test-panel.mjs private/成稿/同学试读.html private/成稿/反馈汇总.html
~~~

每轮的分母都是实际作答的题次。并列多选时各版本各得一次，相同稿件对应的流程共享选择。要计算流程间偏好，还应单列两种流程有文字差异的题。换组、错号、重复反馈和额外字段拒收。刷新页面会生成新的反馈编号，编号不能证明人数。计票结果不可当成训练标签直接使用。
## 替读者问一句

这一步只写一个问题。看[写作说明](../../skills/campus-editor/references/reader_questions.md)理解为什么需要空答案。真实活动原文不用来训练。练习见[读者追问](读者追问.tsv)，按材料划分为 72 条训练、12 条验证、16 条测试。最后 16 条中有 4 条应当不提问。重复使用同一条题目时，两个种子仍算同一题。

在项目根目录先跑以下命令。训练与采样需已有本机 Apple 芯片、MLX 环境和 Qwen3.5-9B-4bit。专用权重只在最后两层训练 LoRA。用验证集选轮次，再对保留题同时采样基座与微调组。所有命令使用新的工作目录。未装模型时跳到下一节。

~~~sh
r=private/提问试验
python3 -m training.writing.questions "$r/练习"
private/local-writer/.venv/bin/python -I training/workshop/train.py "$r/练习" "$r/权重" --depth 2 --epochs 3 --rate 0.000035 --check-all --question-task
private/local-writer/.venv/bin/python -I training/workshop/sample.py "$r/练习/prompts.json" "$r/权重" "$r/答卷" --seeds 42 93
python3 -m training.writing.assess_questions "$r/练习" "$r/权重" "$r/答卷" "$r/初评"
~~~

读 `初评/blind.json`，按题比较原句和问题。另建 `初评/ratings.tsv`，每行填原编号、A/B/C、简短理由，制表符分隔，无表头。A 为能直接使用或正确留空，B 为方向对但语言、时机或取舍仍需调整，C 为事实有误、无依据、格式错误或原文无法回答。加 `--ratings "$r/初评/ratings.tsv"` 重跑最后一条命令。程序会核对训练清单、保留题和答卷，结果在 `rated.json`。

首次本机实验只有 16 道虚构保留题。原模型和微调版各采样 32 次，去重后共评阅 52 个候选。Codex 的匿名初评中，原模型 11 次 A、12 次 B、9 次 C，微调后 19 次 A、10 次 B、3 次 C。其中真正写出可用问句的次数为 11 和 15，正确留空为 0 和 4。这里比较原样输出。产品随后增加了问题角度提示和二次检查，另做成稿复查。不能从这组小样本推出整篇稿件变好，读者意见需另收。

## 将提问放回推文

[第三轮 16 场虚构活动](campus.py) 供回归。下例比较两组完全不调用模型的生成结果。用相同的种子、材料、程序版本，只开关提问。读者页在本地独立使用。此前的评分不能套用到程序修改后的新输出。

~~~sh
g=private/问答对照
python3 -m training.writing.run "$g/原样" --split campus --mode rules
python3 -m training.writing.run "$g/问答" --split campus --mode rules --reader-question
python3 -m training.writing.blind prepare "$g/正文" "原样=$g/原样" "问答=$g/问答" --split campus --body-only --seed 291757
python3 -m training.writing.blind prepare "$g/整套" "原样=$g/原样" "问答=$g/问答" --split campus --seed 291758
python3 -m training.writing.panel "$g/正文" "$g/整套" --split campus --reader "$g/同学试读.html" --report "$g/反馈汇总.html"
~~~

已有试验权重时，用同一 9B 写作、只改变提问所用权重。先分别运行下面两组，再把上面盲读命令中的输入和输出目录换成这组新目录。保留原始请求，检查每一行中 `reader` 是否匹配实际任务、`adapted` 是否仅在指定任务为真。提问与起题权重不可同时指定。这里通过本机模拟写作接口，读者问句只选择一个候选，没选到也记录原因。

~~~sh
python3 -m training.writing.run "$g/基座" --mode adapter --split campus --focus --reader-question --seed 42
python3 -m training.writing.run "$g/提问微调" --mode adapter --split campus --focus --reader-question --question-weights "$r/权重" --seed 42
~~~

产品只从 `private/local-writer/reader-question-v1` 读取选定的提问权重。开发试验留在各自目录，确认可靠后才选择是否单独启用。权重、本机模型、评阅者反馈及真实活动策划均不随源码分发。

## 同一段话，三种改法

[整段练习.tsv](整段练习.tsv) 收录 92 道专为本项目编写的虚构练习。每题有相邻的两三句话。训练用 64 题，选轮次用 12 题，最后用 10 道预告和 6 道回顾检查写法和事实。只用虚构练习跑这组命令。训练需要本机 MLX 环境和已备好的 Qwen3.5-9B-4bit。每轮换一个新目录，程序不会覆盖旧答卷。

~~~sh
r=private/整段试验
writer=private/local-writer/.venv/bin/python
python3 -m training.writing.paragraphs "$r-data"
"$writer" -I training/workshop/train.py "$r-data" "$r-fit" --depth 2 --epochs 3 --rate 0.000035 --check-all
"$writer" -I training/workshop/sample.py "$r-data/guided.json" "$r-fit" "$r-output" --plain "$r-data/plain.json" --seeds 42 93
python3 -m training.writing.assess_paragraphs "$r-data" "$r-fit" "$r-output" "$r-blind"
~~~

原模型先按普通要求写，再按编辑指导写。最后只替换成微调后的模型，编辑指导不变。三组共用同一系统指令、原文、输出字段、解码参数和随机种子。每组 16 题各采两次，共 96 条原始输出。读 `blind.json`，同一题完全相同的答案只需看一次。不要先打开原始答卷或参考稿。按原文打分，判 C 的情况优先。

- A 读起来顺，角色、动作、物件、限制、数量、选择和时间关系都对，直接可用。
- B 信息基本准确，还要改病句、重复、笼统或生硬的表达。
- C 写错、漏了关键意思、编出动作或效果、把选择写成要求，或没按约定格式回答。

另存 `ratings.tsv`，一行一个候选。依次写三位编号、等级和简短理由，用制表符分隔，不写表头。

~~~sh
python3 -m training.writing.assess_paragraphs "$r-data" "$r-fit" "$r-output" "$r-blind" --ratings "$r-blind/ratings.tsv"
~~~

查看 `rated.json`。先看不同题目中有多少道出现过 C，再看 A 的变化和同题同种子的升降。重复抽样只用于检查波动。结果不含任何程序补救，也不能用来推断标题、整篇推文或海报的效果。

## 分开评估格式和文字

若遇到大量“正文”与“text”混用的问题，先查能否用相同模型解决格式问题。[整段复测](整段复测.tsv) 另有 16 段虚构原文，不在上面的 92 段中。它们已用于开发和复查，再跑只适合回归比较。先按前一节训练出权重，保留相同的基座模型。每轮都使用新目录。

~~~sh
v=private/整段复测
"$writer" -m training.writing.retest "$v" "$r-fit" --sample
~~~

先只读 `blind.json`，按前面的 A、B、C 标准给正文打分。盲读隐藏了模型、随机种子、输出格式以及同题的重复答案。没有正文可以评分时退回。另存 `ratings.tsv` 后运行以下命令。评分只用标准 Python。

~~~sh
python3 -m training.writing.retest "$v" "$r-fit" --ratings "$v/ratings.tsv"
~~~

五组都使用同一系统要求，原模型分别采用原指导、单独标明原文并把输出约束放在末尾、再强化保留人称和事实的要求。微调后只复测首尾两种提示。每组 32 次。查看 `separate.json` 的正文等级、格式错误数、原文未动数、格式合格且达到 A 的次数和其中有文字改动的次数。最后一项不保证超过原文。组间比较用同题同种子配对，不能把两个种子当成两道独立题。

宽松提取正文仅用于诊断。程序只在 text、正文、content 三个候选字段里能找到唯一字符串时才尝试读取，拒绝重复键，不读“原文”。用户收到的稿件仍须通过正常的格式、事实和操作人检查。这组整段微调不作为默认写稿权重。
## 选句与完整成稿

提供一份含有具体动作的来稿，先决定是否需要重写。合适的原句已在公开材料里时，请写作模型只选择编号。0 代表都不合适。模型接触不到预先标注的答案。只有一个候选句时由程序选用，没有合格候选、模型放弃或答复无效时保留资料稿。专用叙事工作坊、变更通知和指定开场保留原顺序。

### 小组可复现的版本

从 `model-workflow` 运行。所有实验使用新目录。下列第一组不需要模型，能复核来稿中的读者条件、内部安排和导出结果。资料均为虚构练习。

~~~sh
python3 -m training.writing.run private/选句/资料 --split submissions --mode rules --scene-opening --seed 42 --exports
python3 -m training.writing.desk_checks private/选句/资料 --submissions
python3 -m training.writing.run private/选句/编辑台 --split desk --mode rules --scene-opening --seed 42 --exports
python3 -m training.writing.desk_checks private/选句/编辑台
~~~

已有本机 9B 环境时，以下命令跑同一批材料。本工具的 `--mode adapter` 表示将本机模型接到编辑接口。只有另传指定权重才加载训练结果。编辑不会自动调用付费服务。

~~~sh
python3 -m training.writing.run private/选句/编号 --split desk --mode adapter --scene-opening --seed 42 --exports
python3 -m training.writing.desk_checks private/选句/编号
python3 -m training.writing.selection_book private/选句/编号 --rules private/选句/编辑台 --only c02 c05 c07 c10 c09 c03 c08 c06 c04 c01 --balance --blind --out private/选句/十篇先选后看.html
~~~

`--balance` 需要 Node、playwright-core 和 Edge。去掉此开关时嵌入该次导出的原始轻量 Word。选择页仅打包已核实的虚构案例，逐一检查候选、选项、审核记录、配图和 Word 内容。若某篇未获推荐或给出的编号无效，请保留失败记录，不将其计为正确。生成试读页时可在 `--only` 中列出实际采用的案例。

打开单文件，先选或选“都不选”，看成稿后仍可改选。每份导出只记录页面随机编号、题目标识、最终选项和是否在展开前选好。点“另开一份，直接看成稿”，在页面下方选择“汇总组内选择”。命令行也可用同一批次、相同的 `--only` 参数，将 `--balance --blind --out ...` 换成 `--score 意见1.json 意见2.json`。同一次打开的页面只取最后一份文件。意见统计不代表独立人数。先选后看和看过推荐的选择分开统计。

### 对照不同的写作要求

~~~sh
python3 -m training.writing.selection_trial --exercises --seed 42 93 --out private/选句/两种要求
python3 -m training.writing.selection_trial --history 本地同类回顾.jsonl --skip 已经研究过的回顾.jsonl --inspect --out private/选句/留出稿
~~~

第二条加 `--inspect` 时只检查数量，确认后去掉它再运行。历史记录使用每行一个对象的 JSONL，含 title 和 blocks 或 body。给同一批已分类的回顾，预告另用 `--mode 预告`。按标题、来源地址和正文去除重复，再筛选候选句。只要两句以上才由模型选择。旧要求逐字返回原句，新要求让模型判断是否有合适的句子，返回编号。提示语、回答方式和可否放弃同时有变化。脚本记录候选数、输入校验值、耗时和选中编号，历史材料不保存原句或答复。公开稿回放只能比较是否能忠实取句、是否放弃，缺少原作者对分享摘要的选择，无法推断审美得分。

### 小规模训练与对照

`开场选句.tsv` 是自拟练习，训练、验证、测试分别为 60、12、20 题。训练任务是旧的逐字选句。保留这套任务用于复现，编号法不自动加载这些权重。使用已配好的本机 MLX 环境，在 `model-workflow` 下运行。

~~~sh
python3 -m training.writing.openings private/选句/数据
private/local-writer/.venv/bin/python -m training.workshop.train private/选句/数据 private/选句/权重 --epochs 3 --depth 2 --rate 0.00004 --check-all
private/local-writer/.venv/bin/python -m training.workshop.sample private/选句/数据/prompts.json private/选句/权重 private/选句/采样 --seeds 42 93
python3 -m training.writing.openings private/选句/数据 --samples private/选句/采样
~~~

如要对照完整旧稿，使用 `--scene-opening --verbatim` 跑原模型和规则，再用 `--scene-opening --scene-weights private/选句/权重` 跑训练后的版本。相同活动、候选、种子和写作要求才能比较两套权重。验证和训练答案均不进入正式成稿。

本轮 20 题，两次与参考句一致的题数分别为原模型逐字返回 17、17，微调后逐字返回 18、17，原模型按编号选 19、19。总选最长一句为 7。自拟题已经用于开发，不能替代读者盲评。另测两批 16、12 篇自动稿，按标注的 88、67 条公开信息和 27、20 条内部信息逐条检查。这是对指定内容的回归检查，不能证明每篇自然或没有其他遗漏。
