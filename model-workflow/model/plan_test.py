"""Reproduce the studio's all-default preview locally. No saved studio history or API calls."""

import argparse
import base64
import hashlib
import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from . import center, editorial, materials, publication, style, voice
from .layout import LAYOUTS


def measure(info, folder):
    draft = info['copy']
    facts = info['facts']
    report = json.loads((folder/'审核.json').read_text(encoding='utf8'))
    return {
        '来源': info['provider'],
        '段落来源': report.get('paragraph_sources', {}),
        '配图来源': report.get('art_source',''),
        '文案校验值': report.get('response_hash'),
        '正文字符数（含 Markdown）': len(draft['body']),
        '摘要完整收句': draft['summary'].endswith(('。','！','？','”')),
        '必填内容逐字保留': {
            key: bool(facts.get(key)) and facts[key] in draft['body']
            for key in ('name','date','place','signup') if key!='signup' or facts.get('mode')=='预告'
        },
        '配色': info['theme'],
        '版式': info['palette']['layout'],
        '插画': (('纸路与传画' if info.get('inlineCount') else '纸路') if info['theme']=='folio'
               else ('小剧场与灯控台' if info.get('inlineCount') else '小剧场') if info['theme']=='stage'
               else editorial.desk_drawing(facts) if info['theme']=='desk'
               else center.visual.STOCK.get(info['theme']) if info.get('artSource','').startswith("项目插画库")
               else None) if not info.get('parent') else None,
        '正文配图数': info.get('inlineCount', 0),
        '输出': info['available'],
        '核对项': report['warnings'],
    }


def run(plan, out, *, picture=None, local=True, layout='auto', guided=False, reader=None,
        workshop_lora=False, line_edit=False, focus=False, reader_question=False, scene_opening=False,
        mode='预告', voice_card=None, preference=''):
    """Simulate only the UI's draft checkbox. Never approve, publish or write to existing projects."""
    plan, out = Path(plan), Path(out)
    line_edit = bool(line_edit or focus)
    if mode not in style.MODES:
        raise ValueError("稿型需要选择预告、回顾或通知。")
    if mode!='预告' and (reader_question or workshop_lora):
        raise ValueError("读者提问和工作坊权重仅适用于预告。")
    if not isinstance(preference,str):
        raise ValueError("写作要求应为一段文字。")
    if (voice_card is not None or preference.strip()) and not guided:
        raise ValueError("使用旧稿写法或写作要求时请加 --guided。")
    options={}
    if voice_card is not None:
        options["voice"]=voice.validate(voice_card,mode)
    if reader_question and not guided:
        raise ValueError("替读者问一句需要 --guided。")
    if scene_opening and (not guided or workshop_lora or line_edit):
        raise ValueError("选现场原句需 --guided，不能同时逐句试写或使用工作坊权重。")
    if line_edit and (not local or not guided or workshop_lora or not center.local_writer.lines_ready()):
        raise ValueError("逐句试写需要 --guided 和本机 9B，不能与 --rules-only 或 --workshop-lora 同时使用")
    if workshop_lora and (not local or not guided or not center.local_writer.workshop_ready()):
        raise ValueError("工作坊 LoRA 需要 --guided 和本机 9B 权重，不能与 --rules-only 同时使用")
    if plan.suffix.lower() not in ('.docx','.pdf','.md','.txt'):
        raise ValueError('请提供 Word、文本 PDF、Markdown 或 TXT 策划案')
    if out.exists():
        raise ValueError('试跑目录已存在，请换一个新目录')
    source = '\n'.join(materials.pages(plan))
    fields = center.extract(source, False)
    if not fields.get('name'):
        raise ValueError('无法唯一确定活动名，请检查标题或重名字段')
    form = {key:fields[key].strip() for key in (*center.FIELDS, *editorial.EXTRA)}
    form.update(mode=mode, confirmed=True, credit_check=fields['credit_check'],demo=bool(fields.get('demo')))
    record = {
        '说明': '模拟勾选资料核对，仅用于离线测试。没有人工改稿、确认发布或调用付费模型。',
        '文件 SHA256': hashlib.sha256(plan.read_bytes()).hexdigest(),
        '运行时间': datetime.now().astimezone().isoformat(timespec='seconds'),
        '提取提醒': fields['checks'],
        '稿型': mode,
    }
    # A reusable fingerprint belongs in the record, the full instructions and file paths do not.
    if voice_card is not None:
        encoded=json.dumps(voice_card,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
        record['旧稿写法']={'篇数':voice_card['count'],'写法 SHA256':hashlib.sha256(encoded).hexdigest()}
    if preference:
        record['写作要求 SHA256']=hashlib.sha256(preference.encode()).hexdigest()
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        target = Path(tmp)/'trial'
        target.mkdir()
        with tempfile.TemporaryDirectory(dir=tmp) as sandbox:
            store = Path(sandbox)
            generated = center.create(dict(facts=form, ai=False, localWriter=local, guided=guided, paint=False, theme='auto',
                                           readerQuestion=reader_question, workshopLora=workshop_lora,
                                           lineEditing=line_edit, lineStrategy="scene" if scene_opening else "focus" if focus else "joint",
                                           decoration='auto', layout=layout, reader=reader, image='',
                                           style=preference, **options), store=store)
            folder = store/generated['id']
            record['默认生成'] = measure(generated, folder)
            if generated.get('submission'):
                record['投稿核对'] = generated['submission']
            if generated.get('guidance'):
                record['编排复核'] = generated['guidance']
            # Do not copy the private project file, which includes the full activity logistics.
            skip = shutil.ignore_patterns('project.json')
            shutil.copytree(folder, target/'默认生成', ignore=skip)
            if generated.get("artPrompt"):
                prompt = generated["artPrompt"]
                (target/'画面提示词.txt').write_text(prompt, encoding='utf8')
            if picture is not None:
                pic = Path(picture)
                if pic.stat().st_size > 10_000_000:
                    raise ValueError('对照图不能超过 10 MB')
                raw = pic.read_bytes()
                alt = center.reflow(dict(id=generated['id'], image=base64.b64encode(raw).decode('ascii')), store=store)
                if alt['copy'] != generated['copy']:
                    raise ValueError('对照稿的文案发生变化')
                other = store/alt['id']
                record['换图对照'] = measure(alt, other)
                record['对照图 SHA256'] = hashlib.sha256(raw).hexdigest()
                shutil.copytree(other, target/'换图对照', ignore=skip)
        (target/'试跑记录.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
        target.rename(out)
    return record


def main():
    parser = argparse.ArgumentParser(description='本地模拟创作中心，仅供试排。默认生成预告')
    parser.add_argument('plan', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--mode', choices=style.MODES, default='预告', help='按材料选择稿型，回顾需要实际记录')
    parser.add_argument('--voice', type=Path, help='同稿型的旧稿写法 JSON，需 --guided')
    parser.add_argument('--style', default='', help='本次写作要求，需 --guided，优先于旧稿建议')
    parser.add_argument('--picture', type=Path, help='额外生成同一份文案的换图对照，不改变默认稿')
    parser.add_argument('--guided', action='store_true', help='复用原稿，分开复核推文和海报并回读导出文件')
    parser.add_argument('--rules-only', action='store_true', help='禁用本机千问，复测无模型的资料稿')
    short=parser.add_mutually_exclusive_group()
    parser.add_argument('--reader-question', action='store_true', help='依据公开答复补一句问题，需 --guided。无模型时仅用本地规则')
    short.add_argument('--focus', action='store_true', help='使用本机 9B 试写短稿标题，只开放生硬的句子，海报短句由本地资料生成')
    short.add_argument('--scene-opening', action='store_true', help='先选一句现场细节，用于摘要和文中强调，需 --guided。可配 --rules-only')
    short.add_argument('--line-edit', action='store_true', help='使用本机 9B 试写短稿的标题、海报短句和可改的句子')
    parser.add_argument('--workshop-lora', action='store_true', help='试用本机工作坊微调版。新版根据下句写第一句，旧版保留原三句写法')
    parser.add_argument('--balance', action='store_true', help='额外用离线 Edge 试排，另存自动分行的 Word')
    parser.add_argument('--layout', choices=('auto','mobile',*LAYOUTS), default='auto', help='选择正文版式')
    parser.add_argument('--reader', help='投稿规范，可填 club、lantian、yunfeng 或本地投稿格式 JSON 路径')
    args = parser.parse_args()
    path = args.out or center.ROOT/'private'/'试跑'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    try:
        profile = args.reader
        if profile is not None and profile not in publication.PRESETS:
            profile = publication.resolve(json.loads(Path(profile).read_text(encoding='utf-8-sig')))
        card=None
        if args.voice is not None:
            if args.voice.stat().st_size>64_000:
                raise ValueError("请使用旧稿写法 JSON 文件，不要直接传入旧稿。")
            try:
                card=voice.validate(json.loads(args.voice.read_text(encoding='utf-8-sig')),args.mode)
            except (json.JSONDecodeError,RecursionError,UnicodeDecodeError) as exc:
                raise ValueError("无法读取旧稿写法，请使用创作中心导出的写法 JSON。") from exc
        result = run(args.plan, path, picture=args.picture, local=not args.rules_only,
                     layout=args.layout, guided=args.guided, reader=profile, workshop_lora=args.workshop_lora,
                     line_edit=args.line_edit, focus=args.focus, reader_question=args.reader_question, scene_opening=args.scene_opening,
                     mode=args.mode, voice_card=card, preference=args.style)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print('仅供试排', path.resolve())
    for warning in result['默认生成']['核对项']:
        print('-', warning)
    if args.balance:
        from . import balance_word
        try:
            summary = balance_word.run(path/'默认生成', path/'自动分行')
        except (ValueError, OSError) as exc:
            parser.error('原始导出已保留。'+str(exc))
        for r in summary:
            print(r["file"], '调整',len(r['changed']),'段，剩余提示',sum(len(w['issues']) for w in r["after"]))


if __name__=='__main__':
    main()
