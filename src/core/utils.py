import re


def clean_json_output(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return ""

    if "```" in t:
        match = re.search(r"```(?:json)?\s*(.*?)```", t, flags=re.DOTALL | re.IGNORECASE)
        if match:
            t = (match.group(1) or "").strip()

    if t.startswith("{") or t.startswith("["):
        return t

    obj_start = t.find("{")
    arr_start = t.find("[")

    start = -1
    end = -1

    if obj_start != -1 and (arr_start == -1 or obj_start < arr_start):
        start = obj_start
        end = t.rfind("}")
    elif arr_start != -1:
        start = arr_start
        end = t.rfind("]")

    if start != -1 and end != -1 and end > start:
        return t[start : end + 1]

    return t
