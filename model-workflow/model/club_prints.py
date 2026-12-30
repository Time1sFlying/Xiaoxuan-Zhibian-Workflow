"""Small original graphic covers. Match topic + separate evidence, never a club name or a venue."""
import hashlib
import json
from pathlib import Path
import re

from . import scene_art

ROOT=Path(__file__).resolve().parents[1]/"themes"
_RULES=(
    # Specific media and activities precede their wider families. A book
    # exhibition about seals is a book exhibition; a radio series is not a talk.
    ("paperdoor",r"纸艺|卡纸|立体书|机关卡|贺卡|拉条|[开推拉]门|小猫",r"机关卡|纸[门窗].{0,16}拉条|拉条.{0,12}(?:装|卡纸|猫)|卡纸.{0,18}(?:门|窗|猫)|拉开.{0,8}纸门"),
    ("foley",r"拟音|音效|配音|雨|声场|声音实验",r"拟音|敲.{0,5}伞布|雨声.{0,12}(?:录制|配音|录音)|(?:为|给).{0,15}(?:默片|无声短片|画面).{0,5}配[上了]?声音"),
    ("dialect",r"家乡话|方言|乡音|买菜|问价|菜场|菜市|[把根]葱",r"(?:家乡话|方言|母语|乡音).{0,19}(?:菜[价摊市场牌]|买菜|卖菜|问价)|(?:菜[市摊场牌]|买菜|问价).{0,18}(?:家乡话|方言|乡音)"),
    ("busgame",r"公交|转乘|换乘|巴士|末班车|桌游|棋盘",r"(?:公交|换乘|巴士|地铁).{0,12}(?:桌游|棋盘|棋子|抽卡)|(?:棋盘|棋子|桌游|目的地卡).{0,20}(?:车票|公交站|换乘|公交路线)"),
    ("shadow",r"影子|人影|树影|光影|摄影|拍照|扫街",r"(?:拍[下摄照]?|镜头|取景[框器]?|构图).{0,9}(?:树影|影子|人影|投影|剪影)|(?:树影|影子|人影|剪影).{0,14}(?:取景|拍照|构图|快门)"),
    ("steambun",r"花卷|蒸点|面点|面食|中式点心|馒头",r"(?:蒸|捏|做|教|拧|压|锅|屉|摆|成形|卷).{0,12}花卷|花卷.{0,12}(?:卷|蒸|锅|压|拧|捏)|(?:擀|卷).{0,10}面[片团].{0,24}葱花"),
    ("broadcast",r"校园广播|广播剧|广播节目|校园电台|广播站",r"广播(?:栏目|节目|台|剧|社)|播(?:出|音|送)|电台|收听|主播|点歌"),
    ("bookshow",r"书展|图书展|书籍展|阅读节|读书日",r"图书展|主题书展|本次书展|本次展览|展出.{0,16}(?:书|典籍)|选书|书目|书籍"),
    ("immersive",r"(?i:\bVR\b|VR体验)|虚拟现实|虚拟实境",r"体验(?:者|[甲乙]|.{0,10}触感|古|[《“])|互动|沉浸|头显|虚拟|手柄|漫游|场次|头盔"),
    ("rubbing",r"版画|拓印|木刻|刷印|雕版|古籍匠心|活字印刷|印刷术",r"印出|墨(?:色|汁)|刷印|滚筒|墨版|雕版|版画|拓印|印制|刻版|活字"),
    ("dyebath",r"扎染|染布|染色|蓝染|手作|非遗",r"扎染|蜡染|蓝染|靛蓝染|浸染|夹缬|绞缬"),
    ("binding",r"线装书|古籍|装帧|装订|书籍制作|图书馆文化",r"古籍|书线|书帖|装帧|线装书|装订|书脊|锁线"),
    ("seal",r"篆刻|印章|刻印|金石|篆印|印石",r"印谱|印章|金石|刻印|篆刻|钤印|印石|印面|肖形印"),
    ("seeds",r"种子|播种|发芽|育苗|菜园|香草|种植",r"种子|播种|育苗|菜园|种植|香草|叶菜|幼苗|菜地|分苗|冒芽"),
    ("choir",r"合唱|阿卡贝拉|人声乐团|人声合唱|歌咏",r"声部|合唱|曲目|伴奏|轮唱|歌唱|指挥|歌声|歌咏|演唱|齐唱"),
    ("classical",r"古典音乐|交响乐|小提琴|大提琴|弦乐|室内乐|协奏曲",r"古典音乐|交响乐|弓弦|提琴|演奏|管弦|交响|协奏|乐章|弦乐"),
    ("volley",r"排球|排协|沙排|气排|女排|男排",r"排球|男排|女排|排球队|赛程|赛制|三局两胜|拦网|扣球|二传|接应|发球|小组赛|决赛"),
    ("noodles",r"食堂|面食|拌面|面条|面馆|拉面|餐桌|家乡味道|美食",r"面条|葱油面|拌面|臊子面|拉面|煮面|面食|擀面|面团|揉面|汤面"),
    ("fieldrec",r"声音(?:漫步|散步|地图|采集)|环境音|录音|采音|采声|声景|听校园",r"录音|录制|录下|采集|收音|耳机|话筒|麦克风"),
    ("starchart",r"星盘|星图|天文|星座|星空|识星|观星|星象|辨星|大三角|四边形",r"星图|星盘|星座连线|星卡|辨认星座"),
    ("go",r"围棋|五子棋|智力运动|棋类|棋赛|棋艺",r"围棋|五子棋|黑白棋子|黑白子|连五|打劫|布局定式"),
    ("board",r"智力运动|国际象棋|棋类|棋赛|棋艺|(?<!中)国象",r"国际象棋|(?<!中)国象|王车易位|西洋棋"),
    ("taichi",r"太极",r"太极|八法五步|杨氏.{0,4}拳|陈氏.{0,4}拳|八卦掌"),
    ("charity",r"义卖|公益市集|慈善|旧书|助学|募捐|捐赠|捐书|以书换书|换一本(?:新)?书",r"义卖|筹集善款|善款|募捐|募得|捐款|爱心款|捐赠|售书收入"),
    ("library",r"图书馆|书屋|馆员|书架|借阅|书刊",r"上架|排架|借阅|归还|借书|书库|书架|馆藏|找书|书脊|图书馆服务|资源推荐"),
    ("crew",r"志愿者|志愿岗|志愿服务招募|招募志愿|招募工作人员",r"排班|班次|名额|时段|招募|工作岗位|值班|志愿者|志愿岗"),
    ("radio",r"无线电测向|业余无线电|电台测向",r"测向|电台|找台|收发机|发射机|呼号|频率|电波"),
    ("joinery",r"鲁班锁|孔明锁|榫卯",r"榫卯|鲁班锁|孔明锁|拆解|拼装|解锁|木件"),
    ("wheel",r"修车|车检|自行车|便民|维修|单车|检修摊",r"(?:维修|检修|调试|检查|检修保养).{0,5}(?:自行车|单车)|(?:自行车|单车).{0,6}(?:维修|检修|修理|调试|保养)|车闸|补车胎|上链条油|换内胎"),
    ("circuit",r"半导体|电路|硅片|芯片|微电子|晶圆|[“「]芯[”」]",r"晶圆|芯片|电路板|集成电路|硅片|光刻|焊接|半导体"),
    ("badminton",r"羽毛球|羽协|羽球",r"羽毛球|混双|女双|女单|男单|男双|挥拍|扣杀|友谊赛"),
    ("basket",r"篮球|篮协|街球",r"球队|篮下|篮球|投篮|决赛|赛制|队伍|联赛|球场|选手|赛程|运球|上篮|三分球"),
    ("river",r"龙舟|划艇|赛艇|皮艇|独木舟|划船|皮划艇",r"龙舟|赛艇|划艇|竞速|划桨|皮划艇|水道|赛道|舟艇"),
    ("course",r"越野|定向赛|定向跑|校园定向|定向挑战|校园寻宝|徒步",r"跑步|路线|地图|组队|打卡|定向|检查点|徒步|徒行|公里"),
    ("paper",r"剪纸|纸雕|窗花|纸上|纸艺|剪花",r"剪纸|纸雕|团花|窗花|纸艺|镂空|花样|剪花"),
    ("stamps",r"游园|嘉年华|闯关|打卡|集章|集印|集点|市集|集市",r"积分卡|打卡券|盖章(?!纸质|材料|申请|扫描|手续|上交|回执|文件)|印章|集章|打卡单|集点|闯关卡|盖印"),
    ("singer",r"歌手|好声音|歌唱比赛|歌唱大赛|独唱赛|歌唱赛",r"赛道|演唱|歌唱|歌手|选手|总决赛|登台|预赛|观看演出"),
    ("fair",r"嘉年华|集市|市集|游园|文化节|社团.{0,5}(?:招新|纳新)",r"摊位|设摊|展位|摊主|摊点|摆摊|逛摊|集市|招新处|社团展示|展示帐篷|现场讲解社团|特色主题展区"),
    ("vinyl",r"音乐|民谣|乐队|歌曲|歌手|摇滚|唱片|乐团|演唱",r"弹唱|排练|演奏|合奏|演唱|曲目|合唱|歌曲|吉他|唱片|独奏|乐团|音乐学院.{0,16}赛道|观看演出|演出曲目"),
    ("quiz",r"答题|习题|知识竞赛|知识大赛|知识挑战|问答赛",r"答题|习题|试卷|抢答|题目|知识竞赛|知识大赛|答卷"),
    ("draft",r"征稿|征文|投稿|征集|写作|文创设计|主题活动|创作",r"征集|征文|征稿|写作|来稿|投稿|撰写|作品要求"),
    ("talk",r"讲座|访谈|演讲|辩论|圆桌|座谈|分享会|沙龙|交流会",r"主讲|提问|答疑|交流|现场|发言|互动|嘉宾|分享|演讲|辩题|辩手|立论|辩论|主讲人|讲座将"),
)
_KEYS={"print_"+r[0] for r in _RULES}|{"print_calendar"}
CANCEL=re.compile(r"暂停|改期|延期|另行通知|取消(?!(?:参赛|报名|获奖|评奖|比赛|评优|入选|参与)?资格)|计划有变|仅作示例|待定|不再举行|改为线上")
SHIFT=re.compile(r"(?:时间|赛程|日期|安排|地点).{0,15}(?:变更|调整|改变)|推迟[到至]|延期[至到]|[改移][在至到]|"
                 r"(?:原定|由|从).{0,44}(?:改为|调整为|调整至|提前至|推迟)")
DOUBT=re.compile(r"未能|未安排|禁止|例如|举例|原本|往年|去年|上届|不含|不再|不涉及|不包含|没有|不会|不设|仅供参考|视频回放|改为|取消(?!(?:参赛|报名|获奖|评奖|比赛|评优|入选|参与)?资格)|不安排|暂不")


def catalog(root=ROOT):
    """A missing or replaced file disables only that design."""
    try:
        rows=json.loads((root/"社团版画.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return {}
    result={}
    if not isinstance(rows,dict):
        return result
    for k,row in rows.items():
        if k not in _KEYS or not isinstance(row,dict):
            continue
        if any(not isinstance(row.get(field),str) or not 1<=len(row[field])<=n or
               re.search(r"[<>\x00-\x1f]",row[field]) for field,n in (("label",12),("alt",90))):
            continue
        colors=row.get("colors")
        if not isinstance(colors,list) or len(colors)!=5 or not all(
                isinstance(c,str) and re.fullmatch("#[0-9a-fA-F]{6}",c) for c in colors):
            continue
        p=root/(k+".png")
        try:
            if p.is_symlink() or p.stat().st_size>1_500_000:
                continue
            data=p.read_bytes()
        except OSError:
            continue
        if (data[:24]!=b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x05\xdc\x00\x00\x03\xE8"
                or hashlib.sha256(data).hexdigest()!=row.get("sha256")):
            continue
        result[k]=row
    return result


PRINTS=catalog()
BY_HASH={r["sha256"]:k for k,r in PRINTS.items()}


def match(facts):
    title=facts.get("name","")
    detail=facts.get("detail","")
    if not title or not detail or not PRINTS:
        return ""
    # A department name in a byline, a room address, or logistics assigned
    # to staff alone is never enough to establish a subject.
    body=scene_art.public_evidence(detail)
    if facts.get("mode")=="通知":
        if ("print_calendar" in PRINTS and SHIFT.search(body) and
                not re.search(r"取消|(?:尚未|并未|未|不|无|没有|暂未|拟|计划|可能|拟将|或将|预计|建议)(?:有|做|作|进行|做出|作出)?(?:调整|变更|改变|改为|改至|改到|推迟|延期)|待定|已撤回|另行通知",body)):
            return "print_calendar"
        return ""
    # Only the outdoor segment fell through. The report must positively
    # record an indoor chart exercise and cannot imply outdoor photography.
    # This narrow exception never clears a cancellation of the entire event.
    if (facts.get("mode")=="回顾" and re.search("星图|星盘|星卡|辨认星座",body)
            and re.search("室内|教室|报告厅|投影|天花板",body)):
        status=re.sub(r"取消[了]?(?:上天台|上屋顶|上楼顶|户外观测|露天观星|室外观测)(?:的)?(?:环节|部分|项目)", "",body)
    else:
        status=body
    # A separate call for stall bidders does not move the public market.
    # Keep a later change to the market itself visible to the normal check.
    if re.search(r"集市|市集",title) and re.search(r"逛摊|开放摊位",body):
        status=re.sub(r"(?m)^竞标答辩暂定[\d月日号周一二三四五六七八九十天（）：:上午下午晚点时分至~— \-]{3,32}[，,]具体安排另行通知[。！]?$","",status)
    if facts.get("mode") not in ("预告","回顾") or CANCEL.search(title+status) or DOUBT.search(title):
        return ""
    sentences=[s for s in re.split("[。！？；\n]",body) if not scene_art._NOT_A_SCENE.search(s)
               and not (facts.get("mode")=="预告" and scene_art._HISTORY.search(s))]
    for key,topic,evidence in _RULES:
        if not re.search(topic,title) or "print_"+key not in PRINTS:
            continue
        if (key=="stamps" and re.search(r"社团(?:嘉年华|招新|纳新|文化节|博览会)",title)
                and any(re.search(r"展示帐篷|社团摊位|特色主题展区",s) for s in sentences)):
            continue
        if key=="starchart" and not re.search("室内|教室|报告厅|投影|天花板|桌面|纸质|转动星盘|手绘星图",body):
            continue
        lines=[s for s in sentences if re.search(evidence,s)]
        if lines and not any(DOUBT.search(s) or any(scene_art._EXCLUDE.search(s[:m.start()])
                             for m in re.finditer(evidence,s)) for s in lines):
            return "print_"+key
    return ""
