# how many names a sentence lists before it says "and N more"
MAX_LISTED = 5


def _names(items, limit=MAX_LISTED):
    items = [str(x) for x in items]
    if len(items) <= limit:
        return ", ".join(items)
    return ", ".join(items[:limit]) + f" and {len(items) - limit} more"


def _row(id_, title, question, status, summary, details=None, actions=None):
    return {"id": id_, "title": title, "question": question, "status": status, "summary": summary,
            "details": details or [], "actions": actions or []}


def _axes(block, label):
    return {"label": label, "go": "axes", "block": block}


def _card(field, label):
    return {"label": label, "go": "card", "field": field}


def _formula(label):
    return {"label": label, "go": "formula"}


def _family(label):
    return {"label": label, "go": "family"}
