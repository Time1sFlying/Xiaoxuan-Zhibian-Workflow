"""Normalize editable drafts and recover individual outputs without paid retries."""
import json
import re
from html import escape
from pathlib import Path
from . import editorial, poster, review, studio

def line(s):
    if not isinstance(s, str):
        return ''
    return ' '.join(s.split()).replace('**','').replace('<','〈').replace('>','〉').replace('](',']（').lstrip('# ').strip()

def local_body(f):
    """Keep the supplied facts and avoid inventing a hook when no writer is enabled."""
    if editorial.workshop(f):
        return editorial.compose(f)['body']
    body = f['detail'].strip()
    if f['name'] not in body:
        body = '**' + f['name'] + '**\n\n' + body
    if not re.search(r'^##\s', body, re.M):
        rows = body.splitlines()
        first = next((i for i,s in enumerate(rows) if re.match(r'^\s*1[.、．)]',s)), None)
        if first is not None and first > 0:
            rows.insert(first, '\n## 活动流程\n')
            body = '\n'.join(rows)
    return body


def excerpt(body, name):
    """Leave Markdown, labels and the repeated title out of the generated summary."""
    paragraphs = []
    for row in body.splitlines():
        text = row.strip().replace('**','')
        if (not text or text == name or text == editorial.ARCHIVE or text.startswith(('#', '---'))
                or re.match(r'^(时间|地点|报名|对象|报名截止)[：:\s]',text)):
            continue
        paragraphs.append(line(re.sub(r'^[-*>]\s+', '', text)))
    text = ' '.join(paragraphs) or name
    return text if len(text) <= 85 else editorial.short_sentence(text, 85) or name


def normalize(f, raw, notes):
    body = raw.get('body')
    if isinstance(body,list):
        body='\n\n'.join(x for x in body if isinstance(x,str))
    if not isinstance(body,str) or not body.strip():
        notes.append('正文为空，已使用活动资料，请补写。')
        body=local_body(f)
    clean=[]
    for row in body.splitlines():
        row=row.strip()
        if re.match(r'^(审核意见|内部备注|模型提示|系统提示)[：:]|^(文案|编辑|审核|摄影|排版|责任编辑)[丨|：:]',row):
            notes.append('已从正文移除内部备注或重复署名，请核对尾标。')
            continue
        if re.match(r'^(```|~~~|\|?\s*:?-{2,}:?\s*\|)',row):
            continue
        row=re.sub(r'^#{1,6}\s+', '## ',row)
        row=re.sub(r'!\[.*?\]\([^)]*\)', '',row)
        row=re.sub(r'\[([^\]]+)\]\(([^)]*)\)', r'\1（\2）',row)
        row=row.replace('<','〈').strip('|')
        if row.count('**')%2:
            row=row.replace('**','')
        clean.append(row)
    body='\n'.join(clean).strip()
    if f['name'] not in body:
        body+='\n\n'+f['name']
    if f.get('past_event') and editorial.ARCHIVE not in body:
        body='**'+editorial.ARCHIVE+'**\n\n'+body
    missing = [(label,f[key]) for key,label in [('audience','对象'),('date','时间'),('place','地点'),
                                               ('deadline','报名截止'),('signup','报名')]
               if key in f and f[key] not in body]
    if len(missing) >= 2 and not re.search(r'^## (活动信息|活动安排|报名须知)\s*$',body,re.M):
        body+='\n\n## 活动信息'
    for label, value in missing:
        body+='\n\n**'+label+'**　'+value
    lines=raw.get('poster','')
    lines=lines if isinstance(lines,list) else lines.splitlines() if isinstance(lines,str) else []
    lines=[line(s) for s in lines if line(s)]
    tagline=next((s for s in lines if s not in (f['name'],f['date'],f['place'],f.get('signup'),f['account'])), '校园'+f['mode'])
    action=f.get('signup') or (lines[4] if len(lines)==5 else f['account'])
    banner='\n'.join([f['name'],tagline,f['date'],f['place'],action])
    if raw.get('poster')!=banner:
        notes.append('已按活动资料重排海报，请核对短句和参与方式。')
    options=raw.get('title_options',[])
    return dict(title=line(raw.get('title')) or f['mode']+'｜'+f['name'],
                summary=line(raw.get('summary')) or excerpt(body, f['name']),body=body,
                poster=banner,title_options=[line(t) for t in options if line(t)][:2] if isinstance(options,list) else [])

def recover(folder, f, draft, art, theme, notes, provider):
    """Keep the original copy even when a renderer or its dependencies fail."""
    folder.mkdir(exist_ok=True)
    report=review.check(f,draft)
    notes.extend(report.pop('errors',[]))
    report.update(state='待人工审核',provider=provider,errors=[])
    source='# '+draft['title']+'\n\n'+draft['body']+'\n\n---\n\n'+f['account']+'\n'+'\n'.join(k+'丨'+v for k,v in f['credits'].items())
    def save(name,text):
        (folder/name).write_text(text,encoding='utf8')
    save('稿件.json',json.dumps(draft,ensure_ascii=False,indent=2))
    save('海报文案.txt',draft['poster'])
    save('标题摘要.txt',draft['title']+'\n'+draft['summary'])
    save('秀米正文.md',source)
    save('图文预览.html','<meta charset=utf-8><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+escape(source)+'</pre>')
    try:
        plan=studio.export_layout(folder,f,draft,source,theme,art)
    except Exception as exc:
        notes.append('标准图文排版未完成，已保留文字稿，请核对。'+type(exc).__name__)
        for file in folder.glob('*.docx'):
            file.unlink()
    else:
        try:
            word=folder/('秀米带图稿.docx' if 'hero' in plan['assets'] else '秀米文字稿.docx')
            light=folder/studio.LIGHT_WORD
            other=folder/studio.OTHER_WORD
            studio.write_preview(word,folder/'Word导入预览.html',plan=plan,
                                 light=light if light.is_file() and light.stat().st_size<=studio.MAX_COMPANION_BYTES else None,
                                 other=other if other.is_file() and plan.get('decoration') else None)
        except (ValueError, OSError):
            notes.append('预览未生成，已保留原稿。')
    if art:
        try:
            poster.render(f,draft,art,folder/'海报与封面',theme,True,warnings=notes)
        except Exception as exc:
            notes.append('部分海报或封面未导出，请检查 ZIP 内的可编辑文件。'+type(exc).__name__)
    return report
