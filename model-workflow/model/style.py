"""Fit a small title-shape language model and retrieve same-account reference structures.

No token in the fitted model contains words from an original article. References in the
prompt are abstract outlines, so event facts cannot be silently retrieved from an old post.
"""

import math
import re
import statistics
import unicodedata
from collections import Counter, defaultdict

MODES = ("预告", "回顾", "通知")
PUNCT = "!?.,:;|—“”《》()…"
VOCAB = set(PUNCT + "字数英空符$")


def norm(s):
    return unicodedata.normalize("NFKC", s.strip()).replace("丨", "|").replace("、", ",")


def key(s):
    return re.sub(r"[^\u4e00-\u9fff0-9a-z]", "", norm(s).lower())


def shapes(title):
    """Character classes only. Preserve punctuation, length and relative position."""
    out = ""
    for c in norm(title):
        if c in PUNCT:
            out += c
        elif c.isdigit():
            out += "数"
        elif "\u4e00" <= c <= "\u9fff":
            out += "字"
        elif c.isascii() and c.isalpha():
            out += "英"
        elif c.isspace():
            out += "空"
        else:
            out += "符"
    return out + "$"


def fit(titles):
    contexts = defaultdict(Counter)
    seen = set()
    for title in titles:
        if not key(title) or key(title) in seen:
            continue
        seen.add(key(title))
        seq = "^^" + shapes(title)
        for i in range(2, len(seq)):
            for n in (0, 1, 2):
                contexts[seq[i - n : i]][seq[i]] += 1
    return {"version": 1, "n_titles": len(seen), "counts": dict(contexts)}


def bits(model, title, order=2):
    """Interpolated conditional loss in bits/shape token. Lower = more familiar form."""
    seq = "^^" + shapes(title)
    loss = 0.0
    for i in range(2, len(seq)):
        prob = 1 / len(VOCAB)
        for n in range(order + 1):
            counts = model["counts"].get(seq[i - n : i], {})
            mass = 3 if n else len(VOCAB) * 0.1
            prob = (counts.get(seq[i], 0) + mass * prob) / (sum(counts.values()) + mass)
        loss -= math.log2(prob)
    return loss / (len(seq) - 2)


def evaluate(titles):
    # Titles arrive newest first. Keep the first fifth out of the fit, incl. variants.
    uniq = {}
    for t in titles:
        if key(t):
            uniq.setdefault(key(t), t)
    if len(uniq) < 10:
        return {"note": "不足 10 个不同标题，跳过留出比较"}
    n = math.ceil(len(uniq) / 5)
    holdout, train = list(uniq.values())[:n], list(uniq.values())[n:]
    fitted = fit(train)
    return {
        "training_titles": len(train),
        "held_out_titles": len(holdout),
        "unigram_bits": round(statistics.mean(bits(fitted, t, 0) for t in holdout), 4),
        "trigram_bits": round(statistics.mean(bits(fitted, t, 2) for t in holdout), 4),
        "metric": "每个标题形态符号的平均预测损失，越低越好。仅衡量标点和字符排列，不评价文案质量。",
    }


def rank(titles, model):
    # Avoid selecting only very long titles with many predictable repeated Chinese chars.
    center = model.get("median_title", 16)

    def score(t):
        return bits(model, t) + 0.45 * abs(math.log((len(t) + 1) / (center + 1)))

    return sorted(
        ({"title": t, "shape_cost": round(score(t), 4)} for t in titles),
        key=lambda entry: entry["shape_cost"],
    )


def outline(body):
    ps = [s.strip() for s in body.splitlines() if s.strip()]
    if not ps:
        return {}
    return {
        "blocks": len(ps),
        "chars": sum(len(p) for p in ps),
        "median": statistics.median(len(p) for p in ps),
        "short": sum(len(s) <= 20 for s in ps),
        "numbered": sum(
            bool(re.fullmatch(r"(?:0?[1-9]|[一二三四五六七八九])[.、]?", s)) for s in ps
        ),
        "second_person": sum(bool(re.search("[你您]", s)) for s in ps),
        "questions": sum(bool(re.search("[?？]", s)) for s in ps),
    }


def profile(account, titles, docs):
    if any(d["account"] != account for d in docs):
        raise ValueError("不同账号不可合并")
    titles = list({key(t): t for t in titles if key(t)}.values())
    if not titles:
        raise ValueError("没有可用标题")
    model = fit(titles)
    model["median_title"] = statistics.median(map(len, titles))
    rows = [d.get("outline") or outline(d.get("body", "")) for d in docs]
    rows = [r for r in rows if r and r["blocks"] >= 3]
    stats = {
        "account": account,
        "n_titles": len(titles),
        "n_structure": len(rows),
        "median_title": model["median_title"],
        "exclamation": sum("!" in norm(t) for t in titles),
        "question": sum("?" in norm(t) for t in titles),
        "column_prefix": sum("|" in norm(t) for t in titles),
        "direct_address": sum(bool(re.search("[你您]", t)) for t in titles),
    }
    if rows:
        stats.update(
            {
                "median_block": statistics.median(r["median"] for r in rows),
                "short_fraction": round(
                    statistics.median(r["short"] / r["blocks"] for r in rows), 3
                ),
                "numbered_articles": sum(r["numbered"] >= 2 for r in rows),
                "reader_articles": sum(r["second_person"] > 0 for r in rows),
            }
        )
    return {
        "stats": stats,
        "body_style": body_style(docs),
        "model": model,
        "evaluation": evaluate(titles),
    }


def features(s):
    s = key(s)
    return Counter(s[i : i + n] for n in (2, 3) for i in range(len(s) - n + 1))


def retrieve(docs, account, facts, count=3):
    """Character TF-IDF cosine over the selected organization only. Exclude the current event."""
    subset = [
        d
        for d in docs
        if d["account"] == account
        and not (facts.get("event_id") and d.get("event_id") == facts["event_id"])
        and not (key(facts["name"]) and key(facts["name"]) in key(d.get("title", "")))
    ]
    corpus = [features((d.get("title", "") + " ") * 2 + d.get("body", "")) for d in subset]
    freq = Counter(w for row in corpus for w in row)

    def vector(row):
        v = {
            k: (1 + math.log(c)) * (1 + math.log((1 + len(corpus)) / (1 + freq[k])))
            for k, c in row.items()
        }
        length = math.sqrt(sum(n * n for n in v.values())) or 1
        return {w: n / length for w, n in v.items()}

    q = vector(features(facts["name"] + " " + facts["detail"]))
    matches = []
    for d, terms in zip(subset, corpus):
        vec = vector(terms)
        similarity = sum(vec.get(w, 0) * a for w, a in q.items())
        same = d.get("category") == facts["mode"]
        if not same and (similarity < 0.04 or d.get("category") in MODES):
            continue
        info = d.get("outline") or outline(d.get("body", ""))
        if not info:
            continue
        matches.append(
            {
                "id": d["id"],
                "category": d["category"],
                "title_shape": d.get("title_shape") or shapes(d.get("title", ""))[:-1],
                "outline": info,
                "score": round(similarity + 0.25 * same, 5),
            }
        )
    return sorted(matches, key=lambda r: (-r["score"], r["id"]))[:count]


def rhetoric(body):
    """Observe narrative choices without retaining names or phrases from the text."""
    ps = [s.strip() for s in body.splitlines() if s.strip()]
    start = "".join(ps[:3])[:90]
    end = "".join(ps[-4:])[-100:]
    patterns = {
        "开头提问": bool(re.search("[？?]", start)),
        "开头出现时间": bool(re.search(r"近日|昨天|昨日|今天|日前|\d{1,2}[ \t\u3000]*月|[0-9][ \t\u3000]*时", start)),
        "开头直接称呼读者": bool(re.search("你|您|各位|同学们|小伙伴", start)),
        "正文列出时间地点": all(re.search(p, body) for p in ["时间|日期", "地址|地点"]),
        "结尾引导参与": bool(re.search("报名|参与|加入|等你|邀你|邀您|留言|转发|快来|一起来", end)),
        "结尾致意": bool(re.search("谢谢|感谢|祝福|祝愿|祝贺|恭喜|期待|愿每", end)),
    }
    return {k: int(v) for k, v in patterns.items()}


def body_style(docs):
    """Beta-smoothed occurrence rates. Missing information never counts as a negative."""
    totals = {}
    for category in ["全部", *MODES]:
        rows = [d for d in docs if d.get("category") == category or category == "全部"]
        values = defaultdict(list)
        for row in rows:
            shape = row.get("outline") or outline(row.get("body", ""))
            if not shape or shape["blocks"] < 3:
                continue
            for k, v in {
                "以短段为主": shape["short"] / shape["blocks"] >= 0.6,
                "使用第二人称": shape["second_person"] > 0,
                "含问句": shape["questions"] > 0,
                "数字分节": shape["numbered"] >= 2,
            }.items():
                values[k].append(int(v))
            if row.get("body"):
                for k, v in rhetoric(row["body"]).items():
                    values[k].append(v)
        totals[category] = {
            k: {"hits": sum(v), "n": len(v), "p": round((sum(v) + 1) / (len(v) + 2), 3)}
            for k, v in values.items()
        }
    return totals


def advice(stats, style, mode):
    result = []
    if stats["n_titles"] >= 4:
        if stats["column_prefix"] / stats["n_titles"] >= 0.4:
            result.append("先给一个“栏目丨具体内容”式标题，栏目随稿件类型变化。")
        if stats["exclamation"] / stats["n_titles"] >= 0.6 and mode != "通知":
            result.append("备选标题可尝试一句短感叹接具体内容，不连续用叹号。")
    if stats["n_titles"] < 4:
        result.append("标题样本太少，不强加固定句式。")
    tips = {
        "以短段为主": "多用简短独立的句子分段，正文信息密集时可合并。",
        "使用第二人称": "可直接对读者说“你”。",
        "数字分节": "长稿可按 01、02 分节。",
        "开头提问": "可以从读者会遇到的具体问题起笔。",
        "开头出现时间": "把时间靠前写。",
        "正文列出时间地点": "活动时间和地点各占一行。",
        "结尾引导参与": "用明确的参与办法收尾。",
    }
    for tag, text in tips.items():
        rate = style.get(mode, {}).get(tag, {})
        if rate.get("n", 0) < 3 or rate.get("p", 0) < 0.6:
            continue
        if mode == "回顾" and tag in ("结尾引导参与", "使用第二人称"):
            continue
        if mode == "通知" and tag in ("开头提问", "结尾引导参与"):
            continue
        result.append(text)
    return result
