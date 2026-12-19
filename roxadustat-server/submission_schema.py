"""Submission fields and validation for the homework service."""

AGENCIES = {"fda": "FDA", "ema": "EMA", "nmpa": "NMPA", "pmda": "PMDA"}
LAYERS = {"evidence": "证据不同", "method": "口径不同", "value": "价值不同"}
DECISIONS = {"approve": "批准", "conditional": "附条件批准 / 限定人群", "trial": "要求先做试验再说", "reject": "不批准"}
RISK_TOOLS = {"label": "说明书警告", "monitor": "Hb 监测与剂量规则", "restrict": "限定适用人群", "pass": "上市后安全性研究",
              "rems": "REMS / 额外风险管理", "trial": "批准前验证低剂量方案"}

def clean(text, limit):
    if text is None:
        return ""
    if not isinstance(text, str):
        raise ValueError("expected text")
    text.encode("utf-8")
    return " ".join(text.split())[:limit]


def enum_list(values, choices):
    if values is None:
        return []
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise ValueError("bad selection list")
    if any(value not in choices for value in values) or len(set(values)) != len(values):
        raise ValueError("unknown or repeated selection")
    return list(values)


def enum_choice(value, choices):
    if value is not None and (not isinstance(value, str) or value not in choices):
        raise ValueError("bad selection")
    return value if value in choices else None


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def validate(data):
    """Return a sanitised submission or raise ValueError."""
    if not isinstance(data, dict):
        raise ValueError("bad payload")
    name = clean(data.get("name"), 40)
    agency = data.get("agency")
    answers = data.get("answers")
    if not name or not isinstance(agency, str) or agency not in AGENCIES or not isinstance(answers, list) or not 1 <= len(answers) <= 12:
        raise ValueError("missing fields")
    out_answers = []
    for a in answers:
        if not isinstance(a, dict):
            raise ValueError("bad answer")
        layers = enum_list(a.get("layers"), LAYERS)
        reason = clean(a.get("reason"), 400)
        if len(layers) != 1 or not reason:
            raise ValueError("answer requires one layer and a reason")
        out_answers.append({"id": clean(a.get("id"), 12), "layers": layers, "reason": reason})
    identifiers = [answer["id"] for answer in out_answers]
    if any(not identifier for identifier in identifiers) or len(set(identifiers)) != len(identifiers):
        raise ValueError("answer IDs must be non-empty and unique")
    d = data.get("decision") if isinstance(data.get("decision"), dict) else {}
    decision = {
        "ndd": enum_choice(d.get("ndd"), DECISIONS),
        "dd": enum_choice(d.get("dd"), DECISIONS),
        "rm": enum_list(d.get("rm"), RISK_TOOLS),
        "reason": clean(d.get("reason"), 400),
    }
    p = data.get("primary") if isinstance(data.get("primary"), dict) else {}
    return {"name": name, "agency": agency, "answers": out_answers, "decision": decision,
            "primary": {"ndd": clean(p.get("ndd"), 80), "dd": clean(p.get("dd"), 80)},
            "client_time": clean(data.get("client_time"), 40)}


