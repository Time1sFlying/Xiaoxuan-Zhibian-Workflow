"""Select small illustrations from confirmed activity fields. Never rasterize article text."""

import base64
import hashlib
import re
from subprocess import TimeoutExpired

from .editorial import desk_scene, paper_exchange
from .visual import LIBRARY

CHOICES = ("auto", "scene", "slim", "original")
LABELS = {"scene": "插画分隔", "slim": "细线分隔"}
SUBJECTS = {
    "moon": ("星月", r"观星|天文|星空|望远镜|观月|赏月|月面|星轨|月食|日食"),
    "film": ("相机", r"摄影|老照片|旧照片|相册|影展|胶片|冲印|暗房|相机|摄影展|影像采集|底片"),
    "paper": ("纸笔", r"画展|画社|插画|绘画|写生|速写|美术|美展|手帐|读书|诗社|文学社|征文|绘本|手账"),
}
ALTERNATE = {"scene": "slim", "slim": "scene"}


def validate(value):
    if value not in CHOICES:
        raise ValueError("请选择已有的分节样式")
    return value


def select(value, facts, plan):
    """Prefer unadorned formal notices and avoid imposing an off-topic motif."""
    validate(value)
    count = sum(b["type"] == "section" for b in plan["blocks"])
    if value == "original" or not count or count > 8:
        return None
    subject = next((key for field in ("name", "account")
                    for key, (_, pattern) in SUBJECTS.items()
                    if re.search(pattern, facts.get(field, ""))), None)
    if plan["layout"] == "story" and paper_exchange(facts):
        reference = LIBRARY / "folio.png"
        hero = plan.get("assets",{}).get("hero",{}).get("sha256")
        if hero and reference.is_file() and hero == hashlib.sha256(reference.read_bytes()).hexdigest():
            subject = "trail"
    if not subject and desk_scene(facts):
        subject = "paper"
    if value == "auto":
        if not subject or plan["layout"] in ("campus", "classic") or facts["mode"] == "通知":
            return None
        pictures = sum(b["type"] == "image" for b in plan["blocks"])
        compact = count > 3 or pictures >= 3 or plan["layout"] in ("brief", "invite")
        value = "slim" if compact else "scene"
    # A pencil and paper are a neutral editorial motif when explicitly requested.
    subject = subject or "paper"
    # The bridge belongs to the directions, even after moving the whole section.
    stages = list(range(min(count, 3)))
    if subject == "moon" and count <= 3:
        info = set()
        current = -1
        for block in plan["blocks"]:
            if block["type"] == "section":
                current += 1
            elif block["type"] == "fact" and current >= 0:
                info.add(current)
        if len(info) == 1:
            stages = list(range(count - 1))
            stages.insert(info.pop(), 2)
    name = "纸路" if subject == "trail" else SUBJECTS[subject][0]
    return dict(subject=subject, name=name, style=value, stages=stages)


def paint(selection, palette, draw):
    """Return a whole set or nothing. A failed render must not leave partial marks."""
    ink, accent = palette["ink"], palette["accent"]
    prefix = f'{selection["subject"]}-{selection["style"]}-'
    rendered = {"divider": draw(ink, accent, prefix + "end")}
    if not rendered["divider"]:
        return {}
    for i, stage in enumerate(selection["stages"]):
        data = draw(ink, accent, prefix + str(stage if selection["style"] == "scene" else i))
        if not data:
            return {}
        rendered[f"chapter{i+1}"] = data
    return rendered


def with_marks(pictures, marks):
    images = dict(pictures)
    for key, data in marks.items():
        if key != "divider":
            images[key] = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
    return images


def apply(value, facts, plan, draw, notices=None):
    """Only attach a complete motif, or keep the original separators on failure."""
    selected = select(value, facts, plan)
    marks = {}
    try:
        if selected:
            marks = paint(selected, plan["palette"], draw)
        if marks:
            plan["decoration"] = selected
        else:
            ink, accent = plan["palette"]["ink"], plan["palette"]["accent"]
            marks["divider"] = draw(ink, accent, plan["divider"])
            if plan["layout"] not in ("classic", "campus") and any(
                b["type"] == "section" for b in plan["blocks"]
            ):
                marks["chapter"] = draw(ink, accent, plan["layout"])
            marks = {key: data for key, data in marks.items() if data}
    except (ValueError, OSError, TimeoutExpired) as exc:
        if notices is not None:
            notices.append(f"分节图绘制失败，已改用普通分隔线（{type(exc).__name__}）")
        return {}
    for key, data in marks.items():
        name = "分隔图" if key == "divider" else "章节图" + key[len("chapter"):]
        plan["assets"][key] = dict(
            sha256=hashlib.sha256(data).hexdigest(), mime="image/png",
            bytes=len(data), path=f"素材/{name}.png",
        )
    pieces = []
    for block in plan["blocks"]:
        if block["type"] == "rule" and "divider" in marks:
            block["asset"] = "divider"
        if block["type"] == "section" and block["section"] <= 8:
            key = "chapter" if "chapter" in marks else f'chapter{1 + (block["section"]-1) % 3}'
            if key in marks:
                pieces.append(dict(type="ornament", asset=key, alt="章节分隔"))
        pieces.append(block)
    for i, block in enumerate(pieces, 1):
        block["id"] = f"b{i:02}"
    plan["blocks"] = pieces
    return marks
