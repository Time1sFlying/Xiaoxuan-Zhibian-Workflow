"""Reproduce the studio's all-default preview locally. No saved studio history or API calls."""

import argparse
import base64
import hashlib
import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from . import center, editorial, materials, painting


def measure(info, folder):
    draft = info['copy']
    facts = info['facts']
    report = json.loads((folder/'审核.json').read_text(encoding='utf8'))
    return {
        '来源': info['provider'],
        '文案校验值': report.get('response_hash'),
        '正文字符数（含 Markdown）': len(draft['body']),
        '摘要完整收句': draft['summary'].endswith(('。','！','？','”')),
        '必填内容逐字保留': {
            key: facts[key] in draft['body'] for key in ('name','date','place','signup')
        },
        '配色': info['theme'],
        '版式': info['palette']['layout'],
        '插画': editorial.desk_drawing(facts) if info['theme']=='desk' and not info.get('parent') else None,
        '输出': info['available'],
        '核对项': report['warnings'],
    }


def run(plan, out, *, picture=None):
    """Simulate only the UI's draft checkbox. Never approve, publish or write to existing projects."""
    plan, out = Path(plan), Path(out)
    if plan.suffix.lower() not in ('.docx','.pdf','.md','.txt'):
        raise ValueError('请提供 Word、文本 PDF、Markdown 或 TXT 策划案')
    if out.exists():
        raise ValueError('试跑目录已存在，请换一个新目录')
    source = '\n'.join(materials.pages(plan))
    fields = center.extract(source, False)
    if not fields.get('name'):
        raise ValueError('无法唯一确定活动名，请检查标题或重名字段')
    form = {key:fields[key].strip() for key in (*center.FIELDS, *editorial.EXTRA)}
    form.update(mode='预告', confirmed=True, credit_check=fields['credit_check'])
    record = {
        '说明': '模拟勾选资料核对，仅用于离线测试。没有人工改稿、确认发布或调用付费模型。',
        '文件 SHA256': hashlib.sha256(plan.read_bytes()).hexdigest(),
        '运行时间': datetime.now().astimezone().isoformat(timespec='seconds'),
        '提取提醒': fields['checks'],
    }
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        target = Path(tmp)/'trial'
        target.mkdir()
        with tempfile.TemporaryDirectory(dir=tmp) as sandbox:
            store = Path(sandbox)
            generated = center.create(dict(facts=form, ai=False, paint=False, theme='auto',
                                           decoration='auto', layout='auto', image='', style=''), store=store)
            folder = store/generated['id']
            record['默认生成'] = measure(generated, folder)
            # Do not copy the private project file, which includes the full activity logistics.
            skip = shutil.ignore_patterns('project.json')
            shutil.copytree(folder, target/'默认生成', ignore=skip)
            if editorial.desk_scene(form):
                prompt = painting.prompt(form, '')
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
    parser = argparse.ArgumentParser(description='本地模拟创作中心的默认预告，仅供测试')
    parser.add_argument('plan', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--picture', type=Path, help='额外生成同一份文案的换图对照，不改变默认稿')
    args = parser.parse_args()
    path = args.out or center.ROOT/'private'/'试跑'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    try:
        result = run(args.plan, path, picture=args.picture)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print('仅供试排', path.resolve())
    for warning in result['默认生成']['核对项']:
        print('-', warning)


if __name__=='__main__':
    main()
