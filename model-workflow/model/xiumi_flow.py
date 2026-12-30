"""Conservative line planning for native Word import. No HTTP, Edge or model."""
from copy import deepcopy
import re

from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

_CLOCK = r"(?:(?:[01]?\d|2[0-3])[:：][0-5]\d|24[:：]00)"
_DATE = r"(?:20\d{2}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*[日号]"
_DAY = rf"{_DATE}(?:\s*{_CLOCK})?"
_WEEKDAY = r"[（(](?:周|星期|礼拜)[一二三四五六日天][）)]"
_RANGE = rf"{_CLOCK}\s*(?:[–—-]{{1,2}}|[~～至到])\s*{_CLOCK}"
_DATED_SPAN = re.compile(rf"^(时间　{_DAY}\s*(?:[—–-]{{1,2}}|[~～至到])\s*)({_DAY})$")
_REPEATS = re.compile(rf"^(时间　(?:20\d{{2}}\s*年\s*)?\d{{1,2}}月(?:至\d{{1,2}}月)?\s*)(每周[一二三四五六日天](?:[、和]周?[一二三四五六日天])+\s*{_CLOCK})$")
_TIME = re.compile(rf"^(时间　.+?[日号])([ \u3000]*)(?:{_WEEKDAY}\s*)?{_RANGE}$")
_SLOT = re.compile(
    rf"(时间　|[一-鿿]{{2,6}}[：:]可?[在于])?{_DATE} *(?:[，,] *)?(?:{_WEEKDAY} *)?"
    rf"((?:上午|下午|中午|晚上|晚间)? *{_RANGE})(?!\d)(.*)")
_COMBINED = re.compile(
    rf"^时间　(?:(?:登记|开放|服务|办理|受理|接待|借阅|活动|报名)(?:时间)?(?:为|[：:])?)?"
    rf"(?:每?周[一二三四五六日天](?:至|到|—|–|-)周?[一二三四五六日天]|工作日|每天|每日)\s*"
    rf"({_CLOCK}\s*[-~～—–至到]\s*{_CLOCK}、{_CLOCK}\s*[-~～—–至到]\s*{_CLOCK})(?:[，,；].{{1,16}})?$")
_TRANSFER = re.compile(
    rf"^时间　(?:20\d{{2}}年)?\d{{1,2}}月\d{{1,2}}[日号]\s*"
    rf"({_CLOCK}\s*[-~～—–至到]\s*{_CLOCK})[，,；](?:预计|约|请于|请|于)?\s*{_CLOCK}.{{0,7}}(?:发车|出发|集合|签到|上车|检票)[。]?$")
_STOP = re.compile(r'[\t#@/丨｜「」“”()（）《》【】]|https?:|www\.|电话|联系|学号|二维码|改期|取消|延期|保密',re.I)
_BOUND = re.compile(r'仅限|只限|必须|严禁|禁止|不许|不得|请勿|须先|不能|无需|才能|仍可|不扣|如有|为准|有机会|只可|不允许')
_LINKED = re.compile(r'若|如果|如遇|假如|一旦|否则|除非|只有|只要|即使|无论|不管|未经|不仅|不但|要么')
_WIDTHS = (320,353,360,390,414,415,430)


def _width(s):
    # Cheap estimate used only to select clauses. The reader measures real glyphs.
    return sum(6 if ch==' ' else 10.5 if ch.isascii() else 17 for ch in s)


def _risk(s):
    # Punctuation moves together with its last character. A following line
    # can therefore be just “字。” even when the glyph alone would fit.
    count = sparse_endings(s)
    if count is not None:
        return count
    width = _width(s)
    allowance = 34 if s.endswith(('。','！','？','，','；','、')) else 20
    return sum(0 < width-(w-52)*n+30 <= allowance for w in _WIDTHS for n in (1,2))


_INTERVAL=re.compile(rf"(?<!\d){_RANGE}(?!\d)")
_KEEP=re.compile(r'[\t#@/丨「」“”()（）【】]|https?:|www\.|电话|联系|学号|二维码|取消|保密|私信',re.I)
_PERSON=re.compile(r"(?:同学们?|选手|运动员|参赛者|参加者|参与者|读者|观众|社员|成员|队员|志愿者)(?=(?:可|将|请|须|应)?(?:在|于|从)(?:当天)?(?:上午|下午|晚上|中午|晚间|早上|早)?\s*\d)")


def _dated_cut(text, field):
    """Keep the entire time window, its instructions and any qualifier together."""
    if len(text)>110:
        return
    m = _SLOT.fullmatch(text)
    if (not m or (m[1]=="时间　") != field or _width(text[:m.end(2)])<=238
            or _width(m[2])>238 or _INTERVAL.search(m[3])):
        return
    if field:
        # A bare second session, a wait-list note or an uncertain date is ambiguous.
        if m[3] and not re.fullmatch(rf"{_WEEKDAY}|（如遇[一-鿿]{{2,10}}，[一-鿿]{{2,10}}）",m[3]):
            return
    elif (re.search("原定|暂定|拟定|待定|候补|另行|变更|调整|推迟|改期|延期|改为|改至|改到",text)
          or _KEEP.search((m[1] or "") + re.sub(r"（([^（）]{1,32})）[。]?$",r"\1",m[3]))):
        return
    return m.start(2)


def _programme_cut(text):
    """Never split a clock range or separate a change from the old date."""
    if len(text)>110 or _KEEP.search(text) or re.search("暂定|拟定|待定|如遇|若|另行",text):
        return
    spans=list(_INTERVAL.finditer(text))
    if len(spans)==2:
        # Both the old and new slots stay in one sentence on the same page,
        # with only a short reason above them. A pair of sessions is not a move.
        reason=re.match(r"^(?:因|考虑到|根据|接到)[^，。；]{4,12}，",text)
        if (reason and reason.end()<spans[0].start() and "由" in text[reason.end():spans[0].start()]
            and re.search(r"改(?:到|为)|调整至|推迟到|提前至|延至",text[spans[0].end():spans[1].start()])):
            return reason.end()
    if len(spans)!=1:
        return
    s=spans[0]
    if not any(_width(text[:s.start()])<w-82<_width(text[:s.end()]) for w in _WIDTHS):
        return
    group=_PERSON.search(text)
    if (group and 5<=group.end()<=13 and group.end()<s.start()
            and _width(text[group.end():s.end()])<=231
            and not re.search(r"[，；。]|仅限|必须|不|如|若|凭",text[:group.end()])
            and not _risk(text[group.end():])):
        return group.end()


def _native_clause(text,source):
    """Use a Word clause break only if Xiumi collapsing it would leave a widow."""
    if (source.count("\n")!=1 or _KEEP.search(text) or not _risk(text) or len(text)>45
            or re.search("另行|延[期后]|改期|如有|如遇|若|否则|除非|仅限|请勿|不得|无须|不许|不能(?!兼报)",text)):
        return
    left,right=source.split("\n")
    if (not left.endswith(("。","，","；","！","？")) or
            min(len(left.rstrip("。；！？，")),len(right.rstrip("。；！？，")))<5
            or max(_width(left),_width(right))>237 or "《" in left and "》" not in left):
        return
    if "不能" in right and "兼报" not in left:
        return
    return len(left)


def _prose_cut(text, source):
    """Try one natural boundary, leaving instructions and conditions intact."""
    if (not 14<=len(text)<=180 or not text.endswith(("。","！","？")) or _BOUND.search(text)
            or re.search("未完成|请|务必|以免|报名|申请|改为|取消|须|注意|安全",text)):
        return
    # At 320 px the first six lines hold about 14 + 5 * 15 full-width glyphs.
    # Hide paired titles and quotations from the boundary search, including
    # punctuation inside them. Any unpaired delimiter vetoes the split.
    long = _width(text)>89*17
    if long:
        outside = re.sub(r'“[^“”]*”|《[^《》]*》',lambda m:"字"*len(m[0]),text)
        if (re.search(r'[“”《》"]',outside) or _STOP.search(re.sub("[“”《》]","",text))
                or _INTERVAL.search(text)):
            return
    elif (len(text)>55 or not re.fullmatch(r"[一-鿿0-9，。！？、；]+",text)
          or not _risk(text)):
        return
    else:
        outside = text
        # A coordinated subject and its full predicate, or a task followed
        # by its timed action. Neither half may wrap on the narrowest screen.
        for m in re.finditer(r"(?=各(?:招|有|设|占|配)|可任选|都可以)|要求(?=在\d{1,4}(?:分钟|小时|秒|天)内)",text):
            left,right = text[:m.end()],text[m.end():]
            if (min(len(left),len(right)-1)>=5 and max(_width(left),_width(right))<=237
                    and left[-1] not in "、不未均" and re.fullmatch(r"[一-鿿0-9、]+",text[:-1])
                    and (m[0] or "、" in left or source.startswith(left+"\n"))):
                return m.end()
        if len(text)<=25 or not re.fullmatch(r"[一-鿿，。！？、；]+",text):
            return
    options=[]
    base = _line_stats(text)[0]
    for m in re.finditer("[。！？；，]",outside):
        left,right=text[:m.end()],text[m.end():]
        if (min(len(left),len(right))<(18 if long else 7)
                or max(_width(left),_width(right))>89*17
                or left.endswith(("之际，","的时候，","据悉，","例如，","其中，"))
                or m[0]=="，" and re.match("把|将|才可|才能|以便|从而|[^，。！？；]{1,3}[，。！？；]",right)):
            continue
        a,u=_line_stats(left)
        b,v=_line_stats(right)
        if long or (u+v==0 and a+b<=base+1):
            options.append((m[0]=="，",u+v,abs(a-b),m.end()))
    return min(options)[-1] if options else None


def split_index(row, word_text):
    """One safe cut at most. No speech rewriting, invisible characters or markup."""
    text=word_text.replace('\n','')
    if row['type']=='fact':
        if (row.get('label')=='活动' and text.count('｜')==1 and _risk(text)
                and not _KEEP.search(text)):
            l,r=text.split('｜')
            if 8<=len(l) and 5<=len(r)<=14 and _width(l+'｜')<=238:
                return len(l)+1
        if row.get('label')=='时间':
            # A daily pair shares a single calendar qualifier. Keep the
            # two ranges together. A separate coach time remains secondary.
            daily=_COMBINED.fullmatch(text) or _TRANSFER.fullmatch(text)
            if daily and _width(text)>235 and _width(text[:daily.start(1)])<=236:
                return daily.start(1)
            pair=_DATED_SPAN.fullmatch(text) or _REPEATS.fullmatch(text)
            if pair and _width(text)>235:
                return pair.start(2)
            m=_TIME.fullmatch(text)
            # A range at the end of a dated field is a unit. Never detach one
            # of several sessions, a qualifier or the deadline of another phase.
            if m and _width(text)>235 and not re.search(r'[:：]|[至到、，；]|[日号].+[日号]',m[1]):
                return m.end(2)
            return _dated_cut(text,True)
        if row.get('label') in ('地点','对象') and _width(text)>236 and not _STOP.search(text):
            for m in re.finditer(r'(?:校区|大学|学院|学校)',text):
                if 4<=len(text[m.end():])<=14 and _width(text[:m.end()])<=236:
                    return m.end()
        if row.get('label') in ('报名','参与') and not _STOP.search(text) and _risk(text) and len(text)<=60:
            # Only detach a complete second sentence. Never sever an entry,
            # a condition or a URL to improve the length statistics.
            for m in re.finditer('。',text):
                if len(text)-m.end()>=7 and not _risk(text[:m.end()]) and not _risk(text[m.end():]):
                    return m.end()
        return None
    if (row['type']!='paragraph' or row.get('reading') in ('notice','subject','brand','metadata')
            or _LINKED.search(text)):
        return None
    if cut:=_dated_cut(text,False) or _programme_cut(text) or _native_clause(text,word_text):
        return cut
    if cut:=_prose_cut(text,word_text):
        return cut
    if not 15<=len(text)<=50 or _STOP.search(text) or not _risk(text):
        return None
    options=[]
    for m in re.finditer('[。！？；，]',text):
        left,right=text[:m.end()],text[m.end():]
        if min(len(left.rstrip('。！？；，、')),len(right.rstrip('。！？；，、')))<5:
            continue
        if m[0]=='，' and (_BOUND.search(text) or len(text)>25):
            continue
        if _risk(left) or _risk(right):
            continue
        options.append((m[0]=='，',abs(_width(left)-_width(right)),m.end()))
    return min(options)[2] if options else None


def split_paragraph(par, cut):
    """Split simple, program-created runs. Leave complex XML entirely alone."""
    raw=par.text.replace('\n','')
    if (not cut or not 0<cut<len(raw) or not raw[:cut].strip() or not raw[cut:].strip()
            or any(n.tag not in (qn('w:pPr'),qn('w:r')) for n in par._p)
            or any(n.tag not in (qn('w:rPr'),qn('w:t'),qn('w:br')) for r in par.runs for n in r._r)
            or par._p.xpath('.//w:numPr | .//w:sectPr | .//w:br[@w:type]')):
        return False
    parts=[]
    for lo,hi in ((0,cut),(cut,len(raw))):
        piece=Paragraph(deepcopy(par._p),par._parent)
        for attr in list(piece._p.attrib):
            if attr.endswith(('}paraId','}textId')):
                del piece._p.attrib[attr]
        start=0
        for run in piece.runs:
            s=run.text.replace('\n','')
            a,b=max(lo-start,0),min(hi-start,len(s))
            if a<b:
                run.text=s[a:b]
            else:
                piece._p.remove(run._r)
            start+=len(s)
        if piece.text!=raw[lo:hi]:
            return False
        parts.append(piece)
    parts[0].paragraph_format.keep_with_next=True
    parts[0].paragraph_format.space_after=Pt(0)
    parts[1].paragraph_format.space_before=Pt(0)
    for piece in parts:
        par._p.addprevious(piece._p)
    par._p.getparent().remove(par._p)
    return True


def _line_stats(text):
    """Estimate total lines and single-letter endings across the phone widths."""
    widths=[_width(ch) for ch in text]
    lines=tails=0
    for w in _WIDTHS:
        used,start=30,0
        lines+=1
        for i,size in enumerate(widths):
            if used+size>w-52:
                # The preceding character travels with a closing mark.
                start=i-1 if text[i] in "，。！？、；：’”）》" else i
                used=widths[start] if start<i else 0
                lines+=1
            used+=size
        tails+=sum(ch.isalnum() for ch in text[start:])==1
    return lines,tails


def sparse_endings(text):
    """Estimate lone glyphs in optional Chinese prose, never change facts.

    The default Xiumi phone preview uses a 15px font with 2px tracking,
    26px side margins and a 30px first-line indent. Do not extrapolate to
    variable-width Latin script. The browser checks the finished document.
    """
    if not re.fullmatch(r"[\u3400-\u9fff，。！？、；]{14,55}",text):
        return None
    return _line_stats(text)[1]
