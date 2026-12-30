"""Qwen Image via Beijing Model Studio. No request credentials in client responses."""
import colorsys
import io
import json
from . import bailian, editorial, visual
import re
import urllib.error
import urllib.parse
import urllib.request
from PIL import Image

MODEL = 'qwen-image-2.0'
LIMIT = 20 * 1024 * 1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

open_url = urllib.request.build_opener(NoRedirect()).open

def prompt(facts, direction):
    style=visual.scene_art.medium(facts.get("artStyle","auto"))
    matched=visual.scene_art.match(facts)
    if style!="auto":
        if matched:
            return visual.scene_art.brief(matched,direction,style)
        # Keep the existing private-scene redactions. The style overrides
        # medium only; don't resend the original activity file or schedule.
        direction=visual.scene_art.DIRECTIONS[style]+direction.strip()
        unstyled={k:v for k,v in facts.items() if k!="artStyle"}
        brief=prompt(unstyled,direction)
        if style=="photo":
            brief=brief.replace("示意插画","示意画面").replace("主视觉插画","主视觉").replace("完整插画","完整画面")
        return brief
    if matched:
        return visual.scene_art.brief(matched,direction)
    scene = editorial.desk_scene(facts)
    if not scene and visual.revisit(facts):
        style=direction.strip()[:350] or "南方校园的树影和砖墙，青绿、暖灰和砖红，水粉和木版画相结合。"
        return ("为校园摄影活动创作一张横向 3:2 的示意插画。第一人称，右下角伸来的一只手拿着一张有白边的老照片。"
                "照片里的旧楼和现在的校园建筑在同一个机位，老照片上的小树在眼前已长大。照片内用黑白，照片外用彩色。"
                "手指和旧照居中，照片占画面宽度四成，竖裁时四边要留得住。不要文字、标志、二维码、真实人脸或具体校名。"+style)
    if not scene and visual.film_roll(facts):
        style=direction.strip()[:350] or "深靛蓝、暖米黄、朱红，水粉色块和丝网印刷的纸纹。"
        return ("画一幅横向 3:2 的校园摄影社示意插画。俯视倾斜的灯箱，一条弯曲的棕色摄影底片横穿画面。"
                "底片两边都有细小整齐的方孔。中央立着一只黑色圆筒放大镜，镜片内放大一格抽象色块。"
                "画面边缘露出红色纸袋，放大镜和齿孔留在画面中间，方便裁正方形。"
                "不要画出照片的真实内容、人物、地点、文字、数字、水印、校徽和二维码。"+style)
    if scene:
        text = facts["name"] + "\n" + facts.get("detail","")
        action = {
            "note": "有人正把一张画纸沿桌面轻轻传给身旁的同学，画面边缘只露出递纸和接纸的手与不同颜色的袖口。",
            "print": "一双手正从一张版画纸上轻轻揭下一片沾着墨的树叶，留下细密的叶脉纹理，旁边是滚墨筒。",
            "sketch": "有人手持一支削好的彩铅，正在一张纸上描出最后一笔，画面边缘只露出手和袖口。",
        }[scene]
        props = ""
        if re.search("贴纸|便签|便利贴", text):
            props += "纸的边缘贴着几枚不同颜色与形状的小贴纸，留有手绘小图案。"
        if editorial.desk_drawing(facts) == "trail":
            props += "画纸中央画着一条蜿蜒穿过两片草坡、通向暖色落日的小路，路从纸面悄悄延伸到桌上。"
        style = direction.strip()[:350] or (
            "安静、亲密的校园生活绘本，细腻的水粉色块、天然纸张颗粒和彩铅线条，"
            "柔和的青绿色、杏黄和砖红。午后窗影斜落在桌面，注意细节与留白。"
        )
        # Send only a controlled scene description, not names, quotes or the private agenda.
        return ("创作一张横向 3:2 的校园推文主图。俯视一张有木纹的桌子。" + action + props +
                "把手与纸的接触点和主要图案集中在画面中央六成范围内，四边自然延展。"
                "一幅完整插画，无文字、数字、徽标、二维码、边框或拼版，不出现可辨认的人脸。" + style)
    brief = direction.strip()[:350] or '根据活动的具体场景自主选择媒介、色调、光影和构图，突出最有辨识度的物件。'
    return ('为高校校园活动创作一幅完整的横向主视觉插画，画面用于推文、海报及封面。'
            '从内容中提炼一个具体场景和动作，避免通用图标拼贴。主体居中，重要元素在中央六成区域，'
            '四周自然延伸，适合横竖裁切。只绘制画面，不出现文字、数字、标签、校徽、边框、二维码或排版。'
            '活动主题：'+facts['name'][:100]+'。活动内容：'+facts['detail'][:650]+'。美术方向：'+brief)

def generate(facts,direction):
    url=bailian.endpoint('/api/v1/services/aigc/multimodal-generation/generation')
    payload=dict(model=MODEL,input=dict(messages=[dict(role='user',content=[dict(text=prompt(facts,direction))])]),
                 parameters=dict(size='1536*1024',n=1,prompt_extend=True,watermark=False))
    request=urllib.request.Request(url,json.dumps(payload).encode(),
        bailian.headers())
    try:
        with open_url(request,timeout=200) as res:
            parts=json.load(res)['output']['choices'][0]['message']['content']
        link=next(p['image'] for p in parts if 'image' in p)
        parsed=urllib.parse.urlsplit(link)
        if parsed.scheme!='https' or not re.fullmatch(r'[a-z0-9-]+\.oss-[a-z0-9-]+\.aliyuncs\.com',parsed.netloc):
            raise ValueError()
        with open_url(link,timeout=60) as res:
            blob=res.read(LIMIT+1)
        if len(blob)>LIMIT:
            raise ValueError()
        with Image.open(io.BytesIO(blob)) as im:
            if im.format!='PNG' or im.width*im.height>5000000:
                raise ValueError()
            im.verify()
        return io.BytesIO(blob)
    except urllib.error.HTTPError as e:
        reason={401:'请检查密钥',403:'请检查空间权限或下载链接',429:'调用频繁，请稍后再试',400:'请检查提示内容和模型权限'}.get(e.code,'请检查额度和服务状态')
        raise ValueError(f'千问绘图失败（{e.code}），{reason}。未切换到模板。') from None
    except (OSError,KeyError,ValueError,IndexError,TypeError,StopIteration):
        raise ValueError('未取得有效绘图结果，请检查网络和百炼调用记录，避免重复计费。') from None

def palette(path):
    with Image.open(path) as im:
        thumb=im.convert('RGB').resize((24,16))
        pixels=[thumb.getpixel((x,y)) for x in range(24) for y in range(16)]
    r,g,b=max(pixels,key=lambda p:max(p)-min(p))
    hue=colorsys.rgb_to_hsv(r/255,g/255,b/255)[0]
    def tone(h,s,v):
        return '#%02x%02x%02x'%tuple(round(t*255) for t in colorsys.hsv_to_rgb(h%1,s,v))
    return dict(ink=tone(hue,.65,.32),accent=tone(hue+.42,.8,.56),paper=tone(hue,.055,1),divider='line')

