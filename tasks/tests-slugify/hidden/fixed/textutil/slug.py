"""URL slugs."""
import re
import unicodedata


def slugify(text, sep="-", max_len=None):
    """Turn text into a URL slug.

    - Accented letters are folded to ASCII (\u00e9 -> e) with Unicode NFKD; characters
      that have no ASCII form are dropped.
    - The result is lowercase.
    - Every run of characters that are not ASCII letters or digits becomes one sep.
    - The slug never starts or ends with sep.
    - If max_len is given and the slug is longer, it is cut to at most max_len
      characters. The cut happens at the last sep that fits, so words are not split.
      If the first word alone is longer than max_len, that word is cut at max_len.
      The result still never ends with sep.
    - An input with no letters or digits gives "".
    """
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", sep, folded.lower()).strip(sep)
    if max_len is not None and len(slug) > max_len:
        cut = slug[:max_len]
        if slug[max_len] != sep and sep in cut:
            cut = cut[:cut.rfind(sep)]
        slug = cut.strip(sep)
    return slug
