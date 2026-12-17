"""SemVer 2.0.0 parsing and precedence.

Precedence rules (SemVer 2.0.0, section 11):
1. Compare MAJOR, MINOR, PATCH numerically, in that order.
2. When those are equal, a version with a prerelease has lower precedence than the
   same version without one: 1.0.0-alpha < 1.0.0.
3. Two prereleases are compared identifier by identifier, left to right:
   a. identifiers made only of digits are compared numerically;
   b. identifiers with letters or hyphens are compared lexically in ASCII order;
   c. a numeric identifier always has lower precedence than a non-numeric one;
   d. if all compared identifiers are equal, the version with more identifiers
      has higher precedence.
   Example: 1.0.0-alpha < 1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0-beta
            < 1.0.0-beta.2 < 1.0.0-beta.11 < 1.0.0-rc.1 < 1.0.0
4. Build metadata (after '+') is ignored: 1.0.0+a and 1.0.0+b have equal precedence.

compare(a, b) returns -1 if a < b, 0 if equal precedence, 1 if a > b.
parse() raises ValueError for strings that are not valid versions.
"""
import re

_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)


def parse(version):
    m = _RE.match(version)
    if not m:
        raise ValueError(f"not a valid semantic version: {version!r}")
    major, minor, patch, pre, build = m.groups()
    return (int(major), int(minor), int(patch), tuple(pre.split(".")) if pre else (), build)


def _cmp(x, y):
    return (x > y) - (x < y)


def _compare_pre(a, b):
    if not a and not b:
        return 0
    if not a:
        return 1
    if not b:
        return -1
    for x, y in zip(a, b):
        if x == y:
            continue
        xn, yn = x.isdigit(), y.isdigit()
        if xn and yn:
            return _cmp(int(x), int(y))
        if xn:
            return -1
        if yn:
            return 1
        return _cmp(x, y)
    return _cmp(len(a), len(b))


def compare(a, b):
    pa, pb = parse(a), parse(b)
    c = _cmp(pa[:3], pb[:3])
    if c:
        return c
    return _compare_pre(pa[3], pb[3])
