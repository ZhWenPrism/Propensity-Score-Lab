"""CSV serialization for saved homework submissions."""
import csv
from datetime import datetime, timedelta
import io
import json

from submission_schema import AGENCIES, DECISIONS, LAYERS, RISK_TOOLS


def safe_cell(value):
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def write_csv(rows, output):
    question_ids, seen = [], set()
    for _, raw in rows():
        for answer in json.loads(raw)["answers"]:
            identifier = answer["id"]
            if identifier not in seen:
                seen.add(identifier)
                question_ids.append(identifier)
    head = ["提交时间（北京时间）", "姓名", "扮演机构", "NDD 结论", "DD 结论", "风险管理",
            "结论理由", "NDD 主要分析", "DD 主要依据"]
    for identifier in question_ids:
        head += [identifier + " 选择", identifier + " 理由"]
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)

    def emit(values):
        buffer.seek(0)
        buffer.truncate(0)
        writer.writerow([safe_cell(value) for value in values])
        output.write(buffer.getvalue().encode("utf-8"))

    output.write(b"\xef\xbb\xbf")
    emit(head)
    for created, raw in rows():
        payload = json.loads(raw)
        decision = payload["decision"]
        when = (datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")
        row = [when, payload["name"], AGENCIES[payload["agency"]],
               DECISIONS.get(decision.get("ndd"), ""), DECISIONS.get(decision.get("dd"), ""),
               "、".join(RISK_TOOLS[key] for key in decision.get("rm", [])), decision.get("reason", ""),
               payload["primary"].get("ndd", ""), payload["primary"].get("dd", "")]
        answers = {answer["id"]: answer for answer in payload["answers"]}
        for identifier in question_ids:
            answer = answers.get(identifier, {"layers": [], "reason": ""})
            row += ["、".join(LAYERS[key] for key in answer["layers"]), answer["reason"]]
        row.extend([""] * (len(head) - len(row)))
        emit(row)
