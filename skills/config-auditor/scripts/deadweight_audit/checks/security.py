"""Security: broad allows, secrets, remote execution, hidden unicode."""
from __future__ import annotations

import os
import posixpath
import re
import shlex
from pathlib import Path

from ..catalog import SECURITY_GRADE
from ..context import AuditContext
from ..parsing.shapes import as_dict, as_list, load_json, read_lenient
from ..repo import config_walk, git_tracked, hand_written, readable_files
from ..report import Report


# A literal credential, not a ${VAR} reference. Prefixes of widely used token formats.
SECRET_LITERAL_RE = re.compile(r"(Bearer\s+[A-Za-z0-9._~+/-]{16,}|sk-[A-Za-z0-9_-]{16,}"
                               r"|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
                               r"|xox[abpr]-[A-Za-z0-9-]{10,}|(?:AKIA|ASIA)[0-9A-Z]{16}"
                               r"|AIza[0-9A-Za-z_-]{35}|glpat-[0-9A-Za-z_-]{20,}|npm_[A-Za-z0-9]{36}"
                               r"|hf_[A-Za-z0-9]{30,}|(?:sk|rk|pk)_live_[0-9A-Za-z]{20,}"
                               r"|xai-[A-Za-z0-9]{20,}|SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"
                               r"|-----BEGIN [A-Z ]*PRIVATE KEY-----)")


# --- Security -----------------------------------------------------------------
_SEC_BLANKET = re.compile(r"^(Bash|PowerShell)(\(\s*\*?\s*\))?$")


# The interpreter directly followed by the wildcard (`python*`, `python:*`, `node *`), as in
# the docs' "Bash(python*)". `pwsh scripts/*` names a folder of scripts: narrower, not this.
_SEC_INTERP = re.compile(r"^(Bash|PowerShell)\(\s*(?:python\d?(?:\.\d+)?|node|deno|bun|ruby|perl|php|sh|bash|zsh|pwsh)"
                         r"\s*[:\s]?\s*\*\s*\)$")


_SEC_PKG_RUN = re.compile(r"^Bash\(\s*(?:npm|pnpm|yarn|bun)\s+(?:run|exec|dlx|x)?\s*[:\s]?\*\s*\)$"
                          r"|^Bash\(\s*(?:npx|bunx|pnpx|uvx|pipx\s+run)[:\s]\*\s*\)$")


_SEC_REMOTE_EXEC = re.compile(r"(?:curl|wget)\b[^|;&]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b|(?:ba|z)?sh\s+<\(\s*(?:curl|wget)"
                              r"|base64\s+(?:-d|--decode)[^|]*\|\s*(?:ba|z)?sh\b|\biex\s*\(\s*(?:irm|iwr|Invoke-WebRequest)")


_SEC_BIDI = re.compile("[\u202a-\u202e\u2066-\u2069\U000e0000-\U000e007f]")


# The three subdivision flags (England, Scotland, Wales): U+1F3F4, the tags spelling
# gbeng/gbsct/gbwls, U+E007F (UTS #51, ED-14a). Only these exact spellings are exempt: a
# tag_spec may be any run of U+E0020-E007E, so "black flag + any tags" could carry text.
_SEC_FLAG_TAGS = re.compile("\U0001F3F4\U000E0067\U000E0062(?:\U000E0065\U000E006E\U000E0067"
                            "|\U000E0073\U000E0063\U000E0074|\U000E0077\U000E006C\U000E0073)\U000E007F")


# `docker run` options that take their value as the NEXT argument (`docker run --help`).
# Without them the value of `-e NAME` was read as the image (audit externe 2026-10-08).
_DOCKER_VALUE_FLAGS = frozenset("""-a -c -e -h -l -m -p -u -v -w --add-host --annotation --attach
    --blkio-weight --blkio-weight-device --cap-add --cap-drop --cgroup-parent --cgroupns --cidfile
    --cpu-period --cpu-quota --cpu-rt-period --cpu-rt-runtime --cpu-shares --cpus --cpuset-cpus
    --cpuset-mems --device --device-cgroup-rule --device-read-bps --device-read-iops
    --device-write-bps --device-write-iops --dns --dns-option --dns-search --domainname
    --entrypoint --env --env-file --expose --gpus --group-add --health-cmd --health-interval
    --health-retries --health-start-interval --health-start-period --health-timeout --hostname
    --ip --ip6 --ipc --isolation --kernel-memory --label --label-file --link --link-local-ip
    --log-driver --log-opt --mac-address --memory --memory-reservation --memory-swap
    --memory-swappiness --mount --name --net --network --network-alias --oom-score-adj --pid
    --pids-limit --platform --publish --pull --restart --runtime --security-opt --shm-size
    --stop-signal --stop-timeout --storage-opt --sysctl --tmpfs --ulimit --user --userns --uts
    --volume --volume-driver --volumes-from --workdir""".split())


def _docker_image(args: list[str]) -> str:
    """The image of `docker run ...`: the first argument that is neither an option nor its value."""
    rest = args[args.index("run") + 1:]
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--":
            return rest[i + 1] if i + 1 < len(rest) else ""
        if a.startswith("-"):
            i += 2 if (a in _DOCKER_VALUE_FLAGS and "=" not in a) else 1
            continue
        return a
    return ""


def _hook_commands(hooks) -> list[str]:
    """The `command` of every command hook in a hooks object (settings or hooks/hooks.json)."""
    if not isinstance(hooks, dict):
        return []
    return [str(h.get("command", "")) for groups in hooks.values() if isinstance(groups, list)
            for g in groups if isinstance(g, dict) and isinstance(g.get("hooks"), list)
            for h in g["hooks"] if isinstance(h, dict) and h.get("type", "command") == "command"]


def _flag_values(command: str, flags: tuple[str, ...]) -> list[str]:
    """The arguments given to one of `flags` in a shell command: `--f a b`, `--f=a`."""
    try:
        toks = shlex.split(command)
    except ValueError:
        toks = command.split()
    out, i = [], 0
    while i < len(toks):
        t = toks[i]
        if any(t.startswith(f + "=") for f in flags):
            out.append(t.split("=", 1)[1])
        elif t in flags:
            i += 1
            while i < len(toks) and not toks[i].startswith("-"):
                out.append(toks[i])
                i += 1
            continue
        i += 1
    return out


_SEC_PINNED_REF = re.compile(r"^(?:[0-9a-f]{7,40}|v?\d[\w.+-]*)$")   # a commit, or a version-shaped tag
_SEC_SCOPED_RULE = re.compile(r"^[A-Za-z_][\w*-]*\(.*\)$")


def _split_rules(value: str) -> list[str]:
    """`Bash,Edit(x),Read` -> its rules, commas inside parentheses kept."""
    out, depth, cur = [], 0, ""
    for ch in value:
        depth += (ch == "(") - (ch == ")")
        if ch in ", " and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return [r for r in out + [cur] if r]


def _git_ref(spec: str) -> str:
    """The ref of a `git+URL@ref` source: after the last '@' of the path, past the host, so
    `git+ssh://git@host/x` (user, no ref) has none and `@feature/orders`, a ref holding '/',
    is named whole (external audit 4, se-01b)."""
    url = spec.split("#", 1)[0]
    m = re.match(r"git\+[\w.+-]+://[^/]*(.*)$", url)
    path = m.group(1) if m else url
    return path.rsplit("@", 1)[1].rstrip("/") if "@" in path else ""


def _git_may_track(root: Path, rel: str) -> bool:
    """Whether git may track `rel`. Only a clear "not tracked" or "not a repository" answers
    False; git missing or failing otherwise keeps the stricter grade (repo.git_tracked)."""
    return git_tracked(root, rel) in ("tracked", "unknown")


_SEC_ZW = re.compile("[\u200b\u2060]|(?<!^)\ufeff")


# What a package runner fetches is named by `--package` / `-p` (npx, bunx, pnpm dlx, yarn dlx)
# or by `--from` and `--with` (uvx), else by its first argument that is neither an option nor
# the value of one. Which options take their value as the next argument is each runner's own
# list, read on 2026-12-23:
# - npx: the settings npm does not type as Boolean (docs.npmjs.com, cli/v11/using-npm/config:
#   104 of 181 besides `package`), the shorthands that resolve to one, and npx's own `--shell`.
#   npx skips that value itself ("value will be next argument, skip over it", bin/npx-cli.js
#   of npm/cli). An option npm does not know is a switch for it, and takes nothing.
# - uvx: `uv tool run` (docs.astral.sh/uv, reference/cli). `-p` is a Python version there.
# - bunx (bun.sh, docs/cli/bunx), pnpm dlx and pnpx (pnpm.io, cli/dlx and pnpm-cli, where
#   `-w` is the switch `--workspace-root`), yarn dlx: their pages list few; the five npm-style
#   names are kept for them, harmless where a runner does not know them.
_SEC_NPX_VALUE_OPTIONS = frozenset(
    ["--" + n for n in """
    _auth access allow-directory allow-file allow-git allow-remote allow-scripts also
    audit-level auth-type before ca cache cache-max cache-min cafile call cert cidr cpu
    depth diff diff-dst-prefix diff-src-prefix diff-unified editor expect-result-count
    expires fetch-retries fetch-retry-factor fetch-retry-maxtimeout fetch-retry-mintimeout
    fetch-timeout git globalconfig heading https-proxy include init-author-email
    init-author-name init-author-url init-license init-module init-type init-version
    initauthoremail initauthorname initauthorurl initlicense initmodule initversion
    install-strategy key libc local-address location lockfile-version loglevel logs-dir
    logs-max maxsockets message min-release-age min-release-age-exclude name node-gyp
    node-options noproxy omit only orgs orgs-permission os otp pack-destination packages
    packages-and-scopes-permission password prefix preid provenance-file proxy registry
    replace-registry-host save-prefix sbom-format sbom-type scope scopes script-shell
    searchexclude searchlimit searchopts searchstaleness shell tag tag-version-prefix
    token-description umask user-agent userconfig viewer which workspace
    """.split()] + ["-c", "-C", "-L", "-m", "-w", "--reg", "--enjoy-by", "--shell"])
_SEC_NPM_STYLE_VALUE_OPTIONS = frozenset({
    "--registry", "--cache", "--userconfig", "--prefix", "--node-options"})
_SEC_RUNNER_VALUE_OPTIONS = {
    "npx": _SEC_NPX_VALUE_OPTIONS,
    "bunx": _SEC_NPM_STYLE_VALUE_OPTIONS | {"--cwd", "--env-file", "--minimum-release-age"},
    "pnpm": _SEC_NPM_STYLE_VALUE_OPTIONS | {
        "--allow-build", "--minimum-release-age", "--minimum-release-age-exclude", "--cpu", "--os",
        "--libc", "-C", "--dir", "--workspace-packages", "--env-file"},
    "yarn": _SEC_NPM_STYLE_VALUE_OPTIONS,
    "uvx": frozenset("""
    --allow-insecure-host --trusted-host --build-constraints --build-constraint -b --cache-dir
    --color --config-file --config-setting --config-settings -C --config-settings-package
    --constraints --constraint -c --default-index --directory --env-file --exclude-newer
    --exclude-newer-package --extra-index-url --find-links -f --fork-strategy --index
    --index-strategy --index-url -i --keyring-provider --link-mode --no-binary-package
    --no-build-isolation-package --no-build-package --no-sources-package --overrides --override
    --prerelease --prerelease-package --project --python -p --python-platform --refresh-package
    --reinstall-package --resolution --tls-ca-store --torch-backend --upgrade-group
    --upgrade-package -P --with-editable --with-requirements""".split()),
}
_SEC_RUNNER_VALUE_OPTIONS["pnpx"] = _SEC_RUNNER_VALUE_OPTIONS["pnpm"]


def _uv_requirements(value: str) -> list[str]:
    """The requirements one `uvx --with` value names, split where uv splits it.

    "A comma-separated string of requirements, e.g., `"flask,anyio"`, that takes extras into
    account (i.e., treats `"psycopg[binary,pool]"` as a single requirement)", and a comma
    before a version operator stays, "as in: `requests>=2.1,<3`" (uv, crates/uv-cli/src/comma.rs,
    read 2026-12-23). Split on every comma, the pinned `httpx[http2,socks]==0.27.0` was reported
    as an unpinned package named `httpx[http2` (external audit, second pass, 2026-12-23).
    """
    out, depth, start = [], 0, 0
    for i, ch in enumerate(value):
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0 and value[i + 1:].lstrip()[:1] not in ("!", "=", "<", ">", "~"):
            out.append(value[start:i].strip())
            start = i + 1
    out.append(value[start:].strip())
    return [r for r in out if r]


def _runner_fetches(runner: str, args: list[str]) -> list[str]:
    """The package specs a runner command fetches, in the order the command names them.

    `npx --package shop-mcp@1.4.2 shop-cli` fetches `shop-mcp@1.4.2` and runs its `shop-cli`;
    `uvx --from shop-mcp==1.4.2 shop-cli` likewise; `uvx --with extra shop-mcp` fetches both,
    and `--with a,b` names two (_uv_requirements). `--package` names one: npm separates
    nothing at a comma.
    """
    uvx = runner == "uvx"
    naming = ("--from", "--with", "-w") if uvx else ("--package", "-p")
    valued = _SEC_RUNNER_VALUE_OPTIONS.get(runner, _SEC_NPM_STYLE_VALUE_OPTIONS)
    named: list[str] = []
    first, has_from, i = "", False, 0
    while i < len(args):
        a = args[i]
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if a == "--":                      # what follows is the command, whatever it looks like
            first = nxt
            break
        if not a.startswith("-"):
            if a == "dlx" and runner in ("pnpm", "yarn"):
                i += 1
                continue
            first = a
            break
        opt, eq, val = a.partition("=")
        if opt in naming:
            named += _uv_requirements(val if eq else nxt) if uvx and opt != "--from" else [val if eq else nxt]
            has_from = has_from or opt == "--from"
            i += 1 if eq else 2
            continue
        i += 2 if not eq and opt in valued and nxt and not nxt.startswith("-") else 1
    if uvx:
        return [s for s in named + ([] if has_from else [first]) if s]
    return [s for s in (named or [first]) if s]


_SEC_COMMAND_LINE_MAX = 20_000     # characters; past it a line is minified or generated


_SEC_KEY_NAME = re.compile(r"(?:^|_)(?:API_?KEY|TOKEN|SECRET|PASSWORD|PASSWD|PRIVATE_KEY)$", re.I)


def _sec(report: Report, level: str, check: str, message: str, where: Path) -> None:
    report.add(check, SECURITY_GRADE[level], f"Security ({level}): {message}", str(where))


def check_security(ctx: AuditContext, report: Report) -> None:
    """What the configuration lets run, reach or leak - not whether it parses.

    The other checks read the shape of permissions, hooks and MCP servers; this one reads
    what a valid shape allows. The lists come from the docs (permission-modes: the "broad
    allow rules that grant arbitrary code execution" auto mode drops) and from the MCP and
    hooks security sections. Grades: high = ERROR, medium = WARN, whatever the profile.
    """
    root = ctx.root
    # 1. Settings: allow rules, additional directories, env secrets, hook and status commands.
    for rel in (f"{ctx.claude_dir}/settings.json", f"{ctx.claude_dir}/settings.local.json"):
        path = root / rel
        if not os.path.isfile(path):
            continue
        try:
            data = load_json(path)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        perms = data.get("permissions") if isinstance(data.get("permissions"), dict) else {}
        # settings.json is shared by design; settings.local.json only when git tracks it.
        shared = not rel.endswith("settings.local.json") or _git_may_track(root, rel)
        # Git missing or refusing (dubious ownership): the stricter grade stays, but the message
        # does not state a reach git never confirmed (external audit 4, se-00b).
        reach = ("for everyone this file reaches" if not rel.endswith("settings.local.json")
                 or git_tracked(root, rel) == "tracked" else
                 "for everyone this file reaches if git tracks it (git could not answer)")
        for rule in [r for r in as_list(perms.get("allow")) if isinstance(r, str)]:
            r = rule.strip()
            if _SEC_BLANKET.match(r) and rel.endswith("settings.local.json") and not shared:
                # "Project local | .claude/settings.local.json | You, in this one project only"
                # (settings): untracked, it reaches no one else (audit externe 2026-10-08).
                _sec(report, "medium", "50-security-broad-allow",
                     f"allow rule '{rule}' in '{rel}' approves every shell command without a "
                     "prompt in your own sessions of this project (a personal file git does not "
                     "track). Auto mode drops it as a rule that grants arbitrary code execution "
                     "(permission-modes).", path)
            elif _SEC_BLANKET.match(r):
                _sec(report, "high", "50-security-broad-allow",
                     f"allow rule '{rule}' in '{rel}' approves every shell command without a "
                     f"prompt, {reach}. Auto mode drops it as a rule that "
                     "grants arbitrary code execution (permission-modes).", path)
            # `Agent` is not here: sub-agents start without any allow rule in default and
            # dontAsk modes, so a bare `Agent` allow opens nothing - 42-permissions-rule says
            # it has no effect (claude -p on 2.1.295, 2026-10-09; none of the 20 repositories
            # measured keeps one). Auto mode still drops it (permission-modes).
            elif _SEC_INTERP.match(r) or _SEC_PKG_RUN.match(r) or r in ("Monitor", "Monitor(*)"):
                _sec(report, "medium", "50-security-broad-allow",
                     f"allow rule '{rule}' in '{rel}' runs arbitrary code without a prompt (an "
                     "interpreter, a package-manager run or Monitor): auto mode drops it "
                     "for that reason. Narrow it to the exact commands (permission-modes).", path)
            elif r in ("WebFetch", "WebFetch(domain:*)"):
                _sec(report, "medium", "50-security-broad-allow",
                     f"allow rule '{rule}' in '{rel}' fetches any URL without a prompt: every "
                     "host is reachable. Allow the domains you need (permissions).", path)
        for d in [x for x in as_list(perms.get("additionalDirectories")) if isinstance(x, str)]:
            # posixpath, not os.path: on Windows ntpath turns '../x' back into '..\\x'.
            s, n = d.strip(), posixpath.normpath(d.strip().replace("\\", "/"))
            # The message names the case it found: it listed all three for every entry.
            where = ("the filesystem root" if s == "/" else
                     "a whole home" if s in ("~", "~/", "$HOME", "${HOME}") else
                     "a directory outside the project" if n == ".." or n.startswith("../") else "")
            if where:
                _sec(report, "medium", "50-security-directories",
                     f"additionalDirectories '{d}' in '{rel}' extends Claude's working boundary "
                     f"to {where} (security).", path)
        env = data.get("env") if isinstance(data.get("env"), dict) else {}
        for key, val in env.items():
            if not isinstance(val, str) or "${" in val:
                continue
            if SECRET_LITERAL_RE.search(val):
                _sec(report, "high", "50-security-secret",
                     f"env.{key} in '{rel}' holds what looks like a literal credential, in a "
                     "settings file. Keep it in the environment, not in the file - and rotate "
                     "it if the file was ever committed.", path)
            elif _SEC_KEY_NAME.search(key) and len(val) >= 16 and re.search(r"\d", val) \
                    and not re.search(r"(?i)your|example|xxx|changeme|placeholder|<|dummy|test", val):
                _sec(report, "medium", "50-security-secret",
                     f"env.{key} in '{rel}' is named like a credential and holds a literal value. "
                     "If it is one, move it out of the file.", path)
        # Only what executes: the `command` of command hooks. The whole hooks object was
        # searched, and a `prompt` hook telling the model to block `curl … | bash` read as
        # one that runs it (seventh public sample, 2026-09-27).
        blobs = _hook_commands(data.get("hooks"))
        blobs.append(str((data.get("statusLine") or {}).get("command", ""))
                     if isinstance(data.get("statusLine"), dict) else "")
        if any(_SEC_REMOTE_EXEC.search(b) for b in blobs):
            _sec(report, "high", "50-security-remote-exec",
                 f"a hook or the status line in '{rel}' downloads code and runs it (a `curl | sh` "
                 "shape): it executes with your full user permissions on every event, and what "
                 "it runs is whatever the server returns that day (hooks, security).", path)
        # Sandbox keys the documentation says weaken it. Low: each has a documented use (an
        # unprivileged container, a MITM proxy on macOS, localhost servers on macOS, every Unix
        # socket) that a file cannot show.
        # `allowAppleEvents`, `filesystem.disabled` and `allowNestedUserNamespaces` are "User or
        # managed": in a project file they are ignored ("which a repository can't turn on",
        # sandboxing, of allowNestedUserNamespaces), which 24-settings-scope already reports, so
        # this check says nothing of them (catch-up audit of 0.28.0, B-00).
        # The last item says whether sandboxing's table "Repository settings under an
        # admin-required sandbox" names the key: there Claude Code ignores a repository's `true`
        # (settings.json and settings.local.json alike), and the message must say so, since the
        # audit cannot see managed settings (external audit of 0.28.0, A-03).
        box = data.get("sandbox") if isinstance(data.get("sandbox"), dict) else {}
        net = box.get("network") if isinstance(box.get("network"), dict) else {}
        for key, value, source, admin_ignores in (
                ("enableWeakerNestedSandbox", box.get("enableWeakerNestedSandbox"),
                 "\"This reduces security; use it only when the outer container already provides "
                 "the isolation you need\" (settings-reference)", True),
                ("enableWeakerNetworkIsolation", box.get("enableWeakerNetworkIsolation"),
                 "\"This reduces security by opening a potential data exfiltration path through "
                 "the trust service\" (settings-reference)", True),
                ("network.allowAllUnixSockets", net.get("allowAllUnixSockets"),
                 "\"Each one weakens the sandbox\" (sandboxing, Keep developers from widening the policy)", True),
                ("network.allowLocalBinding", net.get("allowLocalBinding"),
                 "\"Each one weakens the sandbox\" (sandboxing, Keep developers from widening the policy)", True)):
            if value is True:
                _sec(report, "low", "50-security-sandbox-weakened",
                     f"'sandbox.{key}: true' in '{rel}' is documented to weaken the sandbox, "
                     + (reach if shared else "in your own sessions of this project") + f": {source}. "
                     + ("Under an admin-required sandbox (managed settings or `--settings`) Claude "
                        "Code ignores this `true` in a repository's files (sandboxing); the audit "
                        "cannot see managed settings. " if admin_ignores else "")
                     + "If a container or another boundary is why it is set, exempt "
                     "50-security-sandbox-weakened for this file in .claude/audit.local.json with "
                     "that reason: the exemption covers every key of this check in the file, "
                     "including one added later.", path)
    # 1b. A plugin's hooks/hooks.json: "Claude Code merges whatever you declare with
    # hooks/hooks.json when that file exists" (plugins-reference). Hooks inline in
    # plugin.json stay unread here, as hooks-anatomy.md declares.
    if ctx.layout == "plugin":
        path = root / "hooks" / "hooks.json"
        try:
            data = load_json(path) if os.path.isfile(path) else None
        except (OSError, ValueError):
            data = None
        if isinstance(data, dict) and any(_SEC_REMOTE_EXEC.search(b) for b in _hook_commands(data.get("hooks"))):
            _sec(report, "high", "50-security-remote-exec",
                 "a hook in 'hooks/hooks.json' downloads code and runs it (a `curl | sh` shape): "
                 "it executes with the full user permissions of everyone who installs the plugin, "
                 "and what it runs is whatever the server returns that day (hooks, security).", path)
    # 2. MCP servers: unpinned packages, plain http, download-and-run.
    for path in (root / ".mcp.json",):
        if not os.path.isfile(path):
            continue
        try:
            servers = as_dict(as_dict(load_json(path)).get("mcpServers"))
        except (OSError, ValueError):
            continue
        for srv, conf in sorted(servers.items()):
            if not isinstance(conf, dict):
                continue
            cmd = str(conf.get("command", ""))
            args = [str(a) for a in as_list(conf.get("args")) if isinstance(a, (str, int))]
            # What follows an option that takes a value is that value, not the package:
            # `npx --registry https://npm.shop.example shop-mcp@1.4.2` was reported as running
            # the unpinned package 'https://npm.shop.example'.
            runner = os.path.basename(cmd)
            if runner in ("npx", "bunx", "pnpx") or (runner in ("pnpm", "yarn") and args[:1] == ["dlx"]):
                loose = [s for s in _runner_fetches(runner, args) if not s.startswith((".", "/"))
                         and ("@" not in s[1:] or s.endswith("@latest"))]
                if loose:
                    _sec(report, "medium", "50-security-mcp-unpinned",
                         f"MCP server '{srv}' runs '{loose[0]}' through {runner} with no pinned "
                         "version: each start may fetch different code than the one you "
                         "reviewed. Pin a version (package@x.y.z).", path)
            # uv: "To run a tool at a specific version, use `command@<version>`" and "the `@`
            # syntax cannot be used for anything other than an exact version" (docs.astral.sh/uv,
            # guides/tools) - except `@latest`, which asks for the newest.
            # A git source is another matter: `git+URL@master` "pull[s] the latest commit from
            # a specific named branch" (same guide), so its '@' pins nothing by itself.
            elif runner == "uvx":
                for spec in _runner_fetches(runner, args):
                    if spec.startswith("git+"):
                        ref = _git_ref(spec)
                        if ref and _SEC_PINNED_REF.match(ref):
                            continue
                        _sec(report, "medium", "50-security-mcp-unpinned",
                             f"MCP server '{srv}' runs '{spec}' through uvx with "
                             + (f"the git ref '{ref}', neither a commit hash nor a version tag" if ref
                                else "no git ref")
                             + ": a branch \"pull[s] the latest commit\" (uv, guides/tools), so each "
                             "start may run code you did not review. Pin a commit (git+URL@<commit>).", path)
                        break
                    if "==" not in spec and not spec.startswith((".", "/")) \
                            and ("@" not in spec[1:] or spec.endswith("@latest")):
                        _sec(report, "medium", "50-security-mcp-unpinned",
                             f"MCP server '{srv}' runs '{spec}' through uvx with no pinned version "
                             "(package==x.y.z or package@x.y.z).", path)
                        break
            elif runner == "docker" and "run" in args:
                img = _docker_image(args)
                img = "" if img.startswith("/") else img
                if img and (":" not in img.split("/")[-1] or img.endswith(":latest")) and "@sha256" not in img:
                    _sec(report, "medium", "50-security-mcp-unpinned",
                         f"MCP server '{srv}' runs the image '{img}' with no pinned tag.", path)
            url = str(conf.get("url", ""))
            if url.startswith("http://") and not re.match(r"http://(localhost|127\.0\.0\.1|\[::1\])(:|/|$)", url):
                _sec(report, "medium", "50-security-mcp-http",
                     f"MCP server '{srv}' is reached over plain http ({url.split('?')[0]}): "
                     "requests, tokens and tool results travel unencrypted.", path)
            if _SEC_REMOTE_EXEC.search(" ".join([cmd] + args)):
                _sec(report, "high", "50-security-remote-exec",
                     f"MCP server '{srv}' downloads code and runs it at start.", path)
    # 3. `claude -p` runs that believe they are sandboxed. `--allowedTools` "Tools that execute
    # without prompting ... To restrict which tools are available, use --tools instead", and a
    # scoped `--disallowedTools` rule "leaves the tool available" (cli-reference). A harness
    # that isolates with those alone leaves every other tool reachable - measured by a
    # colleague session on 2.1.283: 147 of 257 runs called a tool outside the list.
    # `.claude/` by name, not CLAUDE_DIR: in a plugin that is the whole repository, and the
    # check read its own message in audit.py.
    scripts = [p for d in (root / ".github" / "workflows", root / "scripts", root / "bin", root / ".claude")
               if os.path.isdir(d) for p in readable_files(config_walk(d, "*"))
               if os.path.isfile(p) and p.suffix in (".yml", ".yaml", ".sh", ".py", ".js", ".ts", ".mjs", "")
               and hand_written(p)]
    for p in scripts:
        try:
            t = read_lenient(p)
        except (OSError, UnicodeDecodeError):
            continue
        # Not a generated line: searched in the whole text, a minified line of 2 MB naming
        # `claude` 4,000 times took 44 s (measured on 0.39.0). The limit is on a line as it is
        # written: applied after the continuations were joined, a readable command over many
        # short lines lost its finding past 20,000 characters in all.
        t = "\n".join("" if len(ln) > _SEC_COMMAND_LINE_MAX else ln for ln in t.split("\n"))
        # One command over several lines (`\` continuations, as in best-practices) is one line here.
        t = re.sub(r"\\\r?\n", " ", t)
        for line_text in t.split("\n"):
            # `claude`, then `-p` further on the line: two searches, each read once.
            named = re.search(r"\bclaude\b", line_text)
            if not named or not re.search(r"\s(?:-p|--print)\b", line_text[named.end():]):
                continue
            if not re.search(r"--(?:allowedTools|allowed-tools|disallowedTools|disallowed-tools)\b", line_text) \
                    or re.search(r"--(?:tools|restricted)\b", line_text):   # --bare skips discovery, keeps the tools
                continue
            # dontAsk "auto-denies every tool call that would otherwise prompt you" (permission-modes);
            # `--permission-prompts none`: "Claude Code denies them instead" (cli-reference).
            if re.search(r"--permission-mode[=\s]+[\"']?dontAsk\b", line_text) \
                    or re.search(r"--permission-prompts[=\s]+[\"']?none\b", line_text):
                continue
            # A bare name in --disallowedTools "removes the matching tools from Claude's context";
            # only a scoped rule "leaves the tool available" (cli-reference).
            allowed = re.search(r"--(?:allowedTools|allowed-tools)\b", line_text)
            # A rule has a rule's shape (`Bash(rm *)`): the prompt that follows a bare name is not one.
            scoped = [v for v in _flag_values(line_text, ("--disallowedTools", "--disallowed-tools"))
                      if any(_SEC_SCOPED_RULE.match(x.strip()) for x in _split_rules(v))]
            if allowed:
                _sec(report, "medium", "50-security-headless-isolation",
                     f"'{p.relative_to(root)}' runs `claude -p` with --allowedTools and no --tools: "
                     "--allowedTools approves calls, it does not remove tools - \"to restrict which "
                     "tools are available, use --tools\" (cli-reference), --permission-mode dontAsk "
                     "to deny every call it does not approve (permission-modes), or --restricted for "
                     "an evaluation harness.", p)
                break
            if scoped:
                _sec(report, "medium", "50-security-headless-isolation",
                     f"'{p.relative_to(root)}' runs `claude -p` with a scoped --disallowedTools rule "
                     f"('{scoped[0]}') and no --tools: a scoped rule \"leaves the tool available and "
                     "denies only calls that match\" (cli-reference). A bare tool name removes the "
                     "tool; --tools restricts which tools are available.", p)
                break
    # 4. Hidden characters in what the model reads.
    read_files = [root / n for n in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md") if os.path.isfile(root / n)]
    for d in ((root / ctx.claude_dir) if ctx.layout == "project" else root / ctx.skills_dir, root / ctx.agents_dir,
              root / "commands", root / "hooks"):
        if os.path.isdir(d):
            read_files += [p for p in readable_files(config_walk(d, "*"))
                    if p.suffix in (".md", ".sh", ".py", ".js", ".json", ".mdc")]
    for p in sorted(set(read_files)):
        try:
            # Leniently, like every file Claude Code is given: read strictly, one byte that
            # is not UTF-8 hid a U+202E in the same file from this check, without a word
            # (external audit, 2026-12-23).
            t = read_lenient(p)
        except (OSError, UnicodeDecodeError):
            continue
        t = _SEC_FLAG_TAGS.sub("", t)      # a visible flag emoji, not hidden text
        m = _SEC_BIDI.search(t)
        if m:
            _sec(report, "high", "50-security-hidden-unicode",
                 f"'{p.relative_to(root)}' contains U+{ord(m.group(0)):04X}, a bidirectional or tag "
                 "character: invisible in an editor, read by the model. It is how instructions "
                 "are hidden in rules files.", p)
        elif _SEC_ZW.search(t):
            m = _SEC_ZW.search(t)
            # low: 9 findings in 5 of 600 repositories, some of them a reference that
            # documents the byte-order mark - below the 90% bar set before measuring.
            _sec(report, "low", "50-security-hidden-unicode",
                 f"'{p.relative_to(root)}' contains U+{ord(m.group(0)):04X}, a zero-width character: "
                 "usually a copy-paste artefact, sometimes a hiding place.", p)
