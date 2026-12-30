"""Optional styled DOCX editions built from the same approved text and pictures.

Only short structural labels and rules become graphics. The body, event fields,
warnings, contact details and credits stay editable. No browser or model needed.
"""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
import re
import subprocess

from docx import Document
from docx.shared import Pt, RGBColor
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from . import publication, xiumi_art, xiumi_flow
from .word import picture, _atomic_word
from .word_preview import MAX_COMPANION_BYTES

OUTPUT = "秀米排版稿.docx"
NAMES = publication.XIUMI_STYLES
LABEL = "插画题签 · "
DESCRIPTIONS = {
    "post": "纸飞机引出问题，信封边线收住活动信息",
    "leaf": "两侧枝叶，中间短题，适合手作和阅读",
    "press": "撞色切角和粗线，适合招新、集市和比赛",
    "film": "深色票面和齿孔，适合放映、演出和摄影",
    "orbit": "弧形星轨和星芒，适合夜观和科普",
    "brew": "手冲滤杯、咖啡豆和暖色杯碟，适合咖啡品鉴",
    "joint": "拼合木件和制图刻线，适合模型搭建、榫卯与木作",
    "track": "转弯跑道与接力色带，适合跑步、球类和团队游戏",
}
PROTECTED = re.compile(
    r"[/@#]|https?:|www\.|[0-9０-９]|二维码|https|电话|入口|名额|截止|费用|免费|收费|须知|取消|延期|改期|暂停|变更|已满|已结束|试稿|请勿|"
    r"报名[请需须后成截时]|请[于在]|联系人|地址|参与条件|不得|严禁|务必|待定|待确认|禁止|无需|无须|不必|不能|只限|仅限|须先|必须|只可|不允许|不可|[零一二三四五六七八九十百]+[人名元日点时月]|周[一二三四五六日天]",
    re.I,
)
STEP = re.compile(r"^第[一二三四五六七八九十]+(?:步|轮|幕|次|节|遍|站|章|部分|回|场)")


def recommend(facts, plan):
    explicit = plan["reader"].get("xiumiStyle", "auto")
    if explicit in NAMES:
        return explicit, "沿用投稿格式指定的样式"
    # Look at the activity itself before the hosting organisation. E.g. a
    # psychology club may hold a relay and an astronomy club may run a concert.
    patterns = [
        ("星空|星座|观星|天文|望远镜|夜观|航天|观月|流星雨|天体物理|天文学", "orbit", "星空与天文主题"),
        ("放映|观影|影展|话剧|音乐|晚会|演唱|戏剧|摄影|舞台|演出|电影|弹唱", "film", "摄影或演出类活动"),
        ("咖啡|手冲|拉花|咖啡豆", "brew", "以咖啡为主题，杯碟和手冲器具与活动内容呼应"),
        ("榫卯|木作|木工|木制|木桥|斗拱|拱桥|模型搭建|木艺", "joint", "木构与拼装主题，题签使用木件和制图线"),
        ("丢手绢|毽子|呼啦圈|踢毽|接力赛|跳绳|趣味运动|田径|夜跑|跑步|长跑|马拉松|跳远|拔河|羽毛球|乒乓球|篮球|足球|排球|运动会|飞盘赛|极限飞盘|飞盘分组赛|越野|彩虹跑", "track", "运动或团队游戏，跑道线条提示动作和轮次"),
        ("自然|植物|环保|园艺|手作|拓印|帆布|读书|图书|书籍|书社|花艺|植树|插花|阅读|茶艺|手工|竹编|好书推荐|荐书|观鸟|旧衣|织补|拼布|正念", "leaf", "阅读、自然或手作主题"),
        ("招新|联赛|球赛|比赛|大赛|竞赛|市集|运动|嘉年华|文化节|游园|义卖|挑战", "press", "适合快速扫读的招募或比赛"),
    ]
    title=facts.get("name","")
    # A secondary illustration should not change the topic. Only strong
    # action cues in the confirmed detail can refine a generic title.
    detail=facts.get("detail","")
    specialty = next((key for key,pattern in (
        ("film",r"观看影片|放映电影|观看《|观影交流"),
        ("joint",r"榫卯|木构|斗拱|木工|木制.{0,5}拼装"),
        ("track",r"毽子|呼啦圈|接力赛|拔河|跳绳|踢毽|田径"),
        ("brew",r"(?:手冲|品鉴|意式|制作)咖啡|咖啡(?:机|师|品鉴)"),
    ) if re.search(pattern,detail)),None)
    main=next(((key,reason) for regex,key,reason in patterns if re.search(regex,title)),None)
    if main and (not specialty or main[0] not in ("leaf","press")):
        return main
    if specialty and not re.search("阅读|读书|花艺|绘画|茶艺|帆布|程序设计|辩论",title):
        return next((k,v) for _,k,v in patterns if k==specialty)
    if main:
        return main
    for regex,key,reason in patterns:
        if re.search(regex,facts.get("account","")):
            return key,reason
    if plan["edition"]=="guide":
        return "press", "指南优先突出参与信息"
    if plan["edition"]=="album":
        return "film", "按场景组织的图录"
    return "post", "让问题和读者来信先开口" if plan["edition"]=="letter" else "简短分节，保留正文阅读顺序"


@dataclass(frozen=True)
class Mark:
    position: int       # original paragraph index, before any insertions
    role: str           # head/end replace; top/pause precede; bottom follows
    text: str = ""
    first: bool = False
    after_art: bool = False

    @property
    def alt(self):
        return LABEL+self.text if self.role=="head" else {
            "top":"信息框上沿","bottom":"信息框下沿","pause":"章节分隔","end":"分隔线"
        }[self.role]


def components(plan, facts):
    """Move no text. Promote only stand-alone headings, never inline emphasis."""
    p = plan["reader"]
    rows = [b for b in plan["blocks"] if b.get("reading") != "metadata"]
    fixed = [facts.get(k) for k in ("name","date","place","signup","deadline","audience","account")]
    fixed += list(facts.get("required") or [])
    marks = []
    count = 0
    frames = 0
    for i, row in enumerate(rows):
        kind, role = row["type"], row.get("reading","")
        if kind == "rule":
            if i and i+1<len(rows):
                marks.append(Mark(i,"end"))
            continue
        if kind == "fact" and p.get("xiumiFrame","edges")=="edges" and frames<2:
            if i and rows[i-1]["type"]=="fact":
                continue
            stop=i
            while stop<len(rows) and rows[stop]["type"]=="fact":
                stop+=1
            group=rows[i:stop]
            labels={b["label"] for b in group}
            if len(group)>=2 and labels.intersection({"时间","地点","对象","报名截止"}):
                marks.extend([Mark(i,"top"),Mark(stop-1,"bottom")])
                frames+=1
            continue
        if p["titles"]=="text" or count>=8 or kind not in ("section","subheading","paragraph"):
            continue
        title=publication.plain(row)
        if kind=="paragraph":
            if (not row.get("runs") or not all(r.get("bold") for r in row["runs"])
                    or role in ("notice","subject","brand") or i+1>=len(rows)):
                continue
            if not STEP.search(title) and not title.endswith(("？","?")):
                continue
            if rows[i+1]["type"] in ("credit","rule","fact","section"):
                continue
        if (not 2<=len(title)<=24 or title.strip()!=title or PROTECTED.search(title)
                or any(isinstance(v,str) and v and v in title for v in fixed)
                or re.search(r"[\r\n\t]|[^\u0020-\u007e\u2000-\u206f\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]",title)):
            continue
        if marks and marks[-1].role=="head" and marks[-1].position==i-1:
            continue
        marks.append(Mark(i,"head",title,role=="lead",bool(i and rows[i-1]["type"]=="image")))
        count+=1
    # A run of long body paragraphs without illustration gets one breathing
    # point at a paragraph boundary. Avoid interrupting numbered instructions.
    if p["gap"]>=6:
        barriers={m.position for m in marks}
        flow=[]
        for i,row in enumerate(rows):
            if (row["type"]!="paragraph" or row.get("reading") or i in barriers
                    or any(t.get("bold") for t in row.get("runs",[]))):
                flow=[]
                continue
            flow.append(i)
            if (len(flow)>=6 and sum(len(publication.plain(rows[n])) for n in flow)>=280
                    and not any(re.match(r"^(?:第|[（(]?\d|[一二三四五六七八九十]+[、.])",publication.plain(rows[n])) for n in flow)):
                marks.append(Mark(flow[len(flow)//2],"pause"))
                break
    return sorted(marks,key=lambda mark:mark.position)


def check_content(data, original, marks, cuts=None):
    """Compare native text and all picture positions after saving the package.

    Empty strings denote the paragraph of an inserted image. Only the exact
    short headings and rules deliberately replaced by graphics may disappear.
    """
    by_role = {(m.position, m.role) for m in marks}
    expected = []
    continuation = []
    for i,row in enumerate(original):
        if (i,"top") in by_role or (i,"pause") in by_role:
            expected.append(("",1))
        cut=(cuts or {}).get(i)
        if (i,"head") in by_role or (i,"end") in by_role:
            expected.append(("",1))
        elif cut and not row[1]:
            expected.append((row[0][:cut],0))
            continuation.append(len(expected))
            expected.append((row[0][cut:],0))
        else:
            expected.append(row)
        if (i,"bottom") in by_role:
            expected.append(("",1))
    with ZipFile(BytesIO(data)) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        actual = [("".join(v.text or "" for v in p.findall(".//{*}t")),len(p.findall(".//{*}blip")))
                  for p in document.findall("./{*}body/{*}p")]
    if actual != expected:
        raise ValueError("排版稿的文字或图片位置核对未通过")
    return continuation


def make_word(source, rows, marks, images, style, *, continuation=None):
    """Change only the marks on a private copy of the original editable Word."""
    doc=Document(BytesIO(source))
    paragraphs=doc.paragraphs
    if len(rows)!=len(paragraphs) or len(paragraphs)>1800:
        raise ValueError("原稿与版式不同步")
    original = [("".join(el.text or "" for el in par._p.xpath(".//w:t")),
                 len(par._p.xpath(".//a:blip"))) for par in paragraphs]
    ink,_,pale=xiumi_art.COLORS[style]
    framed=set()
    start=None
    for m in marks:
        if m.role=="top":
            start=m.position
        if m.role=="bottom" and start is not None:
            framed.update(range(start,m.position+1))
            start=None
    for index,(row,par) in enumerate(zip(rows,paragraphs)):
        if row["type"]=="fact" and index in framed:
            shade=OxmlElement("w:shd")
            shade.set(qn("w:fill"),pale[1:])
            par._p.get_or_add_pPr().append(shade)
            if par.runs:
                par.runs[0].font.color.rgb=RGBColor.from_string(ink[1:])
        elif row["type"] in ("paragraph","quote","section","subheading") and row.get("reading")!="notice":
            for run in par.runs:
                if run.bold or row["type"] in ("quote","section","subheading") or row.get("reading")=="lead":
                    run.font.color.rgb=RGBColor.from_string(ink[1:])
    for mark, raw in zip(marks,images,strict=True):
        ref=paragraphs[mark.position]
        if mark.role in ("top","pause"):
            par=ref.insert_paragraph_before()
        elif mark.role=="bottom":
            par=Paragraph(OxmlElement("w:p"),ref._parent)
            ref._p.addnext(par._p)
            ref.paragraph_format.keep_with_next=True
            ref.paragraph_format.space_after=Pt(2)
        else:
            if mark.role=="head" and ref.text.replace("\n","")!=mark.text:
                raise ValueError("小标题和原稿不一致")
            par=ref.clear()
            props=par._p.pPr
            if props is not None:
                par._p.remove(props)
        picture(par,raw,5.4,mark.alt)
        pf=par.paragraph_format
        pf.keep_with_next=mark.role!="bottom"
        pf.space_before=Pt(2 if mark.role in ("bottom","top") else 5)
        pf.space_after=Pt(2 if mark.role in ("bottom","top") else 4)
        # A tiny paragraph mark avoids adding the document's full body line
        # below an inline graphic; the graphic itself keeps its physical size.
        par.runs[0].font.size=Pt(2)
    cuts={}
    for i,(row,par) in enumerate(zip(rows,paragraphs)):
        if original[i][1] or not par.text:
            continue
        cut=xiumi_flow.split_index(row,par.text)
        if cut and xiumi_flow.split_paragraph(par,cut):
            cuts[i]=cut
    buf=BytesIO()
    doc.save(buf)
    data=buf.getvalue()
    confirmed=check_content(data,original,marks,cuts)
    if continuation is not None:
        continuation.extend(confirmed)
    return data


def variants(root, plan, facts, source, notices):
    """Produce one ready-to-use file and return choices for the offline reader.

    The companion is a compact native Word generated by this same request.
    Never use an uploaded document or a user-supplied Word as an XML template.
    """
    p=plan.get("reader")
    if not p or p.get("xiumiStyle")=="off" or not source:
        return []
    rows=[b for b in plan["blocks"] if b.get("reading")!="metadata"]
    marks=components(plan,facts)
    if not marks or not any(mark.role!="end" for mark in marks):
        return []
    if not source.is_file() or source.stat().st_size>MAX_COMPANION_BYTES or len(rows)>1800 or len(marks)>40:
        notices.append("稿件较大，已保留原稿，不附加秀米排版稿。")
        return []
    rec, reason=recommend(facts,plan)
    styles=[rec]+[key for key in NAMES if key!=rec]
    jobs={}
    selected=[]
    heading_index=0
    for m in marks:
        candidates={}
        for key in styles:
            svg=(xiumi_art.heading(key,m.text,heading_index,p,first=m.first,after_art=m.after_art)
                 if m.role=="head" else xiumi_art.rail(key,m.role,p))
            if not svg:
                break
            candidates[(key,m)]=svg
        if len(candidates)==len(styles):
            selected.append(m)
            heading_index+=int(m.role=="head")
            jobs.update(candidates)
    if not any(m.role!="end" for m in selected):
        return []
    try:
        graphics=xiumi_art.rasterize(jobs)
        raw=source.read_bytes()
        choices=[]
        for key in styles:
            continuation=[]
            data=make_word(raw, rows, selected, [graphics[(key,m)] for m in selected], key,
                           continuation=continuation)
            if len(data)>MAX_COMPANION_BYTES:
                raise ValueError("文件过大")
            ink,accent,paper=xiumi_art.COLORS[key]
            choices.append(dict(key=key, name=NAMES[key], desc=DESCRIPTIONS[key], reason=reason if key==rec else "",
                                ink=ink, accent=accent, paper=paper, data=data, continuation=continuation,
                                marks=[[m.position,m.role] for m in selected]))
        _atomic_word(Path(root)/OUTPUT, BytesIO(choices[0]["data"]))
        return choices
    except (OSError,ValueError,BadZipFile,PackageNotFoundError,ET.ParseError,KeyError,subprocess.SubprocessError) as exc:
        notices.append(f"未附加秀米排版稿，原始 Word 可用（{type(exc).__name__}）。")
        return []
