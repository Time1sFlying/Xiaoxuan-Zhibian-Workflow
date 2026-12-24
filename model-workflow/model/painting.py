"""Qwen Image via Beijing Model Studio. No request credentials in client responses."""
import colorsys
import io
import json
from . import bailian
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

