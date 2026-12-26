"""Markdown as the harness reads it: code spans, fences, links, imports."""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import unquote

from .inline import BLOCK, CODE, COMMENT, DEFINITION, ESCAPED, HTML, IMAGE, LINK, SPACE, TEXT, Markup


def injected_memory(text: str) -> str:
    """A CLAUDE.md as the model receives it: block-level HTML comments removed.

    "Block-level HTML comments are stripped before injection; comments inside code
    blocks are preserved" (memory). Counting them charged the budget for a maintainer
    note that costs nothing - the very place this plugin's references recommend for one.
    """
    out, pos = [], 0
    for a, b in fenced_spans(text):
        out.append(re.sub(r"(?ms)^[ \t]*<!--.*?-->[ \t]*\n?", "", text[pos:a]))
        out.append(text[a:b])
        pos = b
    out.append(re.sub(r"(?ms)^[ \t]*<!--.*?-->[ \t]*\n?", "", text[pos:]))
    return "".join(out)


def strip_code_fences(text: str, indented: bool = False) -> str:
    """The prose of a markdown file: fenced blocks and inline code replaced by spaces.

    Replaced, not removed: removing `` `a`/`b`/`c` `` left `//`, and a sampled public
    repository (2026-09-27) had 15 of 15 "code comment" findings made that way.
    `indented=True` also blanks CommonMark indented code blocks. The documentation says
    import parsing skips "code spans and fenced code blocks" (memory); the CLI 2.1.294
    lexes memory files with marked and skips every `code` token, indented ones included
    (read in its source, 2026-10-08; audit externe 3, g7-01).
    """
    chars = list(text)
    spans = fenced_spans(text) + inline_code_spans(text)
    if indented:
        spans += indented_code_spans(text)
    for a, b in spans:
        chars[a:b] = " " * (b - a)
    return "".join(chars)


LIST_ITEM_RE = re.compile(r"^ {0,3}(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)")


def indented_code_spans(text: str) -> list[tuple[int, int]]:
    """Character ranges of CommonMark indented code blocks (4+ spaces or a tab).

    "An indented code block is composed of one or more indented chunks separated by
    blank lines" and "cannot interrupt a paragraph" (CommonMark 0.31.2, 4.4). So a
    chunk opens only after a blank line (or at the top of the file), and never inside
    a list: there an indented line is the item's continuation, not code. Inside a list
    the line stays prose - the conservative side for a check that hunts prose
    (audit externe 2026-10-08, P1-B--07).
    """
    chars = list(text)
    for a, b in fenced_spans(text):
        chars[a:b] = ["\n" if c == "\n" else " " for c in text[a:b]]   # keep the lines
    prose = "".join(chars)
    spans: list[tuple[int, int]] = []
    pos, prev_blank, in_code, in_list = 0, True, False, False
    for line in prose.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        blank = not body.strip()
        is_indented = body.startswith("    ") or body.startswith("\t")
        if blank:
            prev_blank = True
        elif is_indented and (in_code or (prev_blank and not in_list)):
            spans.append((pos, pos + len(body)))
            in_code, prev_blank = True, False
        else:
            in_code = False
            if LIST_ITEM_RE.match(body):
                in_list = True
            elif not is_indented and prev_blank:
                in_list = False         # a paragraph at the margin ends the list
            prev_blank = False
        pos += len(line)
    return spans


# `\ ` is part of a path: "To import a file whose path contains spaces, put a backslash
# before each space" (memory). Stopping at the backslash left `@docs/Dev\ Guide.md`
# unfollowed (audit externe 3, g7-02).
_IMPORT_PATH = re.compile(r"(?:~/)?(?:[\w./@-]|\\ )+")
# `@é/a.md` and `@@shop/ui.md` load nothing, `@./é/a.md` and `@./@shop/ui.md` do (measured, 2.1.358).
_IMPORT_START = re.compile(r"[A-Za-z0-9._/-]|~/")
_NOT_TEXT = re.compile(rb"[^\x00]")            # in Markup.kind, where TEXT is 0
_IMPORT_EXTENSION = re.compile(r"\.[A-Za-z0-9]+(?![^\W_])")

# What makes Claude Code skip an `@path` import, measured on 2.1.358 (evidence.json,
# 01-claude-md-import-syntax: InstructionsLoaded events, each form run twice).
# Claude Code lexes the file as Markdown and looks for the `@` at the start of a piece of text or
# behind a space, so what Markdown consumes on either side of the path stops nothing: the stars of
# `**@docs/a.md**`, a link that resolves, a tag, a quote marker (parsing/inline.py tells which).
# What is left over is text. Before the `@`, any of it stops the import. After the path, behind a
# `.md` file (any case) closing punctuation loads - `.` `,` `:` `;` `!` `?` `)` `]` `}`, any run of
# them, a trailing `/` and a `#section` - and anything else stops it; behind every other file the
# first character stops it, a `.` or a `,` included. Until 2.1.338 a `.` or `,` stopped a `.md`
# import too (2.1.302; changelog 2.1.339: "Fixed CLAUDE.md imports of Markdown files not loading
# when a comma or period follows"). A file literally named with the punctuation is not what loads.
# Nothing is imported from the text of an image, a link's target, an HTML tag or an HTML block.
# The text of a list item is read a second time as written: there `see @docs/a.md now` loads from
# inside a code span too, whatever the memory page says of code spans.
# `@path` with no extension loads (measured, as `@README` in the memory page) and is still not
# read here: a bare `@name` is also a package scope or a mention, and nothing tells them apart.
IMPORT_CLOSING = ".,;:!?)]}"
# From a scheme to the end of the URL: an `@` in it (`https://${TOKEN}@host/api.git`) imports nothing.
_URL = re.compile(r"[A-Za-z][\w+.-]{0,30}://[^\s<>()\[\]\"'`|*]*")
# The list and quote markers before a fence opened on their line: `- ```md`.
_LINE_MARKERS = re.compile(r"(?m)^[ \t]*(?:(?:>|(?:[-*+]|\d{1,9}[.)])(?=[ \t]))[ \t]*)+(?=`{3}|~{3})")
# Extensions whose files Claude Code did not import even with nothing behind the path (2.1.358).
# It seems to import a list of kinds and no other; the auditor holds the ones measured not to load,
# so that an extension nobody tried is read as loading rather than reported by mistake.
# The media ones hold no instructions that a rename to `.md` would load.
IMPORT_NEVER_EXTENSIONS = frozenset(
    "markdown mdc mdx mkd jsonc json5 tsv ipynb prisma tf http template sample example dist "
    "pdf png svg qmd textile jpg jpeg gif webp ico bmp docx xlsx pptx zip gz exe bin mp3 mp4 woff xyz".split())
IMPORT_MEDIA_EXTENSIONS = frozenset(
    "pdf png svg jpg jpeg gif webp ico bmp docx xlsx pptx zip gz exe bin mp3 mp4 woff".split())


# What a file an author imports is usually called. A token whose target is missing is a
# broken import only when it reads as a file: until 0.40.0 every `@word.word` in the prose of
# a memory file did - `@pytest.fixture`, `@app.route`, `@john.doe`, `@types/node@20.11.5` gave
# four WARNs "imports ..., which does not exist". What Claude Code makes of such a token was
# not measured; a file that is not there loads in neither reading, so only the report changes.
IMPORT_FILE_EXTENSIONS = frozenset(
    "md mdx mdc markdown txt rst adoc json jsonc json5 yaml yml toml ini cfg conf env xml html htm css scss "
    "js jsx mjs cjs ts tsx py rb go rs java kt kts swift c h cpp hpp cs php sh bash zsh fish ps1 sql csv tsv "
    "lock log proto graphql gql tf gradle properties vue svelte astro ipynb dart prisma scala lua "
    "example sample template dist".split())


def import_reads_as_file(ref: str) -> bool:
    """True when a missing `@ref` is a file someone meant to import, not a mention.

    A version is not an extension (`@v2.1.0`, `@types/node@20.11.5`), unless a known one
    follows it (`@docs/release@2.0.md`). A dotfile is a file (`@.env.example`). With a folder
    in it, a known extension or any lower-case one names a file (`@docs/api.http`,
    `@docs/guide.markdown`, not `@app/services.UserService`); alone, only a known one does
    (`@notes.md`, not `@app.route`). A first version capped the extension at five characters
    whatever the list said, and three broken imports 0.39.0 reported went silent (external
    audit, 2026-12-23).
    """
    name = ref.rsplit("/", 1)[-1]
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    known = ext.lower() in IMPORT_FILE_EXTENSIONS
    if ext.isdigit() or (not known and re.search(r"@\d[^/]*$", ref)):
        return False
    if name.startswith("."):
        return True
    if "/" in ref:
        return known or bool(re.fullmatch(r"[a-z0-9]{1,12}", ext))
    return known


def _stop_after(ref: str, body: str, end: int, ends) -> str:
    """What follows the path ending at `end` and stops the import, or "".

    `ends(at)`: nothing from `at` on belongs to the run of characters stuck to the path.
    Behind a `.md` file: the closing punctuation met, then the character that is none of it.
    Behind anything else: the first character. The reading stops there: a whole sentence of a
    language written without spaces is not quoted back, and a long line is not read over again.
    """
    if ends(end) or (body[end] == "/" and ends(end + 1)):
        return ""
    at = end
    if ref.lower().endswith(".md"):
        while body[at] in IMPORT_CLOSING:
            at += 1
            if ends(at):
                return ""
    # A `/` alone loads: what stops it is the `/` and what follows.
    return body[end:at + 2] if body[at] == "/" and not ends(at + 1) else body[end:at + 1]


def _never_loads(ref: str) -> str:
    """The extension of `ref` when Claude Code imports no file of that kind, or ""."""
    name = ref.rsplit("/", 1)[-1]
    if "." not in name[1:]:
        return ""                        # no extension, or a bare dotfile such as `.mdc`: loads
    ext = name.rsplit(".", 1)[1]
    return ext if ext.lower() in IMPORT_NEVER_EXTENSIONS else ""


@dataclass(frozen=True)
class ImportToken:
    ref: str                 # the path, an escaped space unescaped
    line: int                # 1-based, in the text given
    spelled: str             # the token as written, with the characters that stop it
    stop_before: str = ""    # the measured character before the `@` that stops the import
    stop_after: str = ""     # the measured text after the path that stops it
    never: str = ""          # the extension, when Claude Code imports no file of that kind
    renamed: str = ""        # with `never`: what would still stop the path once it ended in `.md`
    place: str = ""          # "image", "link", "html", "comment", "definition", "code" or "block" (a line
                             # that is code by its indentation or an open fence): no import is read there
    as_written: bool = False   # ... except in a list item, whose text is also read as written
    start: str = ""          # the first character of the path, when it is one that no import starts with
    split: str = ""          # the part of the path Markdown takes as emphasis, such as `__tests__`

    @property
    def stop(self) -> str:
        """"" when Claude Code reads the token as an import, else what stops it."""
        return self.stop_after or self.stop_before

    @property
    def loads(self) -> bool:
        return not (self.stop or self.never or self.split or self.start or (self.place and not self.as_written))


_TICKS_OPEN = re.compile(r"(?<![^\s(\[{\"',;:|])`+(?=[^\s`])")
_TICKS_CLOSE = re.compile(r"(?<=[^\s`])`+(?=[\s)\]}\"'.,;:!?|<]|\Z)")
_QUOTED_MAX = 300            # characters of the line read on each side of a path, for its backticks


def _between_backticks(text: str, at: int, end: int) -> bool:
    """True when the nearest backtick on each side, on the line, opens before the path and closes after it.

    For HTML and code blocks, where Markdown pairs none: an odd backtick elsewhere changes nothing here.
    """
    start = max(text.rfind("\n", 0, at) + 1, at - _QUOTED_MAX)
    before, tick = text[start:at], text.find("`", end, end + _QUOTED_MAX)
    opens = before.rfind("`")
    if opens < 0 or tick < 0 or "\n" in text[end:tick]:
        return False
    while opens and before[opens - 1] == "`":
        opens -= 1
    return bool(_TICKS_OPEN.match(text, start + opens) and _TICKS_CLOSE.match(text, tick))


_PLACES = {IMAGE: "image", LINK: "link", HTML: "html", COMMENT: "comment", CODE: "code",
           DEFINITION: "definition", BLOCK: "block"}


def import_tokens(text: str) -> list[ImportToken]:
    """Every `@path` token of a memory file outside code, and whether Claude Code imports it.

    The one place that decides what an import is: memory_imports() keeps the tokens that load,
    and 01-claude-md-import-syntax reports the others. "Import parsing skips Markdown code spans
    and fenced code blocks" (memory): a `` `@AGENTS.md` `` names the file, it does not import it.
    A line that is code only by its indentation, or by a fence its author thought closed, is not
    quoted on purpose: its tokens have place "block", and are said. The other way round, a path its
    author quoted where Markdown sees no code (a span or a fence inside an HTML block, what follows
    the inner fence of an example) gives no token, or one of place "code" when it loads all the same.
    A reference definition (`[label]: @docs/a.md`) imports nothing; its token has place
    "definition", so that a file it names and that is missing is still said.
    """
    if "@" not in text:
        return []
    markup = Markup(text)
    kind, raw = markup.kind, markup.raw

    def cut(at: int) -> bool:                # a backslash ends a path, except before a space
        return at >= len(text) or text[at] in SPACE or text[at] == "#" or (
            text[at] == "\\" and not text.startswith(" ", at + 1))

    def ends(at: int) -> bool:
        return cut(at) or kind[at] != TEXT

    def ends_as_written(at: int) -> bool:
        return cut(at) or not raw[at]

    out: list[ImportToken] = []
    line, counted, done, run_end, taken, last, full_end, full = 1, 0, 0, 0, 0, None, 0, None
    prose = older = ""
    urls, url = _URL.finditer(text), None
    for m in re.finditer("@", text):
        i = m.start()
        what = kind[i]
        if i < done:
            continue
        free = i == 0 or kind[i - 1] != TEXT or text[i - 1] in SPACE
        plain = what == TEXT
        if i and kind[i - 1] == what and (text[i - 1].isalnum() or text[i - 1] in "./@-"):
            continue                     # `shop@docs/a.md`, `](packages/@shop/ui.md)`: a word, not an import
        if i >= run_end or kind[i - 1] != what:
            # The path stops where Markdown takes a character.
            if plain and taken <= i:
                found = _NOT_TEXT.search(kind, i + 1)
                taken = found.start() if found else len(text)
            path = _IMPORT_PATH.match(text, i + 1, taken if plain else len(text))
            run_end = path.end() if path else i + 1
            last = None
            for last in _IMPORT_EXTENSION.finditer(text, i + 1, run_end):
                pass
        end = last.end() if last and last.start() > i + 1 else 0
        whole = text[i - 1] in SPACE or not raw[i - 1] if raw[i] and i else bool(raw[i])
        split = ""
        if plain and run_end == taken:
            # Markdown takes a `_` inside the path. A list item is read as written too: the path is whole.
            if i >= full_end:
                path = _IMPORT_PATH.match(text, i + 1)
                full_end, full = path.end() if path else i + 1, None
                for full in _IMPORT_EXTENSION.finditer(text, i + 1, full_end):
                    pass
            if full and full.end() > taken:
                if whole and not _stop_after(text[i + 1:full.end()], text, full.end(), ends_as_written):
                    end = full.end()
                else:
                    end = full.end()
                    split = text[text.rfind("/", i, taken) + 1 or i + 1:end].split("/")[0]
        if not end:
            continue
        ref = text[i + 1:end].replace("\\ ", " ")
        never = _never_loads(ref)
        start = "" if _IMPORT_START.match(ref) else ref[0]
        pre = post = place = ""
        if plain or what == ESCAPED:
            pre = "" if free and plain else text[i - 1]
            post = _stop_after(ref, text, end, ends)
        else:
            place = _PLACES[what]
        as_written = False
        if (pre or post or place) and whole and not _stop_after(ref, text, end, ends_as_written):
            as_written, pre, post = bool(place), "", ""
        quoted = what == CODE
        if not quoted:
            if not prose:
                lines = _LINE_MARKERS.sub(lambda m: " " * len(m.group()), text)   # `- ```md`, `> ```md`
                prose, in_fence = strip_code_fences(lines), _span_test(fenced_spans(text))
                in_item_fence = _span_test(fenced_spans(lines))
                indented = _span_test(indented_code_spans(text))
            if plain or what == ESCAPED:
                # Its author quoted it, Markdown did not (an odd backtick earlier, an inner fence that
                # closed the outer one). It is still said when Claude Code does import it.
                loads = not (pre or post or split or never or start)
                quoted = in_fence(i) or not loads and (in_item_fence(i) or _between_backticks(text, i, end)) or (
                    raw[i] == 2 and (prose[i] != "@" or _between_backticks(text, i, end)))
            else:
                quoted = prose[i] != "@" or indented(i) or _between_backticks(text, i, end)
        if quoted:
            if never or start or not (as_written or not (pre or post or place or split)):
                continue                     # quoted, and it does not load
            # It loads all the same. Silent when missing only where 0.41.0 saw code too: it paired some
            # backticks otherwise, and the warning it gave on a path that loads was right.
            older = older or strip_code_fences(text, indented=True)
            place, as_written = "code" if older[i] != "@" else "", True
        elif pre == "`" and text.startswith("`", end):
            place = "code"               # an odd backtick earlier unpairs these two: they still quote the path
        while urls and (url is None or url.end() <= i):
            url = next(urls, None)
            if url is None:
                urls = None
        if url and url.start() < i < url.end() and (pre or post or split or start or (place and not as_written)):
            continue
        # The line is counted in the text given: an import after a five-line block was reported
        # 5 lines too high (external audit of 0.27.0, A-00).
        line, counted = line + text.count("\n", counted, i), i
        out.append(ImportToken(ref, line, pre + text[i:end] + post, pre, post, never,
                               _stop_after("x.md", text, end, ends) if never and not place else "", place, as_written, start, split))
        done = end
    return out


def memory_imports(text: str) -> list[str]:
    """The `@path` imports of a memory file, as the harness parses them (see import_tokens).

    An escaped space is returned unescaped, as the path on disk.
    """
    return [t.ref for t in import_tokens(text) if t.loads]


FENCE_RE = re.compile(r"^ {0,3}(?:[ \t]*)(`{3,}|~{3,})(.*)$")


def fenced_spans(text: str) -> list[tuple[int, int]]:
    """Character ranges covered by fenced code blocks, both fences included.

    CommonMark: a fence is 3+ backticks or tildes; it closes on the SAME character,
    at least as many times, with nothing after it. A ```` ```` ```` block that shows
    ``` ``` ``` blocks is one block - five ad hoc parsers in this file toggled on any
    line starting with three backticks, and read the specimen inside as prose
    (2026-09-27). The one parser every check goes through.
    """
    spans: list[tuple[int, int]] = []
    is_open: tuple[int, str, int] | None = None     # (start, char, length)
    nested = 0
    pos = 0
    for line in text.splitlines(keepends=True):
        m = FENCE_RE.match(line.rstrip("\r\n"))
        if m:
            run, info = m.group(1), m.group(2)
            if is_open is None:
                if not (run[0] == "`" and "`" in info):
                    is_open = (pos, run[0], len(run))
            elif run[0] == is_open[1] and info.strip() and len(run) == is_open[2]:
                # ```markdown ... ```python ... ``` ... ``` : same-length nesting, which
                # CommonMark closes at the first bare fence and authors - models first -
                # write to mean an inner block. The model reads the intent, not the
                # render: 9 of 66 ERRORs on a second public sample were links in the
                # outer example, "outside" only by CommonMark's count (2026-09-27).
                nested += 1
            elif run[0] == is_open[1] and len(run) >= is_open[2] and not info.strip():
                if nested:
                    nested -= 1
                else:
                    spans.append((is_open[0], pos + len(line)))
                    is_open = None
        pos += len(line)
    if is_open is not None:
        spans.append((is_open[0], len(text)))
    return spans


def inline_code_spans(text: str) -> list[tuple[int, int]]:
    """Inline code outside fenced blocks: a run of N backticks closed by a run of exactly N."""
    # Searched in a copy where the fenced blocks are blanked: searched in the raw text,
    # a backtick inside a block paired with one after it, and every inline span of the
    # rest of the file shifted by one (second public sample, 2026-09-27).
    chars = list(text)
    for a, b in fenced_spans(text):
        chars[a:b] = " " * (b - a)
    prose = "".join(chars)
    spans: list[tuple[int, int]] = []
    # Paragraph by paragraph, as CommonMark does: a span never crosses a blank line,
    # and a failed pairing must not swallow the backtick that opens the next one.
    for para in re.finditer(r"(?:[^\n]|\n(?![ \t]*\n))+", prose):
        # `(?<!`)`: a run opens only at its first backtick. Without it the last
        # backtick of "``" opened a span that closed on the next line's first backtick,
        # and every later span shifted by one (sixth public sample, 2026-09-27).
        for m in re.finditer(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", para.group(0), re.S):
            spans.append((para.start() + m.start(), para.start() + m.end()))
    return spans


def in_spans(pos: int, spans: list[tuple[int, int]]) -> bool:
    return any(a <= pos < b for a, b in spans)


_REFERENCE_DEFINITION = re.compile(
    r"""(?m)^[ ]{0,3}\[(?!\^)([^\]\n]+)\]:[ \t]*(?![a-zA-Z][\w+.-]*:|\#|/|<)(\S+)"""
    r"""[ \t]*(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\))?[ \t\r]*$""")

# Where the block a link sits in ends: a blank line, or a line that opens a list item, a table
# row or a heading. A heading and a table row are one line each.
_BLOCK_BREAK = re.compile(r"\n(?=[ \t]*(?:\r?\n|[-*+][ \t]|\d+[.)][ \t]|\||\#{1,6}[ \t]))")
_ONE_LINE_BLOCK = re.compile(r"[ \t]*(?:\||\#{1,6}[ \t])")


def _span_test(spans: list[tuple[int, int]]):
    """`inside(pos)` for a list of spans, by bisection: a page of 24,000 links asked each span."""
    merged: list[list[int]] = []
    for a, b in sorted(spans):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    starts = [a for a, _ in merged]

    def inside(pos: int) -> bool:
        i = bisect.bisect_right(starts, pos) - 1
        return i >= 0 and pos < merged[i][1]
    return inside


def _label_key(label: str) -> str:
    """A reference label as Markdown compares it: case folded, inner whitespace collapsed."""
    return " ".join(label.split()).casefold()


def iter_relative_links(text: str) -> Iterable[tuple[str, int]]:
    # A link inside a fenced block is a specimen, not a reference: the file that
    # shows a reader how to write a context map links to the `src/ordering/`
    # the reader will create, not to one that exists here. Verified 2026-09-22
    # on a sampled public repository, where 3 of 9 link errors were examples.
    # Same for inline code (`[Testing](./TESTING.md)` quoted as a style example)
    # and for an elided target (`](...issues/M)`): 6 of the 14 link ERRORs on a
    # 150-repository sample, 2026-09-27, were one or the other.
    spans = fenced_spans(text) + inline_code_spans(text)
    # An HTML comment is not rendered: a usage note in `<!-- … -->` showing what to write
    # in CLAUDE.md, link included, was checked as a link (seventh public sample, 2026-09-27).
    spans += [m.span() for m in re.finditer(r"<!--.*?-->", text, re.S)]
    # `](rules/x.md)` is as relative as `](./rules/x.md)`: only the `./` form was
    # checked, so the same dead link was reported or not by its spelling (2026-09-27).
    # Not a URL (`scheme:`), an anchor (`#`), an absolute path or a `<...>` placeholder.
    inside = _span_test(spans)
    # The offsets of every line end, quote and block break, listed at the first link: counted
    # from the text for each link, a page of 24,000 links on one long line took seconds.
    marks: tuple[list[int], list[int], list[int]] | None = None
    for m in re.finditer(r"\]\((?![a-zA-Z][\w+.-]*:|#|/|<)([^)\s]+)", text):
        if inside(m.start()):
            continue
        link = m.group(1)
        link = link.split("#", 1)[0]
        # A link target is a URL: `pricing%20guide.md` names `pricing guide.md`. Read raw,
        # it was looked up literally and reported missing (external audit, 2026-10-08).
        if "%" in link:
            link = unquote(link)
        # A bare link with no extension (`](cnspec_run)`) is a docs-site route the
        # generator resolves, not a file: ~75 false ERRORs when it was read as one.
        if not link.startswith(".") and not re.search(r"\.\w{1,5}$", link.split("/")[-1] or "x"):
            continue
        # Inside a quoted sentence the file tells an agent to WRITE ("Please read our
        # [Code of Conduct](CODE_OF_CONDUCT.md)"), the link is text for another repository.
        # Inside: an odd number of quotes before the link, on its line, AND an odd number after
        # it, before its block ends - the quote that opened is the one that closes, and the
        # sentence may wrap. An odd count before was enough until 0.40.0, and `The banner is
        # 5" tall, see [the spec](./dead.md)` hid its dead link behind an inch mark. A first
        # correction took ANY quote later in the paragraph for the closing one: the next
        # list item holding `the "sale" tag` hid the link again (external audit, second pass).
        if marks is None:
            marks = ([n.start() for n in re.finditer("\n", text)], [q.start() for q in re.finditer('"', text)],
                     [b.start() for b in _BLOCK_BREAK.finditer(text)])
        line_ends, quotes, breaks = marks
        at = bisect.bisect_left(line_ends, m.start())
        line_start = line_ends[at - 1] + 1 if at else 0
        if (bisect.bisect_left(quotes, m.start()) - bisect.bisect_left(quotes, line_start)) % 2:
            if _ONE_LINE_BLOCK.match(text, line_start):
                end = line_ends[at] if at < len(line_ends) else len(text)
            else:
                i = bisect.bisect_left(breaks, m.end())
                end = breaks[i] if i < len(breaks) else len(text)
            if (bisect.bisect_left(quotes, end) - bisect.bisect_left(quotes, m.end())) % 2:
                continue
        if link and not link.startswith("..."):
            yield link, m.start()
    # A reference definition - `[spec]: ./references/spec.md` - is a link too: not read at all
    # until 0.40.0. Not a footnote (`[^1]:`). Only a title may follow the target, and the text
    # must use the label (`[the spec][spec]`, `[spec]`): a first version took every line
    # `[label]: word.ext ...` for one, and a skill showing its output format - `[Version]: 1.2.3`,
    # `[Assistant]: README.md was updated` - got one ERROR a line (external audit, 2026-12-23).
    # A use is the label in brackets anywhere but in code and at the head of its own
    # definition: "not followed by a colon" also dropped `see [the format][fmt]: it lists
    # them`, and a label wrapped over two lines is the same label (second pass).
    used: set[str] | None = None
    for m in _REFERENCE_DEFINITION.finditer(text):
        if inside(m.start()):
            continue
        if used is None:
            used = set()
            for u in re.finditer(r"\[([^\]\[]+)\]", text):
                head = text[text.rfind("\n", 0, u.start()) + 1:u.start()]
                defines = text.startswith(":", u.end()) and len(head) <= 3 and not head.strip(" ")
                if not defines and not inside(u.start()):
                    used.add(_label_key(u.group(1)))
        if _label_key(m.group(1)) not in used:
            continue
        link = m.group(2).split("#", 1)[0]
        if "%" in link:
            link = unquote(link)
        if not link.startswith(".") and not re.search(r"\.\w{1,5}$", link.split("/")[-1] or "x"):
            continue
        if link and not link.startswith("..."):
            yield link, m.start(2)
