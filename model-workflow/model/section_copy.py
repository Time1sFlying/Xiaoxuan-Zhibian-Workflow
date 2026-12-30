"""A short article is a sequence of reader decisions, not a list of departments.

The same selection policy works for a confirmed form, an offline answer sheet
and a configured writer. Drawing and Word styles remain entirely local.
"""
import re

from . import editorial, participation, reader_line

# Prefer the most consequential distinction. Each recipe uses only signals
# in the verified public description. Never classify a club by account name.
RECIPES = (
    ("access", r"没报上|未能报名|未成功报名|没抢到|未报上|无需预约|仅限旁听|只可旁听",
     "先回答没报上或只能旁听的人还能参加什么，再单写需要名额或资格的部分。别把一个环节的门槛套给整个活动。"),
    ("submission", r"每人限投|征集作品|投稿者|作品(?:格式|简介|征集|提交)|参赛作品|投稿要求|征稿",
     "先写读者能交什么作品，再把格式、数量和署名放到投稿前能逐项检查的位置。保留原创、使用范围和授权条件，分清建议和硬性要求。"),
    ("talk", r"授课|讲座|开讲|课上|讲授|课堂|互动答疑|专题报告|讲解.{0,10}(?:构图|光影)",
     "选一个听众真正会碰到的小问题，紧接着点明课上会讲的内容。材料写了交流或答疑才邀请提问。讲解和动手体验要分清，不能预告现场实操或保证学会。"),
    ("shelf", r"供.{0,6}借阅|专栏.{0,12}借阅|荐书|图书推荐|书籍推荐|书单|馆藏",
     "先指出读者在哪一排书或者哪类作品里可以选一本，原文没写具体书名就用书类。分清借阅、评选和征稿，别把其他项目条件带进来。"),
    ("team", r"球权|替补|组队参赛|参赛队伍|上场队员|开球",
     "先说明凑几个人能报一队，把替补和上场人数分开。首次球权、抽签、签到各归其主。队长、球员和裁判各有时间时只写明对应人，天气预案单独保留。"),
    ("screening", r"集体观看|观影交流|组织观影|观影活动|放映影片|放映电影|映后",
     "片名确有放映依据才放进标题。用一个看电影时能想一想的问题引出交流，不能编剧情、台词或嘉宾。注意区分简介里举的例子和正式片单。"),
    ("score", r"必答题?|附加题|同分|加分题|不扣分|计分|评分标准|赛制|得分",
     "让人先读懂要不要答、怎么算分。必做与可选分别说，同分办法贴着计分规则。不要从比赛名称猜题型。"),
    ("stage", r"弹唱|独奏|合奏|返场|舞台|演唱|表演曲目|场灯|乐队|剧目",
     "用声音、视线或场地引人入场。节题跟着一个具体变化走，把观看礼仪、进出规定另说。排练和到岗时间不能当开场。"),
    ("play", r"接力|轮流扮演|追赶|游戏规则|对战|桌游|分队|轮换角色|派对游戏|互动游戏|角色扮演游戏",
     "从轮到自己那一下写起，交代谁先动、交给谁、怎么换人。活动对象和安全规则单独讲清楚，不做效果承诺。"),
    ("make", r"动手|制作|绘制|拼装|折叠|编织|拓印|组装|手绘|冲煮|拍摄|创作",
     "用一个看得见的物件开头。节题写动词和对象，分开示范、自己尝试和结束时能看到的变化。不要把备品或展示品写成赠品。"),
    ("view", r"观看|观影|放映|展览|旁观|示范|观测|观察",
     "给读者一个观察对象，让第二节指出视角或动作的变化。只有观看资格时不要邀请上手，不预告没有依据的结果。"),
)
_FIXED=re.compile(
    r"没报上|未成功报名|仍可参加|也可以参[加观]|不得|必须|严禁|禁止|请勿|不许|保持安静|"
    r"弃权|替补|另行通知|限投|每人最多|作品.{0,10}(?:格式|原创|使用权)|投稿者|参赛者自行|无偿使用|肖像权|[Jj][Pp][Ee]?[Gg]|(?:比例|尺寸)建议|"
    r"请[随先带]|需要告知|同分|不扣分|有机会|避免摔倒|注意安全|提前离开|以.{0,12}为准"
)
_HEADING=re.compile(r"^##\s+([^#\r\n]+)$")
_RESERVED=re.compile(
    r"[*_`|<>\[\]￥\\/＠@#\d０-９]|[零一二三四五六七八九十百千万]+[日时点月人元名]|"
    r"免费|福利|必得|扫码|报名[口入处]|报名方式|活动信息|截止|电话|费用|学分|二维码|"
    r"限额|公告|通知|转发|领取|征集|截止|安排如下|主办|承办|取消|暂停|延期|改期|保证|确保|[。！：:]"
)


def lesson(text):
    return next(((key, rule) for key,pattern,rule in RECIPES if re.search(pattern,text)),
                ("scene","开头说一件现场能看到的事。只有读者关心的问题换了，才另起一节。"))


def locked(text):
    """Keep full sentences carrying non-obvious limits, choices and exceptions."""
    return list(dict.fromkeys(s.strip() for s in re.split(r"(?<=[。！？])|\n",text)
                             if s.strip() and (_FIXED.search(s) or editorial.LIMIT.search(s))))


def instruct(text):
    key,rule=lesson(text)
    title = {
        "access":"读者确实会犹豫能否参加，可以直问，第一段把能参加的部分说清楚。",
        "submission":"把投稿对象或作品题材写进题目，别把评奖写成保证得到的奖励。",
        "talk":"题目点出一件想弄懂的事，正文只说明会讲什么，不虚构老师的回答。",
        "shelf":"从书架、读者或具体的作品类别起题，别用阅读口号。",
        "team":"标题先让人认出是哪项比赛，再说组队、替补或开场这件事。",
        "screening":"用片名和观影动作起题，或者把交流留在散场前。",
        "score":"题目点明比赛或环节，再挑一个影响决策的规则。只有结果能直接回答时才用问句。",
        "stage":"像约同学去听、去看一样起题，让地点或声音带出演出。别连问几次让读者猜。",
        "play":"让一件大家熟悉的道具或一个动作带出玩法，先说有什么变化。",
        "make":"把材料、作品或动手的动作放进标题，读者可以一眼认出要做什么。不要暗示可以带走作品。",
        "view":"用具体的观察对象或观看角度起题，给读者一个看点。",
    }.get(key, "用一句具体陈述让人认出活动。")
    if key=="screening" and not re.search(r"《[^》]+》",text):
        rule+="原文没有明确片名。只从画面、构图等已有细节写感受，别给读者出选择题。"
        title="用看电影时会留意的一个细节起题，别补造片名。"
    if key=="play" and re.search(r"派对游戏|互动游戏|桌游",text):
        rule+="从玩家能看到或不知道的一件事开头。举例不能写成已选游戏或固定道具。"
    return [rule, title + "有实际疑问才问。标题问过，导语就回答。备选题换个角度和句式。",
            "先写一段短导语。正文通常分一到两节，优先把最有用的区别写在节题里。"
            "每个节题是 body 数组里单独一项，以 ## 和一个空格开头，后接四至十二字，"
            "带上本节的具体物件、动作或读者会问的问题。节题后紧跟一两段回答。"
            "没有足够素材就少写一节。不要在节题中写日期、人数、报名入口、条件或承诺。"
            "不重复导语和标题，不得把标题当作正文唯一的事实依据。"]


def _safe_heading(title):
    return (2<=len(title)<=16 and not _RESERVED.search(title)
            and not editorial.INTERNAL.search(title)
            and not re.match(r"^(?:序言|导语|开头|正文|结尾|小标题|第一节|第二节|第三节|活动(?:介绍|背景|流程|目的))",title))


def prepare(raw, fact, audit=None):
    """Require an ordinary paragraph before and after each section marker.

    The regular factual guard still runs on every surviving field. Unsafe
    formatting can be dropped independently, but a lost condition invalidates
    the prose. Do not silently accept the first half of an interrupted answer.
    """
    body=raw.get("body")
    if not isinstance(body,list) or not 1<=len(body)<=24 or not all(isinstance(r,str) and r.strip() for r in body):
        raise ValueError("未收到完整的分节段落")
    body=[r.strip() for r in body]
    # A single unsupported opening question is dispensable only before an
    # independent paragraph. Never drop a condition, an answer or a real step.
    if (len(body)>1 and re.fullmatch(r"[^。！!？?\n]{3,35}[？?]",body[0])
            and not body[1].startswith(("#", "是的", "对，", "可以。", "可以，", "不行", "当然", "不用", "能。", "不能。"))
            and (raw.get("title")==body[0] or not locked(body[0])) and body[0] not in fact["detail"]):
        reason=("与标题重复" if raw.get("title")==body[0] else
                reader_line.changes_choice(body[0],fact["detail"]))
        if reason:
            body=body[1:]
            if audit is not None:
                audit["leadOmitted"]=reason
    paragraphs=[]
    proposed=None
    accepted=set()
    for line in body:
        line=line.strip()
        if "\n" in line or "\r" in line:
            raise ValueError("分节段落中有多余换行")
        if line.startswith("#"):
            mark=_HEADING.fullmatch(line)
            proposed=mark[1].strip() if mark else None
            continue
        if (proposed and paragraphs and len(accepted)<3 and proposed not in accepted
                and _safe_heading(proposed) and proposed.rstrip("？?") not in line[:len(proposed)+1]):
            paragraphs.append("## "+proposed)
            accepted.add(proposed)
        proposed=None
        paragraphs.append(line)
    if not paragraphs or proposed:
        raise ValueError("分节内容不完整")
    prose="\n".join(r.replace("**","") for r in paragraphs if not r.startswith("## "))
    source=fact["detail"]
    if any(prose.count(s)!=1 for s in locked(source)) or participation.missing(source,prose):
        raise ValueError("分节稿遗漏或重复了参与条件")
    return dict(raw,body=paragraphs)


# On a machine without a writer, find meaningful transitions without
# paraphrasing the material, making promises or inserting model text.
_LOCAL = (
    (r"参赛选手必须|参赛队伍|替补","先看组队要求"),
    (r"运动员必须|比赛开始前","开赛前"),
    (r"映后交流|观影感受|交流心得、畅谈","看完聊聊"),
    (r"作品格式|[Jj][Pp][Ee]?[Gg]|每人限投","提交前对一遍"),
    (r"互动答疑|交流拍摄|拍摄难点|现场提问","带着问题来"),
    (r"影片.{0,24}(?:构图|光影)|镜头语言","留意画面"),
    (r"(?:光影|电影|镜头).{0,25}(?:交流|讨论)|围绕摄影技巧","看完聊聊"),
    (r"(?:抽到|抽取).{1,45}卡","轮到你抽卡"),
    (r"构图技巧|光影运用|情绪捕捉","看光，也看人"),
    (r"供.{0,6}借阅","挑一本书"),
    (r"进出|演唱时|演唱和独奏时|关门|散场|安静离场","进出时请留意"),
    (r"附加题|加分题","附加题怎么算？"),
    (r"提前离开|活动期间不许|请勿携带|入场须知","到场前记得看"),
    (r"圆桌","圆桌边"),
    (r"制作体验|手绘|上色|彩绘","动手这一环"),
    (r"接力|轮到下一位|传给下一位","换你接手"),
    (r"拼装|组装|拼搭","怎么拼起来？"),
    (r"交流作品|作品交流|展示作品","看看大家的作品"),
    (r"吉他弹唱|双人弹唱|乐队登场|独奏曲","听听现场的声音"),
)


def local(text):
    """A conservative rule baseline. Preserve every sentence and its order."""
    if len(text)>750 or re.search(r"(?m)^\s*(?:#|>|[-*•]|\d{1,2}[.、])",text):
        return text
    rows=[s.strip() for s in re.split(r"(?<=[。！？])|\n",text) if s.strip()]
    if len(rows)<3:
        return text
    result=[]
    used=set()
    last=-2
    for i,s in enumerate(rows):
        if i and i-last>=2 and len(used)<2:
            label=next((title for probe,title in _LOCAL if re.search(probe,s)),None)
            if label and label not in used and not re.search(r"取消|不再|暂停|原定|改为|仅限观看",s):
                result.append("## "+label)
                used.add(label)
                last=i
        result.append(s)
    return "\n\n".join(result)
