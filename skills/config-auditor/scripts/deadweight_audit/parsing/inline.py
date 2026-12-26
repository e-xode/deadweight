"""What Markdown consumes in a memory file, character by character.

Claude Code lexes a memory file with a Markdown lexer and looks for `@path` in the text that is
left (evidence.json, 01-claude-md-import-syntax). A character Markdown takes for itself - the
stars of a bold, the brackets of a link that resolves, a tag, a quote or list marker - is a
boundary, like a space; the same character left over is text, and stops the import. Telling the
two apart is what this module does: a block pass, then CommonMark's delimiter pairing. It was
compared with Claude Code itself on generated forms, not only on the ones written by hand.
Plain CommonMark: no GitHub table, no strikethrough, since Claude Code reads neither.
"""
from __future__ import annotations

import bisect
import re
import unicodedata

# LINK is a link's target and title, DEFINITION a line `[label]: url`, ESCAPED what a backslash escapes.
# CODE is an inline code span, BLOCK an indented or fenced one.
TEXT, MARKUP, CODE, IMAGE, LINK, HTML, COMMENT, DEFINITION, ESCAPED, BLOCK = range(10)

SPACE = frozenset(" \t\n\r\v\f\u00a0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff"
                  + "".join(map(chr, range(0x2000, 0x200b))))     # JavaScript's \s, not Python's
_ASCII_PUNCTUATION = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")

_LINE = re.compile(r"([^\r\n]*)(?:\r\n|\r|\n|\Z)")
_HEADING = re.compile(r"#{1,6}(?=[ \t]|\Z)")
_RULE = re.compile(r"(?:(?:-[ \t]*){3,}|(?:_[ \t]*){3,}|(?:\*[ \t]*){3,})\Z")
_ITEM = re.compile(r"(?:[-+*]|(\d{1,9})[.)])(?=[ \t]|\Z)")
_FENCE = re.compile(r"(`{3,})[^`]*\Z|(~{3,})")
_BLOCK_TAGS = (
    "address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|"
    "div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|"
    "legend|li|link|main|menu|menuitem|meta|nav|noframes|ol|optgroup|option|p|param|search|section|summary|"
    "table|tbody|td|tfoot|th|thead|title|tr|track|ul")
_ATTRIBUTE = r"""\s+[a-zA-Z:_][\w.:-]*(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'=<>`]+))?"""
_TAG = re.compile(rf"</[a-zA-Z][a-zA-Z0-9-]*\s*>|<[a-zA-Z][a-zA-Z0-9-]*(?:{_ATTRIBUTE})*\s*/?>"
                  r"|<[a-zA-Z][a-zA-Z0-9+.-]{1,31}:[^\s<>]*>|<[\w.!#$%&'*+/=?^`{|}~-]+@[a-zA-Z0-9.-]+>")
# How an HTML block opens, and what ends it: a text on one of its lines, or None for a blank line.
_HTML_BLOCKS = tuple((re.compile(a, re.I), b and re.compile(b, re.I)) for a, b in (
    (r"<(?:script|pre|style|textarea)(?:[\s>]|\Z)", r"</(?:script|pre|style|textarea)>"),
    (r"<!--", r"-->"), (r"<\?", r"\?>"), (r"<!\[CDATA\[", r"\]\]>"), (r"<![a-z]", r">"),
    (rf"</?(?:{_BLOCK_TAGS})(?:[ \t]|\Z|/?>)", None),
    (rf"(?:</[a-z][a-z0-9-]*\s*>|<[a-z][a-z0-9-]*(?:{_ATTRIBUTE})*\s*/?>)[ \t]*\Z", None)))
_COMMENT = re.compile(r"<!--(?:-?>|.*?(?:-->|\Z))", re.S)
# What ends a list item when it stands before the item's text column. A `>` or a closing tag does not.
_OPENING_TAG = re.compile(r"<(?:[a-z][^\n]*>|!--)", re.I)
EMPTY = 2                        # an item whose first line holds nothing
_FENCE_START = re.compile(r"`{3}|~{3}")
_ENDS_ITEM = re.compile(rf"#|(?:[-+*]|\d{{1,9}}[.)])(?:[ \t]|\Z)|`{{3}}|~{{3}}|{_OPENING_TAG.pattern}", re.I)
# Inline constructs with one opening and one closing text.
_CLOSED_BY = (("<!--", "-->"), ("<?", "?>"), ("<![CDATA[", "]]>"))

_LABEL = r"\[((?:\\.|[^\[\]\\]){1,999})\]"
_TITLE = r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\))"""
_ANGLED = r"<(?:\\.|[^\n<>\\])*>"
_DEFINITION = re.compile(rf"[ ]{{0,3}}{_LABEL}:[ ]*(?:\n[ \t]*)?(?:{_ANGLED}|[^<\s]\S*)"
                         rf"(?:(?:[ ]+(?:\n[ \t]*)?|[ ]*\n[ \t]*){_TITLE})?[ ]*(?:\n|\Z)", re.S)
_DEPTH_MAX = 200             # nested lists and quotes; a marker beyond is read as text, as its `@path` is
_HREF = r"(?:\\[^\s]|[^\s\\()])"
_HREF = rf"(?:{_HREF}|\((?:{_HREF}|\((?:{_HREF}|\({_HREF}*\))*\))*\))"
_LINK_TAIL = re.compile(rf"\(\s*(?:{_ANGLED}|(?!<){_HREF}+|(?=\)))(?:\s+{_TITLE})?\s*\)", re.S)
_LINK_TAIL_MAX = 2000        # a longer target is not read: each `](` would read the line again
_REFERENCE = re.compile(_LABEL, re.S)
_SPECIAL = re.compile(r"[\\`<*_\[\]!]")


def _label_key(label: str) -> str:
    return " ".join(label.split()).casefold()


class Markup:
    """`kind[i]`: what Markdown does with character `i` of `body`. `raw[i]`: true in the text of a
    list item, up to its first nested list or quote: Claude Code also reads that text as written,
    code spans and tags included (measured). 2: what follows a comment on its line, read only as written."""

    def __init__(self, body: str) -> None:
        self.body = body
        self.kind = bytearray([MARKUP]) * len(body)
        self.raw = bytearray(len(body))
        self.runs: list[tuple[str, list[int]]] = []
        self.labels: set[str] = set()
        self._blocks()
        for text, at in self.runs:
            self._inline(text, at)

    # ---- blocks

    def _fill(self, a: int, b: int, kind: int) -> None:
        self.kind[a:b] = bytes([kind]) * (b - a)

    def _run(self, segments: list[tuple[int, int]], in_item: bool, definitions: bool = True) -> None:
        """One paragraph or heading: its definitions, then the text the inline pass reads."""
        text = "\n".join(self.body[a:b] for a, b in segments)
        at = [i for a, b in segments for i in range(a, b + 1)]
        start = 0
        while definitions and (m := _DEFINITION.match(text, start)) and m.group(1).strip():
            self.labels.add(_label_key(m.group(1)))
            for i in at[start:m.end()]:
                if i < len(self.kind):
                    self.kind[i] = DEFINITION
            start = m.end()
        for a, b in segments:
            a = max(a, at[start]) if start < len(at) else b
            if a < b:
                self._fill(a, b, TEXT)
                self.raw[a:b] = bytes([in_item]) * (b - a)
        if start < len(text):
            self.runs.append((text[start:], at[start:]))

    def _blocks(self) -> None:
        body = self.body
        # Open containers: [an item's width or 0 for a quote, holds a container, had a blank line, its last line
        # keeps the next one out].
        stack: list[list] = []
        para: list[tuple[int, int]] = []
        leaf: tuple[str, object] | None = None      # an open fence or HTML block
        html_from = 0

        def indent(pos: int, col: int, end: int, most: int = 1 << 30) -> tuple[int, int]:
            first = col
            while pos < end and body[pos] in " \t" and col - first < most:
                col += 4 if body[pos] == "\t" else 1        # no tab stops: `- \t@docs/a.md` is code
                pos += 1
            return pos, col

        def ends_next(pos: int, end: int, width: int) -> bool:
            """Whether a line of an item, less as many characters as the item is wide, keeps the next line
            from continuing the item at the margin. Measured: `- a`, `> ~~~`, `> @docs/a.md` loads the file."""
            q, qc = indent(pos, 0, end)
            return qc >= 4 or qc <= min(3, width - 1) and bool(
                _FENCE_START.match(body, q, end) or body.startswith("#", q, end) or _RULE.match(body[q:end]))

        def in_item() -> bool:
            return bool(stack and stack[-1][0] and not stack[-1][1])

        def close_para() -> None:
            nonlocal para
            if para:
                self._run(para, in_item())
                para = []

        def close_leaf(end: int) -> None:
            nonlocal leaf
            if leaf and leaf[0] == "html" and body.startswith("<!--", html_from):
                self._fill(html_from, end, TEXT)
                self.raw[html_from:end] = bytes([2]) * (end - html_from)
                for m in _COMMENT.finditer(body, html_from, end):
                    self._fill(m.start(), m.end(), COMMENT)
                    self.raw[m.start():m.end()] = bytes(m.end() - m.start())
            leaf = None

        for each in _LINE.finditer(body):
            pos, end = each.span(1)
            if each.start() == each.end():
                break
            col = matched = 0
            p, c = indent(pos, col, end)         # the first character that is no indentation
            for each_open in stack:
                width = each_open[0]
                if width:
                    if p == end:
                        if each_open[2] == EMPTY:
                            break                # an empty item, then a blank line: the item is over
                        each_open[2:] = [True, False]
                        pos, col = p, c
                    elif c - col >= width:
                        pos, col = indent(pos, col, end, width)
                        each_open[2:] = [bool(each_open[2]), ends_next(pos, end, width)]
                    elif each_open[2] or each_open[3] or c - col <= 3 and (
                            _ENDS_ITEM.match(body, p, end) or _RULE.match(body[p:end])):
                        break                    # any other line stuck to the item is in it, at the margin too
                    else:
                        each_open[3] = ends_next(min(pos + width, end), end, width)
                elif c - col <= 3 and p < end and body[p] == ">":
                    pos, col = indent(p + 1, c + 1, end, 1)
                    p, c = indent(pos, col, end)
                else:
                    break
                matched += 1
            if leaf:
                if matched == len(stack):
                    if leaf[0] == "fence":
                        self._fill(pos, end, BLOCK)
                        if c - col <= 3 and re.fullmatch(leaf[1], body[p:end]):
                            leaf = None
                        continue
                    if not (leaf[1] is None and p == end):
                        self._fill(pos, end, HTML)
                        if leaf[1] is not None and leaf[1].search(body, pos, end):
                            close_leaf(end)
                        continue
                close_leaf(each.start())
            while True:
                p, c = indent(pos, col, end)
                rest = body[p:end]
                if not rest:
                    close_para()
                    del stack[matched:]
                    break
                if para and matched == len(stack) and len(para) <= 3 and body[para[0][0]] == "[" and rest[0] not in "\"'(":
                    m = _DEFINITION.match("\n".join(body[a:b] for a, b in para))
                    if m and m.end() == len(m.string):
                        close_para()             # a finished definition is no paragraph to continue
                if c - col >= 4:
                    if para:
                        para.append((p, end))
                    else:
                        del stack[matched:]
                        self._fill(p, end, BLOCK)
                    break
                inside = matched == len(stack)
                if para and inside and re.fullmatch(r"(?:=+|-+)[ \t]*", rest):
                    close_para()
                    break
                item = None if _RULE.match(rest) else _ITEM.match(rest)
                if item and para and inside and (not rest[item.end():].strip() or item.group(1) not in (None, "1")):
                    item = None                  # an empty item, or one not numbered 1, stays in the paragraph
                if (rest[0] == ">" or item) and matched < _DEPTH_MAX:
                    close_para()
                    del stack[matched:]
                    if stack:
                        stack[-1][1] = True
                    if item:
                        q, qc = indent(p + item.end(), c + item.end(), end)
                        gap = qc - c - item.end()
                        gap = gap if gap <= 4 and q < end else 1
                        width = c - col + item.end() + gap
                        stack.append([width, False, EMPTY if q == end else False,
                                      q < end and ends_next(p + item.end(), end, width)])
                        pos, col = indent(p + item.end(), c + item.end(), end, gap)
                    else:
                        stack.append([0, False, False, False])
                        pos, col = indent(p + 1, c + 1, end, 1)
                    matched += 1
                    continue
                if not inside and stack[matched][0]:
                    close_para()                 # the item is over: no paragraph of it goes on here
                    del stack[matched:]
                    inside = True
                stuck = in_item() and inside
                heading, fence = _HEADING.match(rest), _FENCE.match(rest)
                html = next((b for n, b in enumerate(_HTML_BLOCKS)
                             if b[0].match(rest) and not (n == 6 and para and not stuck)), None
                            ) if rest[0] == "<" else None
                if not (heading or fence or html or _RULE.match(rest)):
                    if not para:
                        del stack[matched:]
                    para.append((p, end))        # an unmatched container here is a lazy continuation
                    break
                # A closing tag stuck to a list item's text, at the margin too, opens an HTML block in the item
                # (`- a`, `</rules>`: measured); in any other paragraph it is text.
                inner = stuck and html and para
                close_para()
                if not inner:
                    del stack[matched:]
                if heading:
                    self._run([(p + heading.end(), end)], False, definitions=False)
                elif fence:
                    mark = fence.group(1) or fence.group(2)
                    leaf = ("fence", rf"{mark[0]}{{{len(mark)},}}[ \t]*")
                    self._fill(p, end, BLOCK)
                elif html:
                    leaf, html_from = ("html", html[1]), p
                    self._fill(p, end, HTML)
                    if html[1] is not None and html[1].search(body, p, end):
                        close_leaf(end)
                break
        close_leaf(len(body))
        close_para()

    # ---- inline

    def _inline(self, s: str, at: list[int]) -> None:
        kind = self.kind

        def mark(a: int, b: int, what: int) -> None:
            for i in range(a, min(b, len(s))):
                if at[i] < len(kind):
                    kind[at[i]] = what

        ticks: dict[int, list[int]] = {}
        for m in re.finditer(r"`+", s):
            ticks.setdefault(len(m.group()), []).append(m.start())
        delims: list[list] = []       # [char, start, end, opens, closes, original length]
        brackets: list[tuple] = []    # (position, is an image, delimiters below it)
        later: list[tuple[int, int, int]] = []
        unclosed: set[str] = set()
        i = 0
        while m := _SPECIAL.search(s, i):
            i, c = m.start(), m.group()
            if c == "\\":
                if s[i + 1:i + 2] == "\n":
                    mark(i, i + 1, MARKUP)
                elif s[i + 1:i + 2] in _ASCII_PUNCTUATION and i + 1 < len(s):
                    mark(i, i + 1, MARKUP)
                    mark(i + 1, i + 2, ESCAPED)
                    i += 1
                i += 1
            elif c == "`":
                n = re.compile(r"`+").match(s, i).end() - i
                close = ticks[n] if n in ticks else []
                k = bisect.bisect_right(close, i)
                if k < len(close):
                    mark(i, close[k] + n, CODE)
                    i = close[k] + n
                else:
                    i += n
            elif c == "<":
                end = next((i + len(a) for a in ("<!-->", "<!--->") if s.startswith(a, i)), 0)
                for a, b in _CLOSED_BY:
                    if not end and s.startswith(a, i) and a not in unclosed:
                        end = s.find(b, i + len(a)) + 1
                        if end:
                            end += len(b) - 1
                        else:
                            unclosed.add(a)
                if end:
                    mark(i, end, COMMENT if s.startswith("<!--", i) else HTML)
                elif t := _TAG.match(s, i):
                    end = t.end()
                    mark(i, end, HTML)
                i = end or i + 1
            elif c == "!":
                if s.startswith("[", i + 1):
                    brackets.append((i, True, len(delims)))
                    i += 1
                i += 1
            elif c == "[":
                brackets.append((i, False, len(delims)))
                i += 1
            elif c == "]":
                i += 1
                if not brackets:
                    continue
                start, image, below = brackets.pop()
                end = 0
                if t := _LINK_TAIL.match(s, i, i + _LINK_TAIL_MAX):
                    end = t.end()
                elif t := _REFERENCE.match(s, i):
                    end = t.end() if _label_key(t.group(1)) in self.labels else 0
                else:
                    label = s[start + 1 + image:i - 1] if i - start <= 1001 else ""
                    if label.strip() and _label_key(label) in self.labels:
                        end = i + 2 if s.startswith("[]", i) else i
                if not end:
                    continue
                if image:
                    del delims[below:]
                    later.append((start, end, IMAGE))
                else:
                    self._pair(s, delims[below:], mark)
                    del delims[below:]
                    mark(start, start + 1, MARKUP)
                    mark(i - 1, i, MARKUP)
                    mark(i, end, LINK)
                i = end
            else:
                end = re.compile(re.escape(c) + "+").match(s, i).end()
                before, after = s[i - 1:i], s[end:end + 1]
                left = _flanks(before, after)
                right = _flanks(after, before)
                if c == "_":
                    left, right = (left and (not right or _punctuation(before)),
                                   right and (not left or _punctuation(after)))
                delims.append([c, i, end, left, right, end - i])
                i = end
        self._pair(s, delims, mark)
        covered = 0
        for a, b, what in sorted(later):         # an image in an image is marked with it
            if a >= covered:
                mark(a, b, what)
                covered = b

    @staticmethod
    def _pair(s: str, delims: list[list], mark) -> None:
        """CommonMark's "process emphasis": each closer takes the nearest opener it may.

        Departures, each measured on Claude Code. Of the "multiple of 3" rule only the half on the
        closer applies. A run left over by the emphasis it closed starts afresh (`*a**@docs/b.md*`
        loads). Stars not used up open nothing when punctuation, an `@` included, follows them
        directly (`***@docs/b.md**` does not load, `***see @docs/b.md**` does), nor does a `_`
        behind such a star.
        """
        openers: list[list] = []
        nothing_below: dict[tuple, int] = {}
        taken: dict[int, list[tuple[int, int]]] = {}
        for d in delims:
            c, _a, end, opens, closes, size = d
            while closes and d[1] < d[2]:
                key = (c, opens, size % 3)
                k = len(openers) - 1
                floor = nothing_below.get(key, 0)
                while k >= floor:
                    o = openers[k]
                    if o[0] == c and not (opens and size % 3 and (o[5] + size) % 3 == 0):
                        break
                    k -= 1
                if k < floor:
                    nothing_below[key] = len(openers)
                    break
                del openers[k + 1:]
                for other, low in nothing_below.items():
                    nothing_below[other] = min(low, k + 1)
                use = 2 if o[2] - o[1] >= 2 and d[2] - d[1] >= 2 else 1
                taken.setdefault(id(o), []).extend(((o[2] - use, o[2]), (d[1], d[1] + use)))
                o[2] -= use
                d[1] += use
                if o[1] == o[2]:
                    openers.pop()
                if d[1] < d[2]:
                    opens = opens or _flanks("", s[end:end + 1])
                    size = d[5] = d[2] - d[1]
            if opens and d[1] < d[2]:
                openers.append(d)
        left_over = set()
        for d in sorted(delims, key=lambda d: d[0] == "_"):
            spans = taken.get(id(d), ())
            if d[1] < d[2] or not spans:
                left_over.add(d[2])
            if spans and _punctuation(s[spans[0][1]:spans[0][1] + 1]) and (
                    d[0] == "*" and d[1] < d[2] or d[0] == "_" and s[d[1] - 1:d[1]] == "*" and d[1] in left_over):
                continue
            for a, b in spans:
                mark(a, b, MARKUP)


def _punctuation(c: str) -> bool:
    return bool(c) and unicodedata.category(c)[0] in "PS"


def _flanks(outside: str, inside: str) -> bool:
    """True for a run of `*` or `_` with `inside` on the side it would open (or close) towards."""
    if not inside or inside in SPACE:
        return False
    return not _punctuation(inside) or not outside or outside in SPACE or _punctuation(outside)
