"""Export a list of row dicts to text formats."""
import json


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


def export(rows, fmt):
    """Return rows as text in the given format: csv, tsv, json or markdown."""
    fmt = fmt.lower().strip()
    cols = _columns(rows)
    if fmt == "csv":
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
    elif fmt == "tsv":
        lines = ["\t".join(cols)]
        for row in rows:
            lines.append("\t".join(_cell(row.get(c)).replace("\t", " ").replace("\n", " ") for c in cols))
        return "\n".join(lines) + "\n"
    elif fmt == "json":
        return json.dumps([{c: row.get(c) for c in cols} for row in rows], indent=2, sort_keys=False) + "\n"
    elif fmt == "markdown":
        if not cols:
            return ""
        lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for row in rows:
            lines.append("| " + " | ".join(_cell(row.get(c)).replace("|", "\\|") for c in cols) + " |")
        return "\n".join(lines) + "\n"
    else:
        raise ValueError(f"unknown export format: {fmt!r}")
