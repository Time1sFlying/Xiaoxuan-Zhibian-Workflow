"""Match a verified local illustration to an action in the public programme.

Only literal alternatives are accepted in the catalogue. The model never
chooses a filesystem path, crop or image provenance. Run this module after
adding a new original PNG to check the records before starting the studio.
"""
import base64
import hashlib
import json
from pathlib import Path
import re
from . import editorial, plan_sections


ROOT = Path(__file__).resolve().parents[1] / "themes"
BASE = {"garden","lake","orbit","festival","desk","stage","folio","archive","film","keep","auto"}
_FIELDS = {"id","label","modes","require","exclude","colors","alt","brief","finish","sha256"}
_LIMITS = {"label":10, "alt":90, "brief":300, "finish":135}
_CANCEL = re.compile(r"改期|取消|停止举办|另行安排|暂不开放|仅限线上|全程线上|延期|暂停|不再举行|"
                     r"调整为线上|改为线上|线上讲座|线上分享|线上直播|场地待定|仅作示例|推迟|暂缓|临时改|"
                     r"不再安排|暂时关闭|改成参观|取消原计划|取消了|尚未确认|另行通知|安排有变|计划有变|仅限演示视频")
_HISTORY = re.compile(r"去年|昨[天晚]|往年|上学期|上届|去年同期|上周|上次|曾经|去年的|上一期|上一场|原计划|原来打算|过去的|此前")
_NOT_A_SCENE = re.compile(r"例如|例子|假设|示例|并非现场|内部安排|仅供参考|参考文案|备用方案|安全预案|紧急预案|"
                           r"工作人员|负责物料|资料图片|活动示意|回放录像|视频课|录像课|若有机会|如有机会|若有条件|教程视频")
_EXCLUDE = re.compile(r"(?:没有|改掉|禁止|未能|无需|不是|不含|不能|不涉及|不做|不穿|不再|不进行|不安排|不组织|不允许|暂缓|并非|未安排|并无|未进行|没有安排|未能安排|"
                      r"不会|不允许|不使用|不用|谢绝|不得|不可|取消|未见|不打算|将不|未曾|不提供|不回收|不改造|仅讨论|只讨论)[^，。！？；\n]{0,8}$")


def _phrases(items):
    return (isinstance(items,list) and len(items)<=60
            and all(isinstance(x,str) and 1<=len(x.strip())<=25 and not re.search(r"[\s<>]",x) for x in items))


def _check(row,root):
    if not isinstance(row,dict) or not _FIELDS<=row.keys() or row.keys()-_FIELDS-{"column_x","details","together","demonstration","preferred"}:
        return "请核对字段名"
    key=row["id"]
    if not isinstance(key,str) or not re.fullmatch("[a-z][a-z0-9_]{1,27}",key) or key in BASE:
        return "请使用独立的英文短文件名"
    if not all(isinstance(row[k],str) and 0<len(row[k].strip())<=v and not re.search(r"[\x00-\x1f<>]",row[k])
               for k,v in _LIMITS.items()):
        return "名称、替代文字或画面描述不合规范"
    modes=row["modes"]
    if not _phrases(modes) or not modes or set(modes)-{"预告","回顾","通知"}:
        return "请选择预告、回顾或通知"
    required=row["require"]
    if (not isinstance(required,list) or not 2<=len(required)<=9 or
            not all(_phrases(g) and g for g in required) or not _phrases(row["exclude"])):
        return "至少提供两组具体场景词，并单独写排除词"
    if "preferred" in row and row["preferred"] not in ("photo","anime","illustration"):
        return "请填写已支持的画风"
    if "demonstration" in row and type(row["demonstration"]) is not bool:
        return "是否适用于演示只能填 true 或 false"
    if "together" in row:
        groups=row["together"]
        if (not isinstance(groups,list) or len(groups)<2 or
                any(type(i) is not int or i<0 or i>=len(required) for i in groups) or len(set(groups))!=len(groups)):
            return "同句要求应引用两个或更多不同的场景词组，从 0 开始编号"
    if not _phrases(row["colors"]) or len(row["colors"])!=5 or not all(re.fullmatch("#[0-9a-fA-F]{6}",x) for x in row["colors"]):
        return "需要五种十六进制颜色"
    if "column_x" in row and (type(row["column_x"]) is not int or not -906<=row["column_x"]<=0):
        return "竖裁位置超出图像"
    if "details" in row:
        points=row["details"]
        if (not isinstance(points,list) or len(points)!=2
                or any(not isinstance(p,list) or len(p)!=2 or any(type(t) is not int or not 0<=t<=100 for t in p)
                       for p in points)):
            return "请分别给出左右细节的横纵位置百分数"
    file=root/(key+".png")
    if not file.is_file() or file.is_symlink() or file.stat().st_size>10_000_000:
        return "请使用本目录内不超过 10 MB 的 PNG 原图"
    data=file.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") or hashlib.sha256(data).hexdigest()!=row["sha256"]:
        return "插画校验未通过，请重新核实原图和裁切位置"
    w,h=(int.from_bytes(data[i:i+4],"big") for i in (16,20))
    if w*2!=h*3 or w<900 or w*h>32_000_000:
        return "请使用横向 3 比 2 的清晰主图"
    return ""


def catalog(root=ROOT):
    records,errors={},[]
    try:
        rows=json.loads((root/"场景插画.json").read_text(encoding="utf8"))
    except (OSError,ValueError):
        return {},["场景插画目录无法读取"]
    if not isinstance(rows,list) or not rows:
        return {},["请使用非空的插画列表"]
    for n,entry in enumerate(rows,1):
        reason=_check(entry,root)
        if not reason and (entry["id"] in records or any(entry["sha256"]==r["sha256"] or entry["label"]==r["label"]
                                                       for r in records.values())):
            reason="文件名、标题或插画重复"
        if reason:
            errors.append(f"第 {n} 幅　"+reason)
        else:
            records[entry["id"]]=entry
    return records,errors



# A medium changes how the same subject is drawn, never which facts matched.
# Keep the evidence/negative checks on the parent. A variant must provide its
# own composition, checksum and crop data rather than inheriting coordinates.
MEDIA={"photo":"自然摄影", "anime":"日系动画", "illustration":"编辑插画"}
DIRECTIONS={
    "photo":"自然摄影风格的生成示意。普通学生手机的观察距离，日常光线和真实材质，允许不对称和小瑕疵。避免摆拍、过分虚化、金色逆光和磨皮。人物以背影或局部为主。",
    "anime":"日常系二维动画单帧，克制的细线和两层赛璐璐色块，背景简洁，柔和自然光。不要光晕、飘浮粒子、夸张表情或已有角色。",
    "illustration":"编辑插画，轮廓鲜明，以一件事物为主体，留出纸面呼吸，不要统一暖色滤镜或堆叠装饰。"
}
PHOTO_NOTE="AI 生成示意图，非活动实拍"


def medium(value):
    if not isinstance(value,str) or value not in ("auto",*MEDIA):
        raise ValueError("请选择已有的主图画风")
    return value


def variants(parents,root=ROOT):
    items,errors={},[]
    file=root/"画风变体.json"
    if not file.exists():
        return items,errors
    try:
        records=json.loads(file.read_text(encoding="utf8"))
        if not isinstance(records,list):
            raise ValueError
    except (ValueError,OSError):
        return {},["画风变体目录无法读取"]
    hashes={v["sha256"] for v in parents.values()}
    required={"parent","medium","colors","alt","brief","finish","sha256"}
    for n,row in enumerate(records,1):
        if (not isinstance(row,dict) or not required<=row.keys() or row.keys()-required-{"column_x","details"}
                or not isinstance(row["parent"],str) or row["parent"] not in parents
                or row["medium"] not in ("photo","anime")):
            errors.append(f"第 {n} 套画风缺少原场景或绘图信息")
            continue
        parent=row["parent"]
        key=parent+"_"+row["medium"]
        base=parents[parent]
        spec={k:base[k] for k in ("modes","require","exclude")}
        spec.update(id=key,label=base["label"]+"·"+MEDIA[row["medium"]])
        spec.update({k:v for k,v in row.items() if k not in ("parent","medium")})
        reason=_check(spec,root)
        if reason or key in items or key in parents or spec["sha256"] in hashes:
            errors.append(f"第 {n} 套画风　"+(reason or "重复的图片或编号"))
            continue
        items[key]={**spec,"parent":parent,"medium":row["medium"]}
        hashes.add(spec["sha256"])
    return items,errors


SCENES,ERRORS=catalog()
VARIANTS,medium_errors=variants(SCENES)
ERRORS.extend(medium_errors)
ART={**SCENES,**VARIANTS}
BY_HASH={v["sha256"]:k for k,v in ART.items()}


def choices(key):
    parent=VARIANTS.get(key,{}).get("parent",key)
    if parent not in SCENES:
        return {}
    return {"illustration":parent,**{r["medium"]:k for k,r in VARIANTS.items() if r["parent"]==parent}}


def preferred(key,mode):
    """Use the scene curator's first choice for previews, staying literal on recaps."""
    style=SCENES.get(key,{}).get("preferred","illustration")
    if style not in choices(key) or (style=="photo" and mode!="预告"):
        return "illustration"
    return style


def photo_mark(label,art,theme):
    """Fit the AI disclosure into the existing review imprint on posters."""
    if not (theme.get("generatedPhoto") or VARIANTS.get(identify(art),{}).get("medium")=="photo"):
        return label
    if "请勿报名" in label:
        return "AI生成 · 往期请勿报名"
    return "AI生成 · "+("测试勿发布" if "请勿发布" in label else label)


def select(key,style):
    """The existing subject always wins over an unavailable medium."""
    return choices(key).get(medium(style),key)


def identify(art):
    """Artwork provenance follows bytes, never a palette, label or filename."""
    if not isinstance(art,str) or not art.startswith("data:image/png;base64,"):
        return None
    try:
        data=base64.b64decode(art.split(",",1)[1],validate=True)
    except ValueError:
        return None
    return BY_HASH.get(hashlib.sha256(data).hexdigest())


def _evidence(sentences,entry):
    """A viewer ban cannot supply positive evidence, even alongside a demonstration."""
    allowed=[]
    restricted=set()
    for s in sentences:
        denied={v for group in entry["require"] for v in group for m in re.finditer(re.escape(v),s)
                if _EXCLUDE.search(s[max(0,m.start()-16):m.start()])}
        if not denied:
            allowed.append(s)
            continue
        if not (entry.get("demonstration") and re.match(r"^(?:(?:现场(?:的)?)?观众|旁听者|旁观者|台下同学)"
                r"(?:都|也|请|一律)?(?:不得|不能|禁止|不可|不允许)",s)):
            return [],set()
        restricted.update(denied)
        allowed.append("")  # Keep the original distance between positive sentences.
    return allowed,restricted


def _demonstrated(phrase,nearby):
    for s in nearby:
        if re.search(r"如果|若|原定|计划|取消|视频|录像|照片|停止|不|未|无|没|改为|改由|待定|可能|暂定|讲述",s):
            continue
        if re.search(r"^(?:现场|当场|随后|接着)?(?:由|请)?(?:指导老师|老师|社员|教练|师傅|助教|讲解员)"
                     r"(?:将|会|现场|负责|演示|示范|逐枚|逐个|亲自|在.{1,6}[上下]|往.{1,6}[上下]){0,5}"
                     +re.escape(phrase),s):
            return True
    return False


def selection_facts(facts):
    """Only the local asset lookup sees this copy, never the writing model."""
    material=facts.get("detail","")
    if not isinstance(material,str) or facts.get("mode")!="回顾" or "负责人" not in material:
        return facts
    # For a recap a named office with no personal name may introduce a
    # public demonstration. Use only the action clause for the local match.
    # The unredacted source never changes, nor does the writer's permission.
    def evidence(line):
        if facts.get("mode")=="回顾":
            m=re.match(r"[\u4e00-\u9fa5]{1,10}(?:组|社|团队|协会|中心)负责人(?:先|现场|首先|向大家|为大家)?"
                       r"(?=(?:讲解|示范|演示|展示|介绍)了)",line)
            if (m and not re.search(r"内部|不|未|若|取消|预案|分工|费用|联系",m[0])
                    and not editorial.private_note(line[m.end():],material)):
                return line[m.end():]
        return line
    return dict(facts,detail="\n".join(evidence(s) for s in material.splitlines()))


_NON_EVENT=re.compile(
    r"^\s*(?:[一二三四五六七八九十0-9]+[、.．]\s*)?(?:(?:活动|比赛|工作坊)?(?:场馆|会场|地点|地址|场地|活动名|名称|主办(?:方|单位)?|承办(?:方|单位)?|协办(?:方|单位)?)|"
    r"写作(?:方向|风格|要求|提示)?|风格(?:要求|样例|参考)?|排版(?:要求|参考)?|参考(?:素材|推文|文案|样例|文章)|"
    r"(?:图片|封面|配图|配色|美术|海报|文案|宣传)(?:要求|建议|说明|风格|参考|提示词)?|编辑建议|"
    r"上期回顾|历史资料|预案|筹备|摄影|署名|作者|策划人|题图|撰稿)\s*[:：]")
_SCENE_NOTE=re.compile(r"上学期|往年|上届|曾经|上一次|去年同期|上次活动|去年曾|原计划|原来打算|"
                      r"样稿|写作风格|排版要求|写作要求|参考推文|风格参考|供写作参考|备用方案|"
                      r"建议插图|海报上|图中请|封面上|提示词|文案风格|素材示例")


def public_evidence(material):
    """Local matching uses confirmed activity text, excluding copy/venue notes."""
    return "\n".join(line.strip() for line in plan_sections.visible_lines(material)
                     if line.strip() and not _NON_EVENT.search(line)
                     and not _SCENE_NOTE.search(line) and not editorial.private_note(line,material))


def match(facts):
    """Require one unambiguous match within a nearby group of public sentences."""
    material=facts.get("detail","")
    if not isinstance(material,str) or not material.strip():
        return ""
    local=selection_facts(facts)["detail"]
    text=public_evidence(local)
    title=facts.get("name","")
    # An ordinary weather contingency is compatible with the scheduled activity.
    # A real postponement, venue uncertainty or unconditional cancellation still wins.
    status=re.sub(r"(?:^|(?<=[。！？\n]))\s*(?:[（(]?\d{1,2}[）).、]\s*)?(?:如有|若有|如遇|若遇|如因|若因)"
                  r"[^。！？；\n]{0,16}(?:天气|下雨|降雨|大雨|雨天)[^。！？；\n]{0,28}(?:将|可能|届时)"
                  r"[^。！？；\n]{0,20}另行通知[。！；]?(?=$|\n)", "",text)
    # A pending induction/t-shirt pickup is distinct from an undecided
    # activity. Do not swallow "活动延期，培训另行通知" or conditional wording.
    status=re.sub(r"(?:^|(?<=[。！？\n]))\s*(?:(?:志愿者|岗前|集中|统一|新生|工作人员){0,3}培训(?:和准备工作)?|服装领取)"
                  r"(?:时间|地点|通知|事宜|安排|具体安排)?(?:暂定|定于|在)?(?:\d{1,2}月\d{1,2}日)?"
                  r"(?:[，,](?:具体)?(?:安排|时间|地点|时间和地点))?另行通知[。！；]?(?=$|\n)", "",status)
    if not text or _CANCEL.search(title+"\n"+status):
        return ""
    sentences=[s.strip() for s in re.split(r"(?<=[。！？；])|\n",text) if s.strip()]
    sentences=[s for s in sentences if not _NOT_A_SCENE.search(s)
               and not (facts.get("mode")=="预告" and _HISTORY.search(s))]
    found=[]
    for key,entry in SCENES.items():
        if facts.get("mode") not in entry["modes"] or any(v in title or v in text for v in entry["exclude"]):
            continue
        groups=entry["require"]
        allowed,restrictions=_evidence(sentences,entry)
        def covers(part,g):
            return any(phrase in part for phrase in g)
        for i in range(len(allowed)):
            nearby=allowed[i:i+4]
            if not all(_demonstrated(act,nearby) for act in restrictions):
                continue
            part="".join(nearby)[:230]
            if key=="tote" and not any(all(covers(c,g) for g in groups)
                    for s in nearby if s in part for c in re.split(r"[，,]|(?:与此同时|另有|还可领取|另外)",s)):
                # The painted object and the bag must be in the same clause.
                continue
            if "together" in entry and not any(all(covers(s,groups[j]) for j in entry["together"])
                                                for s in nearby if s in part):
                continue
            if all(covers(part,g) for g in groups):
                found.append(key)
                break
    return found[0] if len(found)==1 else ""


def brief(key,direction="",style="auto"):
    key=select(key,style)
    spec=ART[key]
    if style=="auto" and key in VARIANTS:
        style=VARIANTS[key]["medium"]
    if style in DIRECTIONS:
        return ("横向 3:2 的校园活动主图。"+spec["brief"]+"主体放在中部，图中不加文字、徽标或二维码，不出现可识别的人脸。"
                +DIRECTIONS[style]+direction.strip()[:350])
    style=direction.strip()[:350] or spec["finish"]
    return ("画一幅横向 3:2 的校园活动示意插画，供推文、海报与封面共用。"+spec["brief"]+
            "主要物件留在中间，四周自然延展。只画一幅完整画面，不要分栏、文字、徽标、数字、二维码、边框或可辨认的人脸。"+style)


if __name__=="__main__":
    for key,entry in SCENES.items():
        print(key,entry["label"],"可用竖裁" if "column_x" in entry else "使用全图")
        if len(choices(key))>1:
            print("  可切换", " / ".join(MEDIA[m] for m in choices(key)))
    for error in ERRORS:
        print(error)
    raise SystemExit(bool(ERRORS))
