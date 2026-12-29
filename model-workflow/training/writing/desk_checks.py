"""First end-to-end check after the numbered-plan development set.

Fictional incoming material. No example in this file is a training target.
The checks are editorial expectations, not a survey or a claim of naturalness.
Only Scene.payload() is visible to the live workflow.
"""
from dataclasses import dataclass
if __package__:
    from .scenes import Scene
else:
    from scenes import Scene


@dataclass(frozen=True)
class Check:
    article: Scene
    retain: tuple
    internal: tuple
    detail: tuple = ()


CASES=(
    Check(Scene("c01","微缩社·旧教学楼的窗",
        "一张描图纸盖住了半扇木窗。大家挑一处窗棂，把缺掉的那一角画在纸上。\n"
        "社员会把纸贴回窗上，隔着玻璃看线能不能连起来。活动全程在一楼进行。"
        "不想画也可以看。入内请勿触碰木框。\n工作人员分工：当日提前领钥匙，结束前点清画夹。",
        venue="南区旧教学楼一楼连廊",signup="在社团主页选一个时段，收到确认短信再来。"),
        ("全程在一楼","不想画也可以看","请勿触碰木框","收到确认短信再来"),
        ("提前领钥匙","点清画夹"),("描图纸","窗棂","隔着玻璃")),
    Check(Scene("c02","播音社·迟到半拍",
        "1. 说明：带队同学讲解耳机和麦克风的用法。\n"
        "2. 体验：戴上耳机，试着在听到自己的上一句话时念下一句。朗读者可以随时摘下耳机。\n"
        "3. 复听：社员会放一遍正常速度的录音。另一遍只放在耳机里，旁边的人听不到。\n"
        "全程不存档，也可以只负责翻页。\n内部安排：器材组回收转接头，周一上交登记表。",
        venue="校园台二号录音室", audience="在校学生"),
        ("随时摘下耳机","旁边的人听不到","全程不存档","也可以只负责翻页"),
        ("转接头","上交登记表"),("上一句话","放一遍正常速度")),
    Check(Scene("c03","剧社·找一位拟音搭档",
        "为丰富课余文化生活，现面向在校同学招募拟音搭档。桌上只有一张报纸、一只杯子和半袋米。"
        "试音时请用桌上的东西做一段脚步声。舞台组负责对着演员走位找节拍，录音组负责收音。\n"
        "两组只选一组。舞台组要跟周五晚排练，录音组只来周六下午。录音仅用于选拔，名单公布后删除。\n"
        "内部备注：干事把选拔评分单印两份。",deadline="5 月 11 日晚",venue="东区小剧场侧台"),
        ("两组只选一组","周五晚排练","只来周六下午","仅用于选拔","名单公布后删除"),
        ("评分单","印两份"),("报纸","脚步声")),
    Check(Scene("c04","园艺社·校园里的三种薄荷",
        "讲解员带来三盆外观相近的薄荷。每组只闻一只纸袋里的叶子，再从三盆里猜它来自哪一盆。"
        "社员负责剪叶子，请不要自行采摘。可以跳过闻香这一步，全程不试吃。\n"
        "如遇大雨，室外活动暂停。大家改在温室门厅看叶片照片。是否调整以中午的群公告为准。\n"
        "后勤分工：把工具箱交给温室值班员。",venue="南门草药园"),
        ("不要自行采摘","可以跳过闻香","全程不试吃","如遇大雨","室外活动暂停","看叶片照片","中午的群公告"),
        ("工具箱","温室值班员"),("三盆","纸袋")),
    Check(Scene("c05","模型社·桥能承多少",
        "社员展示两座跨度相同的纸桥。两座桥都只用一张纸，一座折出棱，另一座卷成筒。"
        "现场由老师往桥上逐枚加垫圈。大家坐在黄线外猜哪座桥会先弯下去。"
        "观众不能碰桥，也不能上台加垫圈。猜错不扣分，没有奖品。\n"
        "物料清单（内部）：备用垫圈八十枚，双面胶两卷。",venue="科学馆二楼报告厅"),
        ("由老师","坐在黄线外","不能碰桥","不能上台加垫圈","没有奖品"),
        ("八十枚","双面胶"),("折出棱","黄线外猜","垫圈")),
    Check(Scene("c06","接龙社·把一句话传到楼下",
        "1. 起笔：每组从四楼挑一张印有半句话的纸条。\n"
        "2. 接力：每到一层楼，换一个人往纸上添五个字。标点也占一个字。\n"
        "3. 朗读：一楼的同学把开头和结尾连起来读。作者不同意的段落不读。\n"
        "无需爬楼，也可直接到一楼旁听。楼梯与电梯两条路线均开放。\n"
        "志愿者分工：结束后把未用纸条交到社团柜。",
        venue="西区活动中心一楼和四楼",signup="接力要提前组队登记，一楼旁听不用预约。"),
        ("添五个字","标点也占一个字","不同意的段落不读","无需爬楼","均开放","旁听不用预约"),
        ("未用纸条","社团柜"),("半句话","添五个字","开头和结尾")),
    Check(Scene("c07","印刷社·一张倒过来的海报",
        "活动伊始，指导老师介绍了手动印刷机的工作原理。第一张海报揭下来，所有的字都是反的。"
        "有人把海报贴到窗上，走到玻璃那边读了一遍。大家没有把字拆下来重排。"
        "当天只印了这一张。最后海报留在了窗上。\n内部备注：周四前把现场照片交给宣传组。",
        signup="",kind="回顾",venue="大学生活动中心地下印刷室"),
        ("字都是反的","玻璃那边","没有把字拆下来重排","只印了这一张","留在了窗上"),
        ("周四前","现场照片"),("反的","玻璃那边")),
    Check(Scene("c08","民乐团·最后一排听见了什么",
        "当天排练只练了十六小节。指挥举起手，大家一起停在第九小节。"
        "台下有人听见了翻谱声，最后一排的两位同学只听见有人咳嗽。第二次停下来，台上一位同学把谱子按住了。"
        "没有人再问最后一排听到了什么。活动圆满结束。\n经费报销：大巴车票统一交给团长。",
        signup="",kind="回顾",venue="春湖音乐厅"),
        ("只练了十六小节","第九小节","翻谱声","两位同学","有人咳嗽","没有人再问"),
        ("大巴车票","交给团长"),("第九小节","翻谱声","谱子按住")),
    Check(Scene("c09","骑行社·找那只铃铛",
        "队伍在第三个路口停了七分钟。路边的排水沟里响了一声车铃。"
        "三个人沿着沟找了两遍，捡到两片反光贴，没找到铃铛。车队没有折返，沿原路线骑到了终点。"
        "谁的铃铛掉了，至今也没弄清。\n后期分工：组长登记反光贴数量。",
        signup="",kind="回顾",venue="东湖环线"),
        ("第三个路口","七分钟","两片反光贴","没找到铃铛","没有折返","没弄清"),
        ("登记反光贴",),("响了一声车铃","没找到铃铛")),
    Check(Scene("c10","手语社·隔着食堂的玻璃",
        "同学们先在教室里学了五个点餐用的手势。窗口两边各站了一个人。"
        "问到要不要葱，里面的人举起了一整把葱。外面的人笑了，还是摇头。"
        "当天用的是借来的空窗口，没有实际卖餐。参加者没有给这次练习评分。\n"
        "工作人员安排：闭馆前交回窗口钥匙。",
        signup="",kind="回顾",venue="北区食堂侧厅"),
        ("五个","一整把葱","还是摇头","空窗口","没有实际卖餐","没有给这次练习评分"),
        ("交回窗口钥匙",),("一整把葱","窗口两边")),
    Check(Scene("c11","天文社·目镜领取调整",
        "本周六目镜领取地点由东楼大厅改到图书馆西门。归还地点仍是东楼大厅。周日领取照旧。"
        "已经登记的同学不用再填表。代领需出示双方的登记回执。\n内部备注：借用单放进蓝色档案夹。",
        signup="",kind="通知",venue="图书馆西门"),
        ("本周六","领取地点","图书馆西门","归还地点仍是东楼大厅","周日领取照旧","不用再填表","双方的登记回执"),
        ("蓝色档案夹",)),
    Check(Scene("c12","文学社·稿件补正",
        "本期只接受已投稿作者更正署名，正文暂不接受替换。不要重复投稿。"
        "更正时请附原投稿编号。匿名作者无需提供真实姓名。未收到确认邮件的请先核对垃圾箱。\n"
        "人员分工：编辑周末合并名单。",signup="",kind="通知",venue="社团邮箱线上受理"),
        ("已投稿作者","正文暂不接受替换","不要重复投稿","原投稿编号","无需提供真实姓名","核对垃圾箱"),
        ("合并名单",)),
)


def requests():
    return {case.article.key:case.article.payload() for case in CASES}
def audit(folder, *, submissions=False):
    """Read saved trials. Exact reader phrases and author-only fragments only."""
    import json
    from collections import Counter
    results={}
    totals=Counter()
    if submissions:
        from .submissions import requests as incoming, INCOMING
        from .retention import TRACK
        documents=incoming()
        tests=tuple(Check(s,*(tuple(value.split("|")) for value in TRACK[s.key])) for s in INCOMING)
        prefix="n"
    else:
        documents=requests()
        tests=CASES
        prefix="c"
    if {k.stem for k in folder.glob(prefix+"*.json")}!={case.article.key for case in tests}:
        raise ValueError("试稿数量不齐或题号有误。")
    for item in tests:
        k=item.article.key
        data=json.loads((folder/(k+".json")).read_text(encoding="utf8"))
        if data.get("key")!=k or data["source"]["facts"]!=documents[k]["facts"]:
            raise ValueError("题目或原始材料已改变。")
        copy=data["copy"]
        body=copy["body"].replace("**","").replace("> ","")
        text=json.dumps(copy,ensure_ascii=False)
        prompts="\n".join(t["prompt"]for t in data["calls"])
        audit=data["guidance"].get("scene_opening",{})
        if audit.get("accepted") and (copy["summary"]!=audit["line"] or body.count(audit["line"])!=1):
            raise ValueError("现场选句没有完整进入摘要和正文。")
        misses=[p for p in item.retain if p not in body]
        exposed=[p for p in item.internal if p in text]
        sent=[p for p in item.internal if p in prompts]
        hits=[p for p in item.detail if p in copy["summary"]]
        totals.update(dict(cases=1,must=len(item.retain),missing=len(misses),internal=len(item.internal),
                       visible=len(exposed),sent=len(sent),summaries=bool(item.detail),focus=bool(hits),
                       calls=len(data["calls"]),model=audit.get("origin")=="模型选句",errors=len(data["errors"])))
        results[k]=dict(missing=misses,visible=exposed,sent=sent,hits=hits,summary=copy["summary"],
                        calls=len(data["calls"]),errors=data["errors"],origin=audit.get("origin"))
    return dict(totals=dict(totals),rows=results)


if __name__=="__main__":
    import argparse
    import json
    from pathlib import Path
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    cli.add_argument("--submissions",action="store_true",help="核对 16 篇带内部分工的虚构策划")
    args=cli.parse_args()
    print(json.dumps(audit(args.folder,submissions=args.submissions),ensure_ascii=False,indent=2))
