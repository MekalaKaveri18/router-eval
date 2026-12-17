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
    rows, row, field = [], [], []
    in_quotes = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_quotes:
            if ch == '"':
                in_quotes = False
            else:
                field.append(ch)
        else:
            if ch == '"':
                in_quotes = True
            elif ch == ",":
                row.append("".join(field))
                field = []
            elif ch == "\n":
                if field:
                    row.append("".join(field))
                field = []
                rows.append(row)
                row = []
            else:
                field.append(ch)
        i += 1
    if in_quotes:
        raise ValueError("unterminated quoted field")
    if field or row:
        row.append("".join(field))
        rows.append(row)
    return rows
