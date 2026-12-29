"""Serve only the editor and locally generated deliverables."""
from . import bailian, drafts, editorial, lead, local_writer, story, guided_draft, guided_proof, guidance
import base64
import io
import json
import re
import shutil
import tempfile
import urllib.request
import urllib.error
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from . import studio, materials, visual, painting, gallery, decoration, notice, text_api
from .layout import choose_layout
from . import publication, reader_turn, voice, line_edit, writing_lesson, reader_question, opening
from .word_preview import LIGHT_WORD, OTHER_WORD, blank_page

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'model-output'/'studio'
FIELDS = ('account','name','date','place','detail','signup')
FILES = {'hero':'hero.png','article':'图文预览.html','word':'秀米带图稿.docx','md':'秀米正文.md','report':'审核.json',
         'proof':'Word导入预览.html','lite':LIGHT_WORD,
         'poster':'海报与封面/海报.png','wide':'海报与封面/横封面.png',
         'square':'海报与封面/方封面.png','double':'海报与封面/双图封面.png'}
# The original export list is shared with clients that expect one file per key.
# The second illustrated Word exists only when a complete theme can be painted.
DOWNLOADS = {**FILES, 'other':OTHER_WORD, 'phone':'手机试读.html',
             'centered':'海报与封面/秀米居中裁切封面.png',
             'format':'投稿格式.json', 'submission':'投稿核对.json'}

TEXT_API = None


def configure_writers(offline):
    """Pick providers once on startup. Browser requests never supply keys or URLs."""
    global TEXT_API
    TEXT_API = None if offline else text_api.ChatWriter.from_env()
    if offline:
        bailian.KEY = ""
    elif TEXT_API is None:
        bailian.configure()


def ask(prompt):
    if TEXT_API is not None:
        msg = TEXT_API(prompt)
        if prompt.startswith((opening.INSTRUCTION, reader_question.INSTRUCTION)):
            return msg
        return text_api.decode(msg)
    payload = dict(model='qwen-plus', enable_thinking=False,
        response_format={'type':'json_object'},messages=[
            {'role':'system','content':text_api.SYSTEM},
            {'role':'user','content':prompt}])
    req=urllib.request.Request(bailian.endpoint('/compatible-mode/v1/chat/completions'),json.dumps(payload).encode(),
        bailian.headers())
    try:
        with urllib.request.urlopen(req,timeout=120) as response:
            msg=json.load(response)['choices'][0]['message']['content']
        if prompt.startswith((opening.INSTRUCTION, reader_question.INSTRUCTION)):
            # Preserve malformed replies and duplicate keys for the strict selector.
            return msg
        return text_api.decode(msg)
    except urllib.error.HTTPError as e:
        raise ValueError({401:'密钥无效',402:'余额不足',429:'请求频繁，请稍后再试'}.get(e.code,'千问 请求失败 '+str(e.code))) from None
    except (OSError,KeyError,IndexError,TypeError,ValueError):
        raise ValueError('千问 连接失败或响应格式异常，请检查网络后重试。') from None

def extract(text, ai, *, with_proof=False):
    if not text.strip():
        raise ValueError('请先粘贴活动通知或导入可读取的文档')
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/'原文.txt'
        file.write_text(text,encoding='utf8')
        result=materials.intake([file])
    vals=result['facts']
    if ai:
        vals=ask('提取原文中的主办方 account、活动名 name、完整时间 date、地点 place、活动内容 detail、报名方式 signup，返回 JSON 字符串字段，缺失或冲突留空。原文：'+text[:40000])
    # A suggested year/room or a guess about which of several sessions to use
    # must not silently replace what was actually specified beside a label.
    blocked=set(result['conflicts'])|set(result['held'])
    fields={k:vals.get(k,'') if isinstance(vals.get(k),str) and k not in blocked else '' for k in FIELDS}
    if ai:
        for k in ('date','place'):
            if result['facts'].get(k):
                fields[k]=result['facts'][k]
            elif fields[k] and re.sub(r"\s+","",fields[k]) not in re.sub(r"\s+","",text):
                fields[k]=""
        if result['signup_heading'] and not result['facts'].get('signup') and fields.get('signup') not in text:
            fields['signup']=''
    # A model should not resolve conflicting eligibility/deadlines or turn staff counts into a quota.
    fields.update({k:result['facts'].get(k, '') for k in editorial.EXTRA})
    fields['credit_check']=any('问卷星' in message and '素拓网' in message for message in result['warnings'])
    fields['checks']=[]
    if not ai and not fields["name"] and "name" not in result["conflicts"]:
        suggestion=materials.cover_title(text)
        if suggestion:
            fields["name"]=suggestion
            fields["checks"].append("活动名来自策划书首页标题，提交前请核对。")
    if fields['credit_check']:
        fields['checks'].append(editorial.DUAL)
    fields['checks'].extend(notice.reminders(result,fields))
    if with_proof:
        fields['proof']=notice.proof(result,fields)
    if re.search(r"(?m)^\s*(?:测试用虚构活动|虚构活动|本活动为虚构示例)[，。](?:[^\n]{0,28})?请勿发布[。！]?\s*$",text):
        fields["demo"] = True
        fields["checks"].append("材料标明是虚构活动，成稿会标记为试排。")
    if editorial.is_past(dict(fields, mode='预告')):
        fields['checks'].append('资料日期已过。选择预告时会标记为往期试稿。')
    return fields

def illustration(data):
    """Local, stateless preview. No writing request, image generation or save."""
    if not isinstance(data,dict) or data.get("mode") not in ("预告","回顾","通知"):
        raise ValueError("请选稿件类型。")
    fields=("name","account","date","detail","mode")
    if not all(isinstance(data.get(k,""),str) and len(data.get(k,""))<=100000 for k in fields):
        raise ValueError("活动字段过长或格式不符。")
    facts={k:data.get(k,"").strip() for k in fields}
    if editorial.is_past(facts):
        facts["past_event"]=True
    key=visual.choose_stock(guided_draft.public_material(facts))
    spec=visual.scene_art.SCENES.get(key,{})
    return dict(key=key,label=visual.STOCK.get(key,""),alt=spec.get("alt",""))


def create(data, *, store=None, model_write=None, reviewer=None, numbered_opening=True,
           text_only=False, replay=False):
    """Optional Python adapters receive a prompt, returning a dict or JSON string.

    Neither adapter is selectable by URL in requests from the browser.
    """
    store=OUT if store is None else store
    f=data['facts']
    if f.get('confirmed') is not True:
        raise ValueError('请先核对资料')
    event=uuid.uuid4().hex
    f={k:f.get(k,'') for k in (*FIELDS,'mode')}
    if f['mode']!='预告':
        f.pop('signup')
    else:
        for key in editorial.EXTRA:
            value=drafts.line(data['facts'].get(key, ''))
            if value:
                f[key]=value
                f.setdefault('required',[]).append(value)
        if data['facts'].get('credit_check') is True:
            f['credit_check']=True
    f.update(event_id=event,confirmed=True,review_mode="draft",credits=data.get('credits',{}))
    notes=[]
    if not drafts.line(f['name']):
        raise ValueError('请填写活动名称')
    for key,label in zip(FIELDS,('主办单位','活动名称','时间','地点','活动内容','报名方式')):
        if key not in f:
            continue
        if key!='detail':
            f[key]=drafts.line(f[key])
        if not f[key].strip():
            f[key]=label+'待确认'
        if re.search('待确认|待定|待补充|待核实', f[key]):
            notes.append(label+'尚待确认，请在发布前补齐。')
    if not f['account']:
        f['account']='主办单位待确认'
    if editorial.is_past(f):
        f.update(past_event=True, demo=True)
    elif data['facts'].get('demo') is True:
        f['demo'] = True
    f['credits']={k:drafts.line(v) for k,v in f['credits'].items() if k in studio.ROLES}
    studio.validate(f)
    ai=data.get('ai') is True or model_write is not None
    text_writer = model_write if model_write is not None else ask
    writer_name = ("离线答卷" if replay else "指定写作模型") if model_write is not None else (
        "自定义写作接口" if TEXT_API else "千问 Plus")
    guided = data.get('guided') is True and 'copy' not in data
    add_question = data.get('readerQuestion') is True and 'copy' not in data
    if add_question and not guided:
        raise ValueError("替读者问一句需要开启分步编排与复核。")
    local = data.get('localWriter',True) is True
    preference = data.get('style', '')
    if guided:
        preference = guided_draft.public_lines(preference)
    selected = None
    if "voice" in data:
        if not guided:
            raise ValueError("请开启分步编排与复核后再应用旧稿写法。")
        selected = voice.reference(data["voice"],f["mode"],preference,past=f.get("past_event",False))
    public = guided_draft.public_material(f)
    facts_only = "copy" not in data and guided_draft.material_only(public)
    material = public if guided or facts_only else f
    missing_direction = {
        "预告":"还缺参加者到场能做或看到的一件事。",
        "回顾":"还缺现场确实发生的一件事。",
        "通知":"还缺具体通知事项和受影响的对象。",
    }[f["mode"]] + "已沿用资料，跳过文案模型。" if facts_only else ""
    # A short change notice already *is* the announcement. A full-draft
    # request can turn a room change into an invitation to a new meeting.
    keep_copy = facts_only or guided and not editorial.workshop(f) and (
        reader_turn.fixed_wording(preference)
        or (f["mode"]=="通知" and len(material["detail"])<=320
            and bool(re.search("改为|调整|变更|移至|不变|改到|迁至|取消|延期|关闭|改在|暂缓|暂停",material["detail"]))))
    if guided and material["detail"] != f["detail"] and material["detail"] == "活动内容待确认":
        notes.append("活动内容只找到内部安排，请补充可以公开的活动细节。")
    chosen=data.get('theme','auto')
    theme={'layout':choose_layout(data.get('layout','auto'), f),
           'decoration':decoration.validate(data.get('decoration','auto'))}
    if data.get('reader') is not None:
        theme["reader"] = publication.resolve(data["reader"])
        if data.get("layout", "auto") == "auto":
            theme["layout"] = choose_layout("mobile", f)
    if theme["layout"] in publication.EDITIONS:
        theme.setdefault("reader", publication.resolve("club"))
    reading_guide = publication.guidance(theme["layout"],theme.get("reader"))
    exchange=editorial.paper_exchange(f)
    narrative=exchange or (theme['layout']=='story' and editorial.workshop(f))
    if guided and not narrative and data.get("layout", "auto") in ("auto", "mobile") and editorial.workshop(f):
        # Reuse a matched, already tested workshop outline without forcing its visual theme.
        scene = story.workshop_scene(f)
        narrative = bool(scene and story.outline(scene))
    if (guided and not narrative and (ai or (local and local_writer.available()))
            and editorial.workshop(f) and re.search(r"工作坊|手作|拓印|拼贴|手工|体验课|体验营", f["name"])
            and data.get("layout","auto") in ("auto","mobile","letter","feature")):
        scene = story.workshop_scene(f)
        narrative = lead.supported(scene)
    if facts_only:
        narrative = False
        notes.append(missing_direction)
    if narrative:
        f['omit_blank_credits']=True
    local_sheet = None
    # Only the short-copy request changes. Visual and layout review keep
    # their own prompts, and the long-form paths keep their existing writers.
    line_strategy = data.get("lineStrategy","joint")
    if line_strategy not in ("joint","focus","scene"):
        raise ValueError("请选用已有的短稿写作方式。")
    scene_mode=line_strategy=="scene" and "copy" not in data
    if scene_mode and (not guided or data.get("workshopLora") is True):
        raise ValueError("选现场原句请开启分步编排，关闭工作坊微调版。")
    if data.get("lineEditing") is True and not scene_mode:
        if (not guided or not local or ai or data.get("workshopLora") is True
                or not local_writer.lines_ready()):
            raise ValueError("逐句试写需要本机 9B 和分步编排，请关闭千问 Plus 与工作坊微调版。")
        if not narrative and not keep_copy:
            local_sheet = line_edit.prepare(material, guided_draft.public_lines(f["detail"]), preference)
        if local_sheet:
            text_writer = local_writer.write
            writer_name = local_writer.PROVIDER + " · 逐句试写"
        elif not keep_copy:
            notes.append("本次资料适用原有的工作坊或长稿流程，已略过逐句试写。")
    if line_strategy=="focus" and not (guided and (ai or data.get("lineEditing") is True)):
        raise ValueError("分开起题和配图时，请开启分步编排并选择短稿写作模型。")
    write_copy = (ai or bool(local_sheet)) and not scene_mode
    store.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        art=Path(tmp)/'hero.png'
        photo=None
        insertions=[]
        previous=data.get('previous')
        if previous and re.fullmatch('[0-9a-f]{32}',previous):
            saved=store/previous/'hero.png'
            if saved.is_file():
                photo=saved
            if 'copy' in data and (saved.parent/'版式.json').is_file():
                original_plan=studio.read(saved.parent/'版式.json')
                if "reader" in original_plan and "reader" not in data:
                    if studio.checksum(original_plan)!=studio.read(saved.parent/'审核.json').get('layout',{}).get('hash'):
                        raise ValueError("投稿格式校验失败，请切换到完整的原稿。")
                    theme["reader"] = publication.recover_profile(saved.parent,original_plan)
                if any(k.startswith('inline') for k in original_plan['assets']):
                    audit=studio.read(saved.parent/'审核.json')
                    if studio.checksum(original_plan)!=audit.get('layout',{}).get('hash'):
                        raise ValueError('原稿配图校验失败，请换一个完整版本。')
                    insertions=gallery.restore(saved.parent,original_plan)
        if data.get('image'):
            photo=io.BytesIO(base64.b64decode(data['image'],validate=True))
        draw=data.get('paint') is True
        if chosen=='auto' and not exchange and not (photo or previous or draw):
            chosen=visual.choose_stock(public) or chosen
        if draw and (previous or photo or 'copy' in data):
            raise ValueError('请单独选择 AI 绘图或上传图片')
        painted=draw
        if previous and isinstance(photo,Path) and photo.is_file():
            old=json.loads((photo.parent/'project.json').read_text(encoding='utf8'))
            painted=old.get('painted',False)
        draft_cache={}
        sources={}
        review_trace = {}
        accepted_copy={}
        prose_audit = {"workshop_requested": True} if data.get("workshopLora") is True else {}
        primary = {"calls": 0, "failed": False}
        reference = selected or (guided_draft.reference_for(f) if guided else {})
        if reference.get("warning"):
            notes.append(reference["warning"])
        def dispatch(fn, prompt):
            short_job = prompt.startswith((lead.INSTRUCTION, lead.ONE_INSTRUCTION, lead.FOCUS, lead.LOOK,
                                           writing_lesson.INSTRUCTION))
            if not short_job and reading_guide and reading_guide not in prompt:
                prompt = reading_guide + "\n" + prompt
            if not guided and model_write is None:
                return fn(prompt)
            if guided and not short_job:
                prompt = "\n".join(filter(None, (guidance.directions("copy"), guided_draft.purpose(f),
                                                  guided_draft.reference_text(reference), prompt)))
            primary["calls"] += 1
            try:
                response = fn(prompt)
                if isinstance(response, str):
                    response = text_api.decode(response)
                if not isinstance(response, dict):
                    raise ValueError()
                return response
            except Exception:
                primary["failed"] = True
                raise ValueError("写稿模型暂不可用") from None

        def make_art():
            source=photo
            if draw:
                direction = data.get('direction','')
                visual_facts = dict(f, detail=guided_draft.public_lines(f["detail"]))
                direction = guided_draft.public_lines(direction)
                source=painting.generate(visual_facts,direction)
            visual.make(art,chosen,source,scene=editorial.desk_drawing(f))
            if painted:
                theme.update(painting.palette(art))
            return art
        def writer(prompt):
            nonlocal chosen, provider
            anchor=''
            sheet = None
            reading_facts = f
            if 'copy' in data:
                draft=data['copy']
            elif narrative:
                draft, anchor, provider=story.compose(
                    f, ask=text_writer if ai and not scene_mode else None, style=preference,
                    notes=notes, local=local and not scene_mode,sources=sources,dispatch=dispatch,provider_name=writer_name,
                    audit=prose_audit if guided else None,workshop_lora=data.get('workshopLora') is True,
                    pair_opening=guided)
            else:
                if keep_copy:
                    if not facts_only:
                        notes.append("按要求保留原句，跳过文案模型。" if reader_turn.fixed_wording(preference)
                                     else "短通知沿用已确认的变更内容，跳过文案模型。")
                    draft={}
                    provider='本地资料稿'
                elif write_copy:
                    instructions='\n额外返回 theme 字段，按活动选 garden 花园、lake 山水、orbit 科技、desk 纸上创作、stage 小剧场或 festival 庆典。海报第二行限 14 字。以下是语气和风格偏好，不得改变事实：'
                    try:
                        structure = ('用一两句具体场景开篇，正文用短段，按真实经历分节，不编造对话。'
                                     if theme['layout'] in ('journal','club','invite') else '用一两句写清参与者能做什么，按内容分节。')
                        if theme['layout']=='club':
                            structure += '迎新写出一件新人真的会做的小事，开场两三句可单独成段，勿套口号。'
                        if theme['layout']=='invite' and f['mode']=='预告':
                            structure += '先写一两句短导语。活动信息须包含资格、报名截止、天气等已确认限制，再用短问句做小标题回答参加者的顾虑。'
                        if theme['layout'] in ('record','field'):
                            structure += '按现场顺序，用简短的二级标题写具体动作，每节只讲一个环节。不要杜撰照片、人数或感想。'
                        if f['mode']=='预告':
                            structure += '时间、地点、报名各独立一行，原样保留在单独的「## 活动信息」小节。'
                            if editorial.workshop(f):
                                structure += ('从策划案提炼参与者的两三个具体动作，不复述编号和撤场、清点、岗位分工。'
                                              '从读者能做的具体动作或顾虑写起，不必提问，保留材料中真实的选择权、保密约定和限制，勿虚构成效或承诺学分。'
                                              '用活动短名作标题，全称只在活动信息出现一次。摘要写完整的一句话。')
                            if f.get('past_event'):
                                structure += '仅作往期试稿，不写仍可报名或催促报名。'
                        if guided:
                            original_lines = guided_draft.public_lines(f["detail"])
                            sheet = local_sheet or line_edit.prepare(material, original_lines, preference)
                            if sheet and line_strategy=="focus":
                                # Narrow the editable positions before constructing the request
                                # and reuse the same sheet when accepting any suggestions.
                                sheet=writing_lesson.limit(sheet)
                                job=writing_lesson.prompt(sheet,material,preference,
                                                          reference=guided_draft.reference_text(reference))
                            else:
                                job = (line_edit.prompt(sheet,material,preference) if sheet else
                                       guided_draft.writing_brief(studio.request(f),preference))
                                if f.get("past_event"):
                                    job="仅作往期试稿，不写仍可报名或催促报名。\n"+job
                        else:
                            job=prompt+'\n'+structure+instructions+preference
                        draft=dispatch(text_writer,job)
                        if sheet:
                            if line_strategy=="focus":
                                draft=writing_lesson.suggestions(draft)
                            draft,reading_facts,audit=line_edit.apply(sheet,material,draft,preference)
                            accepted_copy.update({k:draft[k] for k in audit["candidates"]})
                            if line_strategy=="focus":
                                lens=writing_lesson.lens(material,sheet.rows,preference)
                                audit.update(brief=writing_lesson.VERSION,lens=lens,
                                             direction=writing_lesson.rules().get(lens,""))
                            prose_audit["line_edit"]=audit
                    except ValueError as exc:
                        sheet=None
                        provider='本地资料稿'
                        notes.append(str(exc)+'。已保留本地资料稿，不会自动重试。')
                        draft={}
                    recommendation=draft.get('theme')
                    if (chosen=='auto' and not editorial.desk_scene(f) and isinstance(recommendation,str)
                            and recommendation in visual.THEMES and recommendation not in visual.STOCK
                            and not visual.theatre(f) and not visual.revisit(material) and not visual.film_roll(material)):
                        chosen=recommendation
                else:
                    draft={}
            if not narrative and write_copy and 'copy' not in data and not (isinstance(draft.get('body'),(str,list)) and draft['body']):
                provider='本地资料稿'
            if not narrative and 'copy' not in data and (not write_copy or provider=='本地资料稿'):
                if editorial.workshop(f):
                    draft=editorial.compose(f)
                    if not write_copy:
                        provider='本地策划案改写'
                else:
                    draft=dict(body=drafts.local_body(material))
            draft=drafts.normalize(material,draft,notes)
            guarded_fields = []
            if guided and write_copy and not narrative and provider==writer_name:
                draft, guarded_fields = guided_draft.guard_copy(f,draft)
                if sheet and "body" in guarded_fields:
                    reading_facts=f
                    prose_audit["line_edit"]["adopted"]=[]
                if guarded_fields:
                    notes.append("模型文案含资料外信息或失效招募语，相关字段已改用本地资料。")
            if insertions and 'copy' in data and exchange and isinstance(photo, Path):
                if story.follow_edit(insertions, old['copy']['body'], draft['body']):
                    notes.append('传阅段落已修改，配套插图已随段落移动，请核对。')
            if chosen=='auto' and not exchange and visual.theatre(f):
                chosen='stage'
            if chosen=='auto' and exchange and not (draw or photo):
                chosen='folio'
            if chosen=='auto':
                chosen='desk' if editorial.desk_scene(f) else next((k for k,v in [('orbit','科技|智能|学术'),('festival','晚会|音乐|招新'),('lake','阅读|摄影|山水')] if re.search(v,f['name'])),'garden')
            if chosen not in visual.THEMES:
                chosen='garden'
            if chosen=='folio' and anchor and not (draw or photo or previous) and story.illustrated_pass(anchor):
                if story.ART.is_file() and draft['body'].splitlines().count(anchor)==1:
                    insertions.append(dict(path=story.ART,after=anchor,alt='两只手传递着一张贴满贴纸的画'))
                else:
                    notes.append('未找到完整的配套插图或传阅段落，已保留主视觉。')
            ink,accent,paper,*_=visual.THEMES[chosen]
            theme.update(ink=ink,accent=accent,paper=paper,divider='ginkgo' if chosen=='garden' else 'line')
            draft_cache.update(draft)
            if guided:
                fn = reviewer
                if fn is None:
                    fn = text_writer if ai else local_writer.write if local and local_writer.available() else None
                if primary["failed"] or keep_copy or scene_mode:
                    fn = None
                portrait = chosen in visual.COLUMN_X and not (draw or photo or previous)
                try:
                    revised, trace = guided_draft.arrange(
                        reading_facts, draft, anchor=anchor, inserted=bool(insertions), vertical=portrait,
                        style=preference, write=fn, reference=reference,
                        authored=bool(ai and not scene_mode and not narrative and not sheet and provider==writer_name and 'body' not in guarded_fields),
                        numbered_edits=bool(sheet or scene_mode),
                        story_intro=not anchor and '开场' in sources, reading_guide=reading_guide,
                        material_layout=theme['layout'] if not narrative and (scene_mode or sheet or not ai or provider=='本地资料稿' or 'body' in guarded_fields) else "",
                        invited=prose_audit.get('writing',{}).get('version') in (lead.VERSION, lead.ONE_VERSION, lead.FOCUS_VERSION, lead.LOOK_VERSION))
                except (ValueError, KeyError, TypeError, IndexError):
                    notes.append('编排方案无法安全应用，保留原稿，请检查分节与配图。')
                    trace = dict(schema=guidance.SCHEMA, stages=[], manual=[], skipped=True)
                else:
                    draft = revised
                    draft_cache.update(draft)
                    theme.update(poster_layout=trace['poster']['layout'],
                                 poster_focus=trace['poster']['focus'], emphasis=trace['emphasis'])
                    if trace.get("reader",{}).get("pair"):
                        sources['正文问答'] = '按材料拆分，保留原分工'
                    if trace.get("reader",{}).get("featured"):
                        sources['导语'] = ('按活动材料改写人称' if trace['reader'].get('addressed') else
                                        '按活动材料简化动词' if trace['reader'].get('simplified') else '活动材料原句')
                    if trace.get("added_lead"):
                        sources['导语'] = ('指定复核模型' if reviewer else writer_name if ai else local_writer.PROVIDER)
                    if trace.get('interrupted'):
                        notes.append('复核模型未完成响应，已停止后续文字请求并保留可用内容。')
                if scene_mode:
                    reason=""
                    if narrative:
                        reason="保留工作坊的整段叙述。"
                    elif keep_copy or trace.get("skipped") or trace.get("interrupted"):
                        reason="沿用已核对的资料，不另选摘要。"
                    pick = text_writer if ai else local_writer.write_opening if local and local_writer.lines_ready() else None
                    draft,op=opening.apply(material,draft,guided_draft.public_lines(f["detail"]),write=pick,
                        style=preference,reference=reference,blocked=reason,numbered=numbered_opening,
                        provider=writer_name if ai else local_writer.PROVIDER)
                    trace["scene_opening"]=op
                    primary["calls"]+=op["calls"]
                    if op.get("interrupted"):
                        primary["failed"]=True
                        notes.append(op["reason"])
                    if op.get("caption"):
                        sources["海报副句"]="本地资料编排"
                        trace.get("reader",{}).pop("poster_reason",None)
                    if op["accepted"]:
                        sources["现场摘要"]=op.get("provider",op["origin"])+" · 资料原句"
                        draft_cache.update(draft)
                if add_question:
                    # A single extra, bounded request sees only public context and an answer.
                    # Keep its call count separate from drafting and layout review.
                    reason = ""
                    if primary["failed"] or trace.get("interrupted") or trace.get("skipped"):
                        reason="上一阶段未完成，跳过额外提问。"
                    elif keep_copy or facts_only:
                        reason="沿用资料原句，不增加问句。"
                    qwriter,qprovider=None,""
                    if ai:
                        qwriter,qprovider=text_writer,writer_name
                    elif local and local_writer.question_ready():
                        qwriter,qprovider=local_writer.write_question,local_writer.PROVIDER+" · 读者提问微调版"
                    elif local and local_writer.lines_ready():
                        qwriter,qprovider=local_writer.write,local_writer.PROVIDER
                    draft,qa=reader_question.apply(material,draft,write=qwriter,provider=qprovider,style=preference,
                                                   anchor=anchor,blocked=reason)
                    trace["reader_question"]=qa
                    if qa["adopted"]:
                        sources["读者提问"]=qa["provider"]
                        draft_cache.update(draft)
                trace["reviewer"] = ("本地规则" if not trace.get("calls") else "指定复核模型" if reviewer
                                     else writer_name if ai else local_writer.PROVIDER)
                trace["draft_calls"] = primary["calls"]
                trace["restored_fields"] = guarded_fields
                if facts_only:
                    trace["material_only"] = True
                    trace.setdefault("manual",[]).append(missing_direction)
                if "line_edit" in prose_audit:
                    actual=draft["poster"].splitlines()
                    compared=dict(title=draft.get("title"),poster=actual[1] if len(actual)==5 else "")
                    audit=prose_audit["line_edit"]
                    audit["retained"]=[k for k,v in accepted_copy.items() if v==compared.get(k)]
                    for key in accepted_copy:
                        if key not in audit["retained"]:
                            audit.setdefault("caption_reasons",{})[key]=(
                                "整稿复核发现与材料不符" if key in guarded_fields else
                                "整稿编排时已换用和本文配套的写法")
                trace.update(prose_audit)
                if primary["failed"]:
                    trace["interrupted"] = True
                review_trace.update(trace)
            if chosen=='stage' and not (draw or photo or previous or insertions or 'copy' in data):
                figure=visual.lighting_figure(f,draft['body'])
                if figure:
                    insertions.append(figure)
            return draft
        provider='人工改稿' if 'copy' in data else (writer_name if write_copy else '本地资料稿' if scene_mode else '本地模板')
        if text_only:
            if not guided or draw or photo or previous:
                raise ValueError("文字试读仅支持分步编排的新稿。")
            # Guided prompts are built in writer() from public material, just as for export.
            draft = writer("")
            report = studio.check(f, draft)
            return dict(copy=draft, guidance=review_trace, paragraphSources=sources,
                        provider=provider, theme=chosen, errors=report["errors"],
                        warnings=list(dict.fromkeys(notes + report["warnings"])))
        folder=Path(tmp)/'export'
        try:
            result=studio.generate(f,writer,folder,art=make_art,theme=theme,provider=provider,
                                   insertions=insertions)
        except Exception as exc:
            if insertions and 'copy' in data:
                raise ValueError('改稿后无法安全保留原有配图，请核对图片所在段落。原版本未改变。'+str(exc)[:150]) from exc
            if not draft_cache:
                raise
            problem=str(exc)[:220] if isinstance(exc,ValueError) else type(exc).__name__
            notes.append('已保留草稿，部分输出请核对：'+problem)
            if not art.exists() and not draw and not photo:
                try:
                    visual.make(art,chosen,scene=editorial.desk_drawing(f))
                except Exception:
                    notes.append('本地主视觉绘制失败，已保留文字。')
            if not art.exists():
                painted=False
                notes.append('未取得主视觉，未自动重试绘图。')
            result=drafts.recover(folder,f,draft_cache,art if art.exists() else None,theme,notes,provider)
        if result.get("art_error"):
            painted=False
        if sources:
            result["paragraph_sources"]=sources
        if review_trace:
            where = insertions[0]["after"] if insertions else ""
            result["guidance"] = guided_proof.finish(folder, f, review_trace, where)
            notes.extend(review_trace["issues"] + review_trace["manual"])
        return publish(folder,event,chosen,f,provider,painted,result,notes,theme,store=store)


def publish(folder,event,chosen,f,provider,painted,result,notes,theme,parent=None,*,store=None):
    result['provider']=provider
    result['warnings']=list(dict.fromkeys(notes+result['warnings']))
    hero=folder/'素材'/'主视觉.png'
    for key,title in visual.STOCK.items():
        stock=visual.LIBRARY/(key+'.png')
        if hero.is_file() and stock.is_file() and hero.stat().st_size==stock.stat().st_size and hero.read_bytes()==stock.read_bytes():
            result["art_source"]="项目插画库 · "+title+"（预先生成）"
            break
    (folder/'审核.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    if hero.is_file():
        shutil.copyfile(hero,folder/'hero.png')
    available=[k for k,path in DOWNLOADS.items() if (folder/path).is_file()]
    if (folder/'秀米文字稿.docx').is_file():
        available.append('word')
    draft=json.loads((folder/'稿件.json').read_text(encoding='utf8'))
    if "reader" in theme:
        theme = dict(theme,reader=publication.stripped(theme["reader"]))
    info=dict(id=event,available=available,painted=painted and 'hero' in available,
              theme=chosen,palette=theme,facts=f,copy=draft,provider=provider,
              warnings=result['warnings'],parent=parent)
    if result.get('guidance'):
        info['guidance'] = result['guidance']
    if result.get('paragraph_sources'):
        info['paragraphSources']=result['paragraph_sources']
    if result.get('art_source'):
        info['artSource']=result['art_source']
    if not painted:
        approved=guided_draft.public_material(f)
        if (editorial.desk_scene(approved) or visual.scene_art.match(approved)
                or visual.revisit(approved) or visual.film_roll(approved)):
            info['artPrompt']=painting.prompt(approved, '')
    if (folder/'版式.json').is_file():
        plan=studio.read(folder/'版式.json')
        info['anchors']=gallery.outgoing(plan)
        info['gallery']=gallery.existing(plan)
        info['inlineCount']=len(info['gallery'])
        info['frontloaded']=bool(plan.get('frontloaded'))
        info['decoration']=plan.get('decoration')
        if "reader" in plan:
            info["palette"]["reader"] = plan["reader"]
            info["submission"] = result.get("submission", {})
            info["readingGuide"] = publication.guidance(plan["layout"], plan["reader"])
            info["bands"] = any(b.get("band") for b in plan["blocks"])
    (folder/'project.json').write_text(json.dumps(info,ensure_ascii=False),encoding='utf8')
    folder.rename((OUT if store is None else store)/event)
    return info


def reflow(data, *, store=None):
    """Only reuse local artifacts. Never dispatch to create(), ask() or painting.generate()."""
    source=data.get('id','')
    if not isinstance(source,str) or not re.fullmatch('[0-9a-f]{32}',source):
        raise ValueError('请选择有效的本地版本')
    store=OUT if store is None else store
    original=store/source
    event=uuid.uuid4().hex
    try:
        old=studio.read(original/'project.json')
        audit=studio.read(original/'审核.json')
        facts=old['facts']
        if old['id']!=source or studio.checksum(old['copy'])!=audit['response_hash']:
            raise ValueError('稿件和本地记录不一致，未调用模型')
        chosen=data.get('theme','keep')
        if chosen!='keep' and chosen not in visual.THEMES:
            raise ValueError('请使用列表中的配色')
        keep=chosen=='keep'
        if keep:
            chosen=old['theme']
        ink,accent,paper,*_=visual.THEMES[chosen]
        theme=dict(ink=ink,accent=accent,paper=paper,divider='ginkgo' if chosen=='garden' else 'line')
        if keep and old.get('palette'):
            theme=dict(old['palette'])
        requested=data.get('layout','keep')
        if requested=='keep':
            requested=old.get('palette',{}).get('layout','classic')
        theme['layout']=choose_layout(requested,facts)
        if data.get('layout','keep') != 'keep':
            theme.pop('emphasis',None)  # Honour an explicit switch to a different article layout.
        selected=data.get('decoration','keep')
        if selected=='keep':
            default='auto' if data.get('layout') in ('invite','story','auto') else 'original'
            selected=old.get('palette',{}).get('decoration',default)
        theme['decoration']=decoration.validate(selected)
        notes=[w for w in old.get('warnings',[]) if '待确认' in w or '本地资料稿' in w]
        with tempfile.TemporaryDirectory(dir=store) as tmp:
            folder=Path(tmp)/'export'
            image=None
            if data.get('image'):
                image=Path(tmp)/'replacement.png'
                visual.make(image,chosen,io.BytesIO(base64.b64decode(data['image'],validate=True)))
            article_only=data.get('articleOnly') is True
            plan=studio.read(original/'版式.json')
            if studio.checksum(plan)!=audit.get('layout',{}).get('hash'):
                raise ValueError('原稿版式与审核记录不一致，未调用模型')
            if "reader" in data:
                if data["reader"] is None:
                    theme.pop("reader", None)
                else:
                    theme["reader"] = publication.resolve(data["reader"])
            elif "reader" in plan:
                theme["reader"] = publication.recover_profile(original,plan)
            if data.get("layout") == "auto" and theme.get("reader"):
                theme["layout"] = choose_layout("mobile",facts)
            insertions=gallery.restore(original,plan,data.get('editPhotos'))
            insertions.extend(gallery.additions(data.get('gallery'),plan,tmp))
            if not audit.get('request_hash'):
                # v2.1 studio projects have no request hash, but do have three independent hashes.
                draft=studio.read(original/'稿件.json')
                if (studio.checksum(facts)!=audit['facts_hash'] or
                    studio.checksum(draft)!=audit['response_hash'] or
                    studio.checksum(plan)!=audit['layout']['hash']):
                    raise ValueError('旧版资料或版式校验失败，未调用模型')
                if image is None and 'hero' in plan['assets']:
                    image=original/'素材'/'主视觉.png'
                    if studio.hashlib.sha256(image.read_bytes()).hexdigest()!=plan['assets']['hero']['sha256']:
                        raise ValueError('原图已改变，请重新选择本地图片')
                notes.append('旧版稿件未保存请求校验值，已核对资料、稿件与版式。')
                result=studio.package(facts,draft,studio.request(facts),folder,art=image,
                                      theme=theme,posters=bool(image) and not article_only,insertions=insertions)
            else:
                result=studio.generate(facts,write=None,out=folder,reuse_from=original,
                                       theme=theme,art=image,posters=False if article_only else None,
                                       insertions=insertions)
            if not result['layout']['art'] and not article_only:
                notes.append('原稿没有主视觉，已重排推文。选择本地图片后可补生成海报和封面。')
            if audit.get('paragraph_sources') and result['response_hash']==audit['response_hash']:
                result['paragraph_sources']=audit['paragraph_sources']
            if audit.get('guidance'):
                trace = dict(schema=guidance.SCHEMA, stages=[], calls=0, draft_calls=0, reflow=True,
                             article_only=article_only, manual=audit['guidance'].get('manual', []))
                result['guidance'] = guided_proof.finish(folder, facts, trace)
                notes.extend(trace["issues"] + trace["manual"])
            return publish(folder,event,chosen,facts,'原稿重排',old.get('painted',False)
                           and not data.get('image'),result,notes,theme,source,store=store)
    except (KeyError,FileNotFoundError,json.JSONDecodeError) as exc:
        raise ValueError('本地稿件或校验文件不完整，请选择其他版本。未调用模型。') from exc


class Handler(BaseHTTPRequestHandler):
    def send(self,data,mime='application/json',status=200):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def valid(self):
        return self.headers.get('Host')=='127.0.0.1:'+str(self.server.server_port)

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        path=self.path.split('?')[0]
        if path in ['/themes/'+k+'.png' for k in visual.THEMES]:
            return self.send((ROOT/path[1:]).read_bytes(),'image/png')
        if path=='/projects':
            items=[]
            for project in sorted(OUT.glob('*/project.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:40]:
                if not re.fullmatch('[0-9a-f]{32}',project.parent.name):
                    continue
                try:
                    from datetime import datetime
                    entry=json.loads(project.read_text(encoding='utf8'))
                    if entry['id']==project.parent.name:
                        items.append(dict(entry,time=datetime.fromtimestamp(project.stat().st_mtime).strftime('%Y-%m-%d %H:%M')))
                except (ValueError,KeyError,OSError):
                    continue
            return self.send(items)
        if path=='/status':
            return self.send(dict(version='2.2',layoutProof=True,chapterArt=True,guidance=True,sampleVoice=True,
                                  editor="sqtp.editor.v1",
                                  ai=TEXT_API is not None or bailian.enabled(),paint=bailian.enabled(),
                                  textProvider="compatible" if TEXT_API else "bailian" if bailian.enabled() else "offline",
                                  illustrations={k:v["label"] for k,v in visual.scene_art.SCENES.items()},
                                  workshopLora=local_writer.workshop_ready(),
                                  lineEditing=local_writer.lines_ready(),
                                  questionAdapter=local_writer.question_ready(),
                                  localWriter=local_writer.PROVIDER if local_writer.available() else ''))
        if path == '/formats':
            return self.send(publication.catalog())
        if path.startswith('/reading/'):
            from .copy_compare import served
            route = re.fullmatch(r'/reading/(normal|blind)/([a-f0-9,]{65,131})',path)
            if not route:
                return self.send_error(404)
            try:
                page = served(OUT, route[2].split(','), blind=route[1]=='blind')
            except (ValueError, KeyError, OSError, TypeError, AttributeError):
                return self.send("未能读取对照稿。请确认是两至四份同一场活动的不同文案，文件完整并且通过检查。".encode(),
                                 "text/plain; charset=utf-8", 422)
            return self.send(page.encode(),"text/html; charset=utf-8")
        if path.startswith('/compare/'):
            from .mobile import served_collection
            try:
                book = served_collection(OUT, path[len('/compare/'):].split(','))
            except (ValueError, KeyError, OSError, TypeError):
                return self.send("未能读取对照稿。请确认选择了 1 至 8 个完整的手机试读版本，图片合计小于 47 MB。".encode(),
                                 "text/plain; charset=utf-8", 422)
            return self.send(book.encode(), 'text/html; charset=utf-8')
        if path in ('/reader_editor.js','/reader_editor.css'):
            mime='text/javascript' if path.endswith('js') else 'text/css'
            return self.send((ROOT/'model'/path[1:]).read_bytes(),mime+'; charset=utf-8')
        if path=='/reader':
            return self.send(blank_page().encode('utf-8'),'text/html; charset=utf-8')
        if path=='/':
            path='/center.html'
        if path in ('/center.html','/index.html','/workflow.js','/center.js','/center.css','/voice.js','/source.js','/editor.js'):
            return self.send((ROOT/path[1:]).read_bytes(),{'.js':'text/javascript','.css':'text/css'}.get(Path(path).suffix,'text/html')+'; charset=utf-8')
        match=re.fullmatch('/out/([0-9a-f]{32})/([a-z]+|inline[0-9]{2,4})',path)
        if not match:
            return self.send_error(404)
        event,kind=match.groups()
        folder=OUT/event
        if not (folder/'project.json').exists():
            return self.send_error(404)
        if kind=='portable':
            from .portable import bundle
            if folder.is_symlink() or folder.resolve().parent!=OUT.resolve():
                return self.send_error(404)
            try:
                book=bundle([("",folder)])
            except (ValueError, KeyError, OSError, TypeError, AttributeError):
                return self.send("请确认本稿有手机试读、文稿和插图完整，再另存试读页。".encode(),
                                 "text/plain; charset=utf-8",422)
            return self.send(book.encode(),"text/html; charset=utf-8")
        if kind.startswith('inline'):
            # Use a fixed generated name and never resolve a path supplied by the UI.
            for suffix,mime in [('jpg','image/jpeg'),('png','image/png')]:
                photo=folder/'素材'/('正文图-'+kind[6:]+'.'+suffix)
                if photo.is_file() and photo.resolve().is_relative_to(folder.resolve()):
                    return self.send(photo.read_bytes(),mime)
            return self.send_error(404)
        if kind=='zip':
            buf=io.BytesIO()
            with ZipFile(buf,'w',ZIP_DEFLATED) as z:
                for file in folder.rglob('*'):
                    if file.is_file() and file.name not in ('hero.png','project.json'):
                        z.write(file,file.relative_to(folder))
            return self.send(buf.getvalue(),'application/zip')
        if kind not in DOWNLOADS:
            return self.send_error(404)
        file=folder/DOWNLOADS[kind]
        if kind=='word' and not file.is_file():
            file=folder/'秀米文字稿.docx'
        if not file.is_file():
            return self.send_error(404)
        if kind == 'phone':
            # Permit explicit export to the same loopback server only for served copies.
            page = file.read_bytes().replace(b"connect-src 'none'", b"connect-src 'self'", 1)
            return self.send(page,'text/html; charset=utf-8')
        if kind in ('word', 'lite', 'other'):
            return self.send(file.read_bytes(), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
        return self.send(file.read_bytes(),
            {'article':'text/html; charset=utf-8','proof':'text/html; charset=utf-8',
             'format':'application/json','submission':'application/json','report':'application/json','md':'text/plain; charset=utf-8'}.get(kind,'image/png'))

    def do_POST(self):
        if not self.valid() or self.headers.get('Origin')!='http://'+self.headers.get('Host'):
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=16000000:
                raise ValueError('文件过大，请压缩后重试')
            raw=self.rfile.read(size)
            if self.path in ['/read/'+k for k in ('txt','md','pdf','docx')]:
                with tempfile.TemporaryDirectory() as tmp:
                    path=Path(tmp)/('source.'+self.path.split('/')[-1])
                    path.write_bytes(raw)
                    return self.send(dict(text='\n'.join(materials.pages(path))))
            data=text_api.loads(raw)
            if not isinstance(data,dict):
                raise ValueError("请求体须为 JSON 对象。")
            if {"key","apiKey","api_key","baseUrl","base_url","endpoint","model"} & data.keys():
                raise ValueError("写作服务只允许在启动时配置，请勿在请求体中传入地址、模型或密钥。")
            for flag in ("ai","paint","guided","localWriter","readerQuestion","lineEditing","workshopLora"):
                if flag in data and type(data[flag]) is not bool:
                    raise ValueError(flag+" 须为布尔值。")
            if self.path=='/illustration':
                return self.send(illustration(data))
            if self.path=='/voice':
                return self.send(voice.inspect(data))
            if self.path=='/extract':
                if not isinstance(data.get("text"),str):
                    raise ValueError("请在 text 中提供活动资料。")
                return self.send(extract(data['text'],data.get('ai',False),with_proof=True))
            if self.path=='/reflow':
                return self.send(reflow(data))
            if self.path in ('/editor/preview', '/editor/export'):
                from .editor import run
                return self.send(run(data, create=create,
                                     export_store=OUT if self.path.endswith('/export') else None))
            if self.path=='/generate':
                if not isinstance(data.get("facts"),dict):
                    raise ValueError("请先提取活动资料，并提供 facts。")
                if not all(isinstance(data["facts"].get(k,""),str) for k in (*FIELDS,"mode",*editorial.EXTRA)):
                    raise ValueError("活动资料的文字字段须为字符串。")
                for k in ("style","layout","theme","lineStrategy","decoration","direction","image","previous"):
                    if k in data and not isinstance(data[k],str):
                        raise ValueError(k+" 须为文本。")
                for k in ("credits","copy"):
                    if k in data and not isinstance(data[k],dict):
                        raise ValueError(k+" 须为 JSON 对象。")
                return self.send(create(data))
            self.send_error(404)
        except ValueError as e:
            self.send(dict(error=str(e)[:450]),status=422)
        except Exception as e:
            print(type(e).__name__)
            self.send(dict(error='处理失败，请检查文件格式及 Node、sharp 依赖。'),status=500)

if __name__=='__main__':
    import argparse
    args=argparse.ArgumentParser(description='校宣智编 · 本机创作中心')
    args.add_argument('--offline',action='store_true',help='禁用写作和绘图 API，无需输入密钥')
    args.add_argument('--no-open',action='store_true',help='只启动服务，不打开窗口')
    args.add_argument('--book',type=Path,help='打开独立样稿库，用原稿另存 Word，禁用云端接口')
    flags=args.parse_args()
    start_path = ''
    if flags.book:
        OUT = flags.book.resolve()
        try:
            ids=studio.read(OUT/'试读顺序.json')
            if (not isinstance(ids,list) or not 1 <= len(ids) <= 8 or
                    not all(isinstance(k,str) and re.fullmatch('[0-9a-f]{32}',k)
                            and (OUT/k/'project.json').is_file() for k in ids)):
                raise ValueError()
        except (OSError, ValueError):
            args.error("请指定包含试读顺序和本地版本的样稿目录。")
        flags.offline=True
        start_path='compare/'+','.join(ids)
    class LocalServer(ThreadingHTTPServer):
        allow_reuse_address=False
    for port in (range(8826,8840) if flags.book else range(8776,8790)):
        try:
            http=LocalServer(('127.0.0.1',port),Handler)
            break
        except OSError:
            continue
    else:
        raise SystemExit('本机端口已占用，请关闭旧工作台。')
    try:
        configure_writers(flags.offline)
    except ValueError as exc:
        args.error(str(exc))
    url=f'http://127.0.0.1:{port}/'+start_path
    print('校宣智编 2.2',url,'关闭窗口停止服务')
    if not flags.no_open:
        webbrowser.open(url)
    http.serve_forever()
