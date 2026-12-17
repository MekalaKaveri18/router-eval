"""Export a list of row dicts to text formats."""
import json

EXPORTERS = {}


def register_exporter(name):
    def decorator(fn):
        if name in EXPORTERS:
            raise ValueError(f"exporter already registered: {name!r}")
        EXPORTERS[name] = fn
        return fn
    return decorator


def available_formats():
    return sorted(EXPORTERS)


def _columns(rows):
    cols = []
    for row in rows:
        for key in row:
            if key not in cols:
                cols.append(key)
    return cols


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


@register_exporter("csv")
def to_csv(rows):
    cols = _columns(rows)
    lines = [",".join(cols)]
    for row in rows:
        cells = []
        for c in cols:
            v = _cell(row.get(c))
            if any(ch in v for ch in ',"\n'):
                v = '"' + v.replace('"', '""') + '"'
            cells.append(v)
        lines.append(",".join(cells))
    return "\n".join(lines) + "\n"


@register_exporter("tsv")
def to_tsv(rows):
    cols = _columns(rows)
    lines = ["\t".join(cols)]
    for row in rows:
        lines.append("\t".join(_cell(row.get(c)).replace("\t", " ").replace("\n", " ") for c in cols))
    return "\n".join(lines) + "\n"


@register_exporter("json")
def to_json(rows):
    cols = _columns(rows)
    return json.dumps([{c: row.get(c) for c in cols} for row in rows], indent=2, sort_keys=False) + "\n"


@register_exporter("markdown")
def to_markdown(rows):
    cols = _columns(rows)
    if not cols:
        return ""
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in rows:
        lines.append("| " + " | ".join(_cell(row.get(c)).replace("|", "\\|") for c in cols) + " |")
    return "\n".join(lines) + "\n"


def export(rows, fmt):
    """Return rows as text in the given format: csv, tsv, json or markdown."""
    fmt = fmt.lower().strip()
    exporter = EXPORTERS.get(fmt)
    if exporter is None:
        raise ValueError(f"unknown export format: {fmt!r}")
    return exporter(rows)
