"""Build optional instruction examples from a separately approved event ledger.

Never treat a fetched post or a recorded demo as a (brief, final) pair.
"""

import argparse
import json
from pathlib import Path

from .collect import digest
from .corpus import dump, load_docs
from .review import COPY_FIELDS, check
from .studio import prompt, request
from .style import key


def pairs(records, account):
    eligible = []
    excluded = []
    seen = set()
    events = set()
    for i, row in enumerate(records, 1):
        f = row.get("facts", {})
        final = row.get("final", {})
        reason = ""
        if (
            row.get("training_allowed") is not True
            or row.get("approved") is not True
            or row.get("deidentified") is not True
        ):
            reason = "需明确授权、脱敏和审核通过"
        elif f.get("demo") is not False or f.get("account") != account:
            reason = "非本组织的已核实真实活动"
        elif not row.get("source_id") or not f.get("event_id"):
            reason = "缺少来源编号或活动编号"
        else:
            try:
                errors = check(f, final)["errors"]
                if errors:
                    reason = "未通过事实检查"
            except (ValueError, TypeError):
                reason = "输入材料不完整"
        if not reason:
            signature = digest(key(final["body"]))
            if signature in seen:
                reason = "重复定稿"
            elif any(x in final["body"] for x in ("待填", "待确认", "待核实")):
                reason = "正文包含未定内容"
        if reason:
            excluded.append({"line": i, "reason": reason})
            continue
        seen.add(signature)
        event = f["event_id"]
        events.add(event)
        target = {k: final[k] for k in COPY_FIELDS}
        if final.get("title_options"):
            target["title_options"] = final["title_options"]
        entry = {
            "messages": [
                {"role": "user", "content": prompt(request(f, stage="rules"))},
                {"role": "assistant", "content": json.dumps(target, ensure_ascii=False)},
            ]
        }
        eligible.append((event, entry))
    groups = sorted(events, key=digest)
    if len(groups) < 2:
        return (
            [],
            [],
            {
                "ready": False,
                "events": len(groups),
                "eligible": len(eligible),
                "excluded": excluded,
                "reason": "至少需要两场不同的获准活动才能划分训练和验证。这只是划分条件，不代表足够微调。",
            },
        )
    held = set(groups[: max(1, round(len(groups) / 5))])
    train = [r for e, r in eligible if e not in held]
    valid = [r for e, r in eligible if e in held]
    return (
        train,
        valid,
        {
            "ready": True,
            "events": len(events),
            "train": len(train),
            "valid": len(valid),
            "train_events": sorted(events - held),
            "valid_events": sorted(held),
            "excluded": excluded,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ledger", type=Path, required=True)
    p.add_argument("--account", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    train, valid, report = pairs(load_docs(args.ledger), args.account)
    args.out.mkdir(parents=True, exist_ok=False)
    dump(args.out / "manifest.json", report)
    if report["ready"]:
        for name, rows in [("train", train), ("valid", valid)]:
            (args.out / (name + ".jsonl")).write_text(
                "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in rows), encoding="utf8"
            )
    print(report.get("reason", "已按活动分组"))
