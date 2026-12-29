"""Fictional trials for the editorial contract. A real plan can be added locally."""
import argparse
import json
import sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R))
from model import story, guidance, guided_draft, publication, editorial, materials, center, workshop_copy


def facts(p):
    f=center.extract('\n'.join(materials.pages(p)),False)
    f.update(mode="预告")
    if editorial.is_past(f): f.update(past_event=True,demo=True)
    return f


def inputs(plan=None):
    data={}
    examples=[('小麦', R/'examples/folio/纸上工作坊.md'), ('拓印',R/'examples/leaf/长文案策划样例.md')]
    if plan:
        examples.insert(0,("本地来稿",plan))
    for name,p in examples:
        f=facts(p)
        scene=story.spine(f) if editorial.paper_exchange(f) else story.workshop_scene(f)
        data[name]=[f,scene]
    for name,detail in [
        ("暗房放相","一张底片可以印出深浅不同的照片。\n1. 从同一张底片上选一处细节，裁一条相纸。\n2. 改变曝光时间，把试条放进显影液。\n3. 比较试条上几段影像的明暗。"),
        ("留声地图","从食堂门口走到操场，听听这段路上最响的声音。\n1. 沿路录下餐具声和脚步声。\n2. 回到教室，把声音标在手绘地图上。"),
        ("叶子装订","把散开的旧讲义重新订成一本册子。\n1. 从旧讲义中挑出空白页，对折排好。\n2. 沿折痕打孔，用棉线缝成小册子。"),
        ("观星","在湖边用望远镜看月亮，小组轮流观测。\n1. 调整望远镜焦距，找月面明暗交界的地方。\n2. 画下眼睛看到的环形山。"),
        ("夜骑检修","刹车手感变松，先停下来看看。\n1. 捏下刹把，观察两块刹车皮的位置。\n2. 对照检修表记录刹车皮的磨损情况。"),
        ("方言录音","同一个词，在不同家乡会怎么念？\n1. 选一个食物名，用家乡话读一遍，录下声音。\n2. 戴上耳机，对照同学的录音听一听。"),
        ("陶片修复","桌上放着两块断开的陶片。\n1. 将陶片的断面对在一起，看看缺口能否对上。\n2. 在纸上描出拼合后的轮廓。")
        ]:
        f=dict(name=name+'工作坊',detail=detail,mode='预告',signup='填写校内表单')
        data[name]=[f,story.workshop_scene(f)]
    return data


def pre(f):
    return '\n'.join([guidance.directions('copy'),guided_draft.purpose(f),publication.guidance('letter',publication.resolve('yunfeng'))])


def build(out,plan=None,*,outline=False):
    items=[]
    for name,(f,scene) in inputs(plan).items():
        if not scene:
            raise ValueError("需要能匹配工作坊写法的公开步骤")
        if not outline and workshop_copy.can_polish(scene):
            suggestion=workshop_copy.guided_outline(scene,story.outline(scene))
            job=workshop_copy.polish_prompt(suggestion)
        else:
            job=workshop_copy.frame_prompt(workshop_copy.angles(scene))
        msg=pre(f)+'\n'+job
        items.append(dict(id=name,scene=scene,prompt=msg))
    with out.open("x",encoding="utf8") as f:
        json.dump(items,f,ensure_ascii=False,indent=2)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--plan',type=Path)
    parser.add_argument('--outline',action='store_true',help='复测旧版提纲写法，不给出可编辑的底稿')
    args=parser.parse_args()
    build(args.out,args.plan,outline=args.outline)
