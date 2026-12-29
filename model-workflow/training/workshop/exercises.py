"""Split validation without importing the offline training runtime."""

ABSTAIN='{"question":""}'


def verify(rows,*,question_task=False):
    """One reserved no-op may recur. Duplicate inputs, names or real answers may not."""
    seen=set()
    names=set()
    prompts=set()
    for r in rows:
        reply=r["answer"]
        if (r["name"] in names or r["prompt"] in prompts or reply in seen
                or not r["name"] or not r["prompt"] or not reply):
            raise ValueError("发现重复或空白练习，请重新分组")
        names.add(r["name"])
        prompts.add(r["prompt"])
        if not (question_task and reply==ABSTAIN):
            seen.add(reply)
    if not seen:
        raise ValueError("没有可用于训练的正例")
