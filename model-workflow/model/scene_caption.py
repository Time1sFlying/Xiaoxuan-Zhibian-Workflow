"""Small stand-alone poster sentences derived from a public scene.

In a short headline a time clause is a poor substitute for its action.
Prefer a whole contrast, an observable outcome, or one action with its
agent. Never cut a phrase just to make it fit vertically.
"""
import re
from . import claim_check, editorial, excerpts, plan_sections

_UNFINISHED=re.compile(r"^(?:每(?:当|到|逢|次)|等到|如果|当.+时|若|每[次轮场]结束后|一旦)[^，。]*$|"
                       r"^(?:想|试着|再)?(?:找出|看到|选出)?与.{1,6}对应|^(?:那|这|等[他她]|到达后|结束后)")
_WEAK=re.compile(r"^校园(?:回顾|预告)|可以随时|负责|必须|报名|领取|签到|登记|凭票|进场|提供|"
                 r"老师完成|数量有限|自备|只提供|地点|入场|由本人|请提前|拍照|^活动|(?:社员|老师)展示|分坐|分成")
_GUARD=re.compile(r"如果|可能|视情况|原定|暂定|曾拟|没有安排|不再|不允许|不得|不可|须经|需经|同意|授权|"
                  r"有意者|费用|免费|收取|缴费|付费|(?<!同)学分|承诺|报名|取消|入选|安排|截止|联系方式|"
                  r"[“”《》【】#*<>：:；@]|https?://")
_INDEPENDENT=re.compile(r"(?:一[张封片把枚只件扇台面座个盏块双段]|[两三][张片根只座人个]|"
                        r"听见|响了|亮着|多出|空着|站了|印着|盖住|换成|画下|拼成|贴到|做成|摊开|"
                        r"举起|落在|记下|没找到|找到了|挑一|猜一|翻到|串成|亲手|转一圈|摆上|留下|来一遍)")
_PAIR=re.compile(r"((?:前排|左边|左手|一边|前面|左侧|上层|第一排|一组|一[个座只张边路支队])[^，。]{2,6}，"
                 r"(?:后排|右边|右手|另一边|后面|右侧|下层|第二排|另一组|另一[个座只张边路支队])[^，。]{2,6})")
_VERBS=re.compile(r"说|读|念|唱|拍|画|拉|写|拿|加|换|做|添|认|看|听|猜|卷|折|跺|敲|踩|挑|记|站|背|吹|接|贴|印|剪|切|拼")


def _targets(s,f):
    """A few bounded forms make each half intelligible even outside the article."""
    if _GUARD.search(s) or not s.endswith("。") or editorial.private_note(s,s) or plan_sections.preamble(s):
        return
    core=s[:-1]
    mode=f["mode"]
    if mode=="预告":
        echo=re.fullmatch(r"(?:戴上(?:耳机|耳麦)，)?试着在听到自己的(上一[句段声](?:话|声音)?)时"
                          r"(念|读|唱|说|背)(下一[句段声])",core)
        if echo:
            yield 12,"听到自己的"+echo[1]+"时试着"+echo[2]+echo[3],"把同时发生的两件事放在一起"
        relay=re.fullmatch(r"(每(?:到|过)[^，。]{2,5})，换一个人(?:往|在)([^，。]{1,3})"
                           r"(添|加|写|画)([一二两三四五六七八九十]+个?[字点圈笔])",core)
        if relay:
            yield 10,relay[1]+"，换个人"+relay[3]+relay[4],"保留触发条件、换人和数量"
        for match in _PAIR.finditer(core):
            value=match[1]
            if (match.end()==len(core) and _VERBS.search(value) and
                    not re.search(r"说|必须|要求|观众不能|禁止|曾经|去年|不可|不建议|不要|只有|尚未|将由",core[:match.start()])):
                yield 11,value,"把两边不同的动作成对保留"
        # An entire group should not become an instruction to an individual.
        record=re.fullmatch(r"(每[组人队桌])[^，]{3,20}，((?:记下|记录|写下|画下|标出|圈出|拍下)[^，。]{4,12})",core)
        if record and not re.search("若|不|禁止|可|才|须|限|建议|希望|允许|老师|示范",core):
            yield 9,record[1]+record[2],"保留由谁观察、记录什么"
        action=re.fullmatch(r"(?:大家)?(?:将|把)[^，]{2,19}，(把[^，。]{2,9}(?:串成|折成|拼成|做成|剪成|贴成|织成|卷成)[^，。]{2,6})",core)
        if action and not re.search(r"不|若|代|演示|示范|可|仅|由|只许|禁止",core):
            yield 10,action[1],"用具体动作和完成的物件说明活动"
    if mode=="回顾":
        contrast=re.fullmatch(r"[^，。]{2,16}，((?:捡到|摸到|听到|找到|只见到|看见了)[^，。]{2,8}，"
                              r"(?:没[有能]?|未能)(?:找|见|听|看|摸)到[^，。]{1,5})",core)
        if contrast and not re.search(r"若|或许|说|听说|据称|可能|猜|认为",core):
            yield 11,contrast[1],"留住找到的和仍没找到的东西"
        late=re.fullmatch(r"(?:等[他她]回来|散场时|活动结束时|走出门时)，([^，。]{2,7}(?:只亮着|还亮着|只剩下|还放着|还挂着)一[^，。]{2,5})",core)
        if late:
            yield 9,late[1],"用离场时看到的画面，去掉不明指代"
        if (len(core)<=16 and re.search(r"没弄清|还没.{0,3}定论|仍未|还不确定",core)
                and "，" in core and not re.search(r"谁的|它|[他她]的|这次|有人说",core)):
            yield 10,core,"保留回顾中还没有答案的部分"
    if (_INDEPENDENT.search(core) and excerpts.independent(core,f) and not _WEAK.search(core)
            and not _UNFINISHED.search(core) and not re.search(r"^(?:中途|另|愿意|没有|只|还|等|先|每到|完成|其次|最[后终])",core)):
        yield 7,core,"摘取一整句能单独读懂的现场描写"


def choose(f,public,body,chosen,current):
    if f["mode"] not in ("预告","回顾") or f.get("past_event") or not current:
        return "",""
    weak=bool(_WEAK.search(current) or _UNFINISHED.search(current) or excerpts.dependent(current))
    candidates=[]
    source=body.replace("**","").replace("> ","")
    for part in public.splitlines():
        step=editorial.STEP.match(part)
        if step:
            part=re.sub(r"^[^：:]{1,15}[：:]\s*","",step[1])
        for sentence in re.split(r"(?<=[。！？])",part):
            s=sentence.strip()
            if f["mode"]=="预告" and re.search(r"若|如遇|下雨|遇雨|假如|如果|原计划|备选|举例",s):
                break
            if (s not in source and (not step or not s.endswith(editorial.reader_line(s))
                                     or editorial.reader_line(s) not in source)):
                continue
            for priority,value,why in _targets(s,f):
                if not weak and priority<9:
                    continue
                if (not 6<=len(value)<=16 or value in f["name"] or value==current or "\n" in value
                    or claim_check.issue(value,public) or _UNFINISHED.search(value)):
                    continue
                candidates.append((priority+int(s==chosen),value,why))
    if candidates:
        _score,value,why=max(candidates,key=lambda c:c[0])
        return value,why
    if _UNFINISHED.search(current) and not current.startswith("等"):
        return "校园"+f["mode"],"副句只有条件或前后文不全，保留稿型"
    return "",""
