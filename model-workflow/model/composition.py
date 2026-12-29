"""A few verifiable editing requests on already public, unillustrated material.

Changing the order and the paragraph count should never require the writing
model to regenerate names, numbers, qualifiers, or reader instructions.
"""
from itertools import combinations
import re

from . import editorial, excerpts


def target(style):
    """An explicit target/range for the whole narrative, not for a title, lead or poster."""
    m=re.search(r"(?:^|[。；，\n]|正文|全文|内容)(?:请|尽量|正文|全文|写成|控制在|合并为|分成|分为|分|保留|用|写|约|大约|共|只){0,5}"
                r"([2-4两二三四])(?:\s*(?:到|至|[-—~～])?\s*([2-4二三四]))?\s*(?:个)?(?:自然|短)?段"
                r"(?=$|[，。；！\n]|落|即可)",style)
    if not m or re.search("不[想要必用].{0,8}段|每.{0,2}段|保持.{0,3}分段|按原|(?:第一|最后)段",style):
        return ()
    n=lambda v:int({"两":"2","二":"2","三":"3","四":"4"}.get(v,v))
    a,b=n(m[1]),n(m[2] or m[1])
    return tuple(range(a,b+1))


def paragraphs(lines,counts,cap=75):
    """Choose existing sentence boundaries only, preferring balanced, linked paragraphs."""
    if not counts or len(lines) in counts or len(lines)>24 or len(lines)<2 or any(
            not row.endswith(("。","！","？")) or re.search(r"[\n#*<>]|https?://",row) or
            editorial.STEP.match(row) for row in lines):
        return lines
    units=[s.strip() for row in lines for s in re.split(r"(?<=[。！？])",row) if s.strip()]
    if len(units)>24 or any(len(s)>cap for s in units) or "".join(units)!="".join(lines):
        return lines
    starts=[i for i,s in enumerate(units) if i and not re.match(
        r"其中|也可以|只有|也可|反之|否则|但|而|以及|仅在|然后|与此|一旦|这时|不得|除非|其余|另一个|而且|"
        r"[^，。]{1,8}(?:尚未|仍未|未能|还没|仍有|待定)|[^，。]{0,6}(?:并不|不代表|不等于)",s)
        and not units[i-1].endswith("？")]
    candidates=[]
    for n in counts:
        mean=sum(map(len,units))/n
        for idx in combinations(starts,n-1):
            edges=[0,*idx,len(units)]
            merged=["".join(units[l:r]) for l,r in zip(edges,edges[1:])]
            if max(map(len,merged))>cap:
                continue
            score=sum(abs(len(p)-mean) for p in merged)/n
            score+=sum(6 for s in merged[1:] if re.match("仍|还|所以|于是|此后|最终|每人|随后|活动结束|紧接着",s))
            score+=sum(12 for p in merged if len(p)<10)
            candidates.append((score,abs(n-3),idx,merged))
    return min(candidates)[-1] if candidates else lines


_RESULT=re.compile(
    r"^(?:最后|最终|本次|此次)?(?:共计|完成|制成|做成|制好|完成了|做出|装好|拼好|收集到|收到|交付|印好|修好|入选|展出|写成)"
    r"[^。]{1,32}(?:[一二三四五六七八九十百千两\d]+(?:件|本|个|张|套|盏|把|枚|封|册|台|份|幅|首|条|组|辆|篇))")
_NEIGHBOR=re.compile(r"^(?:其中|有一|这[一二三四五六七八九十批些组]|剩下|成品|作品|后续|交付|目前|还有)")
_POST=re.compile(r"从(?:成品|结果|成果|收获)(?:写起|说起|开始|切入)|先(?:写|说|讲)(?:成品|结果|成果)")
_SOUND=re.compile(r"(?:从|先).{0,9}(?:听得见|听得到|声音|动作|现场|场景).{0,7}(?:写起|开场|起笔|开始|切入)")
_SETUP=re.compile(r"^(?:参与者|参加者|同学们|所有同学|大家)(?:现场|将)?分(?:成|为)(?:两|2)(组|队)。")


def start_requested(mode,style):
    return bool((mode=="回顾" and _POST.search(style)) or (mode=="预告" and _SOUND.search(style)))


def preference(f,group,style,*,can_move):
    """Obey an explicit reader request only where moving whole statements is safe."""
    if (not group or any(row not in f["detail"] or re.search(r"^[#>*-]|[\r\n]",row) or
                         editorial.STEP.match(row) for row in group)
            or re.search("先写时间|按原|依次|照录|不要从|不从|不要先|保持顺序|按时间顺序",style)
            or f.get("past_event")):
        return group,""
    if f["mode"]=="回顾" and _POST.search(style) and can_move:
        for i,line in enumerate(group):
            if (not i or not _RESULT.search(line) or re.search(r"若|假如|据说|推测|可能|未必|预计|希望|原定|据传",line)
                    or any(re.search(r"因此|然而|上文|上述|这才|见下文|如下|以此为准",s) for s in group)):
                continue
            # Keep the qualifier on the result, e.g. a count of finished
            # objects followed by how many still need repairs.
            stop=i+1
            while stop<len(group) and _NEIGHBOR.match(group[stop]):
                stop+=1
            if stop<len(group):
                continue
            if any(re.search(r"^接着|^然后|^于是|^其中|^这[些个次]|^最后",s) for s in group[:i]):
                continue
            first=re.sub(r"^(?:最后|最终)(?=装好的|拼好的|做好的|完成的|印好的|制好的)", "",line)
            return [first,*group[i+1:],*group[:i]],"按要求从成品说起，完成数量和后续限制一起交代"
    if f["mode"]=="预告" and len(group)>1 and _SOUND.search(style):
        # If the next sentence explicitly names both groups, it already
        # carries the allocation. Don't explain how many groups a second time.
        match=_SETUP.fullmatch(group[0])
        if (match and group[0]+group[1] in f["detail"] and group[1].startswith("一"+match[1])
                and "，另一"+match[1] in group[1] and excerpts._parallel(group[1])
                and not any(x and x in group[0] for x in f.get("required",()))):
            return group[1:],"按要求从两个小组的现场动作写起"
    return group,""
# A single pasted paragraph often becomes a column of disconnected lines
# after intake. Reunite related sentences without rewriting one character.
_FOLLOW = re.compile(
    r"^(?:原来|也可|也能|只有|但|而|或者|或是|否则|并且|因为|所以|其中|另一个|他[们]?|她[们]?|它[们]?|"
    r"这样|这时|这(?:个|些|两|次)|其余|前者|后者|直到|[两三四五](?:段|次|组都)|第二遍|也有人|"
    r"想继续|回过头|等他|等她|第[一二三]轮结束前|每[人位组]限)"
)
_TOPIC = re.compile(r"^(?:到达|接下来|回到|散场|接着|之后|完成后|最后|随后|遇雨|如遇|报名时|投稿时)")


def natural_breaks(lines, source, *, cap=58):
    """Group sentences in one long source paragraph. Respect pre-existing breaks."""
    text = "".join(lines)
    if (len(text)<90 or len(text)>1500 or text not in source or "\n" in text
            or re.search(r"[*#<>]|https?://",text)
            or any(editorial.STEP.match(s) or s.startswith(("-","•")) for s in lines)):
        return lines
    pairs = {"“":"”","「":"」","（":"）","《":"》","‘":"’"}
    units, stack, start = [], [], 0
    for j,c in enumerate(text):
        if c in pairs:
            stack.append(pairs[c])
        elif c in pairs.values():
            if not stack or stack.pop()!=c:
                return lines
        elif not stack and c in "。！？":
            units.append(text[start:j+1])
            start=j+1
    if start != len(text) or stack or len(units)<4 or len(units)>40:
        return lines
    # Each possible sentence boundary is scored once. A local tie favours
    # an intact sentence pair. Hard line breaks and long quotes are left alone.
    best=[(0,())]
    for end in range(1,len(units)+1):
        choices=[]
        for i in range(end-1,max(end-4,-1),-1):
            passage="".join(units[i:end])
            n=len(passage)
            if n>cap and i+1!=end:
                break
            score, groups=best[i]
            score+=abs(n-38) + (16 if n<15 else 0)
            if i:
                left, right = units[i-1],units[i]
                if (_FOLLOW.match(right) or left.endswith("？")
                        or "组负责" in left and "组负责" in right):
                    score+=32
                if _TOPIC.match(right):
                    score-=14
            choices.append((score,groups+(passage,)))
        best.append(min(choices,key=lambda x:x[0]))
    return list(best[-1][1])
