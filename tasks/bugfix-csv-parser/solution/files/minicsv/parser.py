"""A tiny CSV parser.

Rules (RFC 4180 style):
- Fields are separated by commas. Records end with \\n or \\r\\n.
- A field may be wrapped in double quotes. Inside quotes, commas, \\n and \\r\\n are
  part of the field, and a doubled quote ("") stands for one quote character.
- A quote character inside an unquoted field is just a literal character.
- An empty line produces an empty record []. A newline at the very end of the input
  does not start another record.
- A trailing comma means a last field that is empty: 'a,' is ['a', ''].
- A quoted field that is never closed raises ValueError("unterminated quoted field").
"""


def parse(text):
    rows = []
    row = []
    field = []
    in_quotes = False
    field_started = False  # the current record has seen any character
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if in_quotes:
            if ch == '"':
                if i + 1 < n and text[i + 1] == '"':
                    field.append('"')
                    i += 1
                else:
                    in_quotes = False
            else:
                field.append(ch)
        elif ch == '"' and not field:
            in_quotes = True
            field_started = True
        elif ch == ",":
            row.append("".join(field))
            field = []
            field_started = True
        elif ch == "\n" or (ch == "\r" and i + 1 < n and text[i + 1] == "\n"):
            if ch == "\r":
                i += 1
            if field_started or field:
                row.append("".join(field))
            rows.append(row)
            row, field, field_started = [], [], False
        else:
            field.append(ch)
            field_started = True
        i += 1
    if in_quotes:
        raise ValueError("unterminated quoted field")
    if field_started or field:
        row.append("".join(field))
        rows.append(row)
    return rows
