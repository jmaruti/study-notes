#!/usr/bin/env python3
"""Build vi-exercises.html from the three plain-text source files."""
import html, re, sys, pathlib

SRC = pathlib.Path(__file__).parent
OUT = pathlib.Path(sys.argv[1])

def inline(text):
    t = html.escape(text, quote=False)
    return re.sub(r"«(.*?)»", lambda m: "<code>%s</code>" % m.group(1), t)

def strip_tag(title):
    vim = title.endswith("[Vim]")
    return (title[:-5].rstrip() if vim else title), vim

levels = []          # [{name, intro, sections:[{title, vim, intro, ex:[...]}]}]
for f in sorted(SRC.glob("[0-9]-*.txt")):
    lines = f.read_text().split("\n")
    i = 0
    cur_level = cur_sec = cur_ex = None
    target = None      # where the next fenced block / '>' line goes
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("=== "):
            cur_level = {"name": ln[4:].strip(), "intro": [], "sections": []}
            levels.append(cur_level); cur_sec = cur_ex = None
        elif ln.startswith("== "):
            t, vim = strip_tag(ln[3:].strip())
            cur_sec = {"title": t, "vim": vim, "intro": [], "ex": []}
            cur_level["sections"].append(cur_sec); cur_ex = None
        elif ln.startswith("# "):
            t, vim = strip_tag(ln[2:].strip())
            cur_ex = {"title": t, "vim": vim, "goal": "", "steps": [], "blocks": []}
            cur_sec["ex"].append(cur_ex)
        elif ln.startswith("> "):
            (cur_sec or cur_level)["intro"].append(("p", ln[2:]))
        elif ln.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            body = "\n".join(lines[i + 1:j])
            if cur_ex is None:
                (cur_sec or cur_level)["intro"].append(("pre", body))
            else:
                cur_ex["blocks"].append((target, body))
            i = j
        elif ln.startswith("G: "):
            cur_ex["goal"] = ln[3:]
        elif ln.startswith("- "):
            cur_ex["steps"].append(("step", ln[2:]))
        elif ln in ("S:", "O:"):
            target = ln[0]
            # a sample that follows a step is shown inside the step list
            if ln == "S:" and cur_ex["steps"]:
                cur_ex["steps"].append(("pre", None)); target = "STEP"
        elif ln.startswith("R: "):
            cur_ex["blocks"].append(("R", ln[3:]))
        elif ln.startswith("N: "):
            cur_ex["blocks"].append(("N", ln[3:]))
        elif ln.strip():
            raise SystemExit("%s:%d: unparsed line: %r" % (f.name, i + 1, ln))
        i += 1

# fix up STEP-embedded blocks: pair placeholders with the blocks that follow
for L in levels:
    for s in L["sections"]:
        for e in s["ex"]:
            step_blocks = [b for t, b in e["blocks"] if t == "STEP"]
            e["blocks"] = [(t, b) for t, b in e["blocks"] if t != "STEP"]
            out = []
            for kind, val in e["steps"]:
                if kind == "pre":
                    out.append(("pre", step_blocks.pop(0)))
                else:
                    out.append((kind, val))
            e["steps"] = out

# number everything
n = 0
for L in levels:
    for s in L["sections"]:
        s["first"] = n + 1
        for e in s["ex"]:
            n += 1; e["n"] = n
            assert e["goal"], e["title"]
            assert any(k == "step" for k, _ in e["steps"]), e["title"]
        s["last"] = n
TOTAL = n

def pre(body):
    return "<pre><code>%s</code></pre>" % html.escape(body, quote=False)

def badge(vim):
    return ' <span class="badge vim">Vim</span>' if vim else ""

parts = []
for li, L in enumerate(levels):
    lid = "level-" + L["name"].lower()
    first = L["sections"][0]["first"]; last = L["sections"][-1]["last"]
    parts.append('<section class="level" id="%s"><h2 class="level-title">%s <span class="range">Exercises %d&ndash;%d</span></h2>' % (lid, L["name"], first, last))
    for kind, v in L["intro"]:
        parts.append("<p class=\"lead\">%s</p>" % inline(v) if kind == "p" else pre(v))
    for si, s in enumerate(L["sections"]):
        sid = "%s-%d" % (lid, si + 1)
        s["id"] = sid
        parts.append('<h3 class="section-title" id="%s">%s%s <span class="range">%d&ndash;%d</span></h3>' % (sid, inline(s["title"]), badge(s["vim"]), s["first"], s["last"]))
        for kind, v in s["intro"]:
            parts.append("<p class=\"intro\">%s</p>" % inline(v) if kind == "p" else pre(v))
        for e in s["ex"]:
            vim = e["vim"] or s["vim"]
            h = ['<article class="ex" id="ex-%d">' % e["n"]]
            h.append('<h4><span class="num">%d</span> %s%s</h4>' % (e["n"], inline(e["title"]), badge(vim)))
            h.append('<p class="goal"><b>Goal:</b> %s</p>' % inline(e["goal"]))
            samples = [b for t, b in e["blocks"] if t == "S"]
            for b in samples:
                h.append('<div class="label">Sample text</div>' + pre(b))
            h.append('<div class="label">Steps</div><ol class="steps">')
            for kind, v in e["steps"]:
                if kind == "step":
                    h.append("<li>%s" % inline(v))
                else:
                    h.append(pre(v))
            h.append("</ol>")
            outs = [b for t, b in e["blocks"] if t == "O"]
            res = [b for t, b in e["blocks"] if t == "R"]
            if outs or res:
                h.append('<div class="label">Expected result</div>')
                for b in outs:
                    h.append(pre(b))
                for b in res:
                    h.append('<p class="result">%s</p>' % inline(b))
            for t, b in e["blocks"]:
                if t == "N":
                    h.append('<p class="note"><b>Note:</b> %s</p>' % inline(b))
            h.append("</article>")
            parts.append("\n".join(h))
    parts.append("</section>")

toc = ['<nav class="toc" id="contents"><h2>Contents</h2><ol class="toc-levels">']
toc.append('<li><a href="#how-to-use">How to use these exercises</a></li>')
for L in levels:
    lid = "level-" + L["name"].lower()
    toc.append('<li><a href="#%s"><b>%s</b></a> <span class="range">%d&ndash;%d</span><ol>' % (lid, L["name"], L["sections"][0]["first"], L["sections"][-1]["last"]))
    for s in L["sections"]:
        toc.append('<li><a href="#%s">%s</a>%s <span class="range">%d&ndash;%d</span></li>' % (s["id"], inline(s["title"]), badge(s["vim"]), s["first"], s["last"]))
    toc.append("</ol></li>")
toc.append('<li><a href="#cheatsheet">Quick reference</a></li>')
toc.append("</ol></nav>")

vim_count = sum(1 for L in levels for s in L["sections"] for e in s["ex"] if e["vim"] or s["vim"])

HOWTO = """
<section id="how-to-use" class="card howto">
<h2>How to use these exercises</h2>
<p>Work through them in order: each level assumes the one before. Do every exercise in a real terminal, type the keys yourself, and compare the buffer with the <b>Expected result</b>. If it differs, press <code>u</code> (or <code>:e!</code>) and try again.</p>
<h3>Getting the sample text into a file</h3>
<p>Easiest: copy the sample, then in the shell run <code>pbpaste &gt; practice.txt</code> (macOS) or <code>cat &gt; practice.txt</code>, paste, and press <code>Ctrl-D</code>. Then run <code>vi practice.txt</code>. Inside Vim you can also type <code>:set paste</code>, press <code>i</code>, paste, press <code>Esc</code>, then <code>:set nopaste</code>. Some practice files (<code>three.txt</code>, <code>motion.txt</code>, <code>nums.txt</code>, <code>search.txt</code>, <code>app.log</code>, <code>ten.txt</code>) are reused across several exercises; their contents are shown at the start of the section that introduces them.</p>
<h3>Notation</h3>
<table>
<thead><tr><th>Written</th><th>Means</th></tr></thead>
<tbody>
<tr><td><code>dw</code></td><td>Press <code>d</code>, then <code>w</code>. Keys are typed one after another, never together, unless shown with Ctrl.</td></tr>
<tr><td><code>Ctrl-R</code></td><td>Hold Ctrl and press <code>r</code>.</td></tr>
<tr><td><code>Esc</code>, <code>Enter</code>, <code>Tab</code>, <code>Space</code></td><td>Those keys. Commands that start with <code>:</code> <code>/</code> or <code>?</code> always end with <code>Enter</code>.</td></tr>
<tr><td><code>G</code> vs <code>g</code></td><td>Case matters: <code>G</code> is Shift+g.</td></tr>
<tr><td>"cursor on <code>x</code>"</td><td>Where the cursor must be before you start. Columns count from 1.</td></tr>
</tbody>
</table>
<h3>vi or Vim?</h3>
<p>On macOS and most Linux systems the <code>vi</code> command actually starts <b>Vim</b> (Vi IMproved). Classic vi (POSIX vi, nvi, busybox vi) understands only the original commands. Exercises and sections marked <span class="badge vim">Vim</span> use features classic vi does not have; everything else works in both. %d of the %d exercises are Vim-only. Type <code>:version</code> to see which editor you are running.</p>
</section>
"""

CHEAT = """
<section id="cheatsheet" class="card">
<h2>Quick reference</h2>
<table>
<thead><tr><th>Area</th><th>Keys</th></tr></thead>
<tbody>
<tr><td>Quit / save</td><td><code>:q</code> <code>:q!</code> <code>:w</code> <code>:wq</code> <code>:x</code> <code>ZZ</code> <code>ZQ</code></td></tr>
<tr><td>Insert</td><td><code>i</code> <code>a</code> <code>I</code> <code>A</code> <code>o</code> <code>O</code> <code>gi</code> &middot; leave with <code>Esc</code></td></tr>
<tr><td>Move</td><td><code>h j k l</code> <code>w b e ge</code> <code>W B E</code> <code>0 ^ $</code> <code>gg G</code> <code>f t F T ; ,</code> <code>%</code> <code>( ) { }</code> <code>H M L</code></td></tr>
<tr><td>Edit</td><td><code>x X</code> <code>r R</code> <code>s S</code> <code>J</code> <code>~</code> <code>dd D</code> <code>cc C</code> <code>yy Y</code> <code>p P</code> <code>u</code> <code>Ctrl-R</code> <code>.</code></td></tr>
<tr><td>Operators</td><td><code>d c y &gt; &lt; = gu gU g~ gq !</code> + motion or text object</td></tr>
<tr><td>Text objects</td><td><code>iw aw is as ip ap i" a" i( a( i[ i{ it at</code></td></tr>
<tr><td>Search</td><td><code>/pat</code> <code>?pat</code> <code>n N</code> <code>* #</code> <code>gn</code> <code>:noh</code></td></tr>
<tr><td>Substitute</td><td><code>:s/a/b/</code> <code>:%s/a/b/gc</code> <code>&amp;</code> <code>g&amp;</code> flags <code>g c i n e</code></td></tr>
<tr><td>Registers</td><td><code>"a</code> <code>"A</code> <code>"0</code> <code>"1</code>&ndash;<code>"9</code> <code>"_</code> <code>"+</code> <code>:reg</code> <code>Ctrl-R</code> (insert)</td></tr>
<tr><td>Macros</td><td><code>qa &hellip; q</code> <code>@a</code> <code>@@</code> <code>:normal @a</code></td></tr>
<tr><td>Marks / jumps</td><td><code>ma</code> <code>'a</code> <code>`a</code> <code>''</code> <code>`.</code> <code>Ctrl-O</code> <code>Ctrl-I</code></td></tr>
<tr><td>Ex</td><td><code>:g/pat/cmd</code> <code>:v/pat/cmd</code> <code>:m</code> <code>:t</code> <code>:d</code> <code>:j</code> <code>:sort</code> <code>:r !cmd</code> <code>:%!cmd</code></td></tr>
<tr><td>Windows</td><td><code>:sp</code> <code>:vsp</code> <code>Ctrl-W w/h/j/k/l/q/=</code> <code>:only</code> <code>:ls</code> <code>:b</code> <code>:bn</code> <code>:tabnew</code> <code>gt</code></td></tr>
<tr><td>Folds</td><td><code>zf zo zc za zR zM zd zE zj zk</code></td></tr>
</tbody>
</table>
</section>
"""

page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>vi and Vim Exercises</title>
<style>
  :root { --bg:#fafaf7; --fg:#1f2328; --muted:#57606a; --card:#ffffff; --line:#d8dee4; --code:#f3f5f7; --head:#0b3d6b; --link:#0a5bb5; --vim-bg:#e8f1fb; --vim-fg:#0b3d6b; --note-bg:#fff8e6; --note-line:#e8c96a; }
  @media (prefers-color-scheme: dark) { :root { --bg:#0f1419; --fg:#e6e8eb; --muted:#9aa4ae; --card:#161c23; --line:#2b333c; --code:#1d242c; --head:#8cc4ff; --link:#6fb3ff; --vim-bg:#16304a; --vim-fg:#a9d1ff; --note-bg:#2a2414; --note-line:#7a6526; } }
  body { background: var(--bg); color: var(--fg); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; line-height: 1.6; margin: 0; padding: 0 16px; }
  .wrap { max-width: 860px; margin: 0 auto; padding: 32px 0 64px; }
  a { color: var(--link); }
  h1 { font-size: 1.8rem; margin: 0 0 4px; color: var(--head); }
  .subtitle { color: var(--muted); margin: 0 0 24px; }
  h2 { color: var(--head); }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 20px 24px; margin: 0 0 24px; }
  .card h2 { font-size: 1.25rem; margin: 0 0 8px; }
  .card h3 { font-size: 1rem; margin: 18px 0 4px; color: var(--head); }
  .toc { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 20px 24px; margin: 0 0 24px; }
  .toc h2 { font-size: 1.25rem; margin: 0 0 8px; }
  .toc ol { margin: 4px 0; padding-left: 22px; }
  .toc li { margin: 2px 0; }
  .range { color: var(--muted); font-size: 0.8rem; font-weight: 400; white-space: nowrap; }
  .level-title { font-size: 1.6rem; margin: 48px 0 4px; padding-bottom: 6px; border-bottom: 2px solid var(--head); }
  .lead { color: var(--muted); margin: 6px 0 16px; }
  .section-title { font-size: 1.25rem; color: var(--head); margin: 36px 0 6px; }
  .intro { margin: 4px 0 10px; }
  .ex { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 14px 20px 10px; margin: 12px 0; }
  .ex h4 { font-size: 1.05rem; margin: 0 0 6px; color: var(--head); }
  .num { display: inline-block; min-width: 2.2em; padding: 0 6px; margin-right: 4px; border-radius: 4px; background: var(--head); color: var(--card); font-size: 0.85rem; text-align: center; }
  .goal { margin: 4px 0 8px; }
  .label { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); font-weight: 600; margin: 10px 0 2px; }
  .steps { margin: 2px 0 6px; padding-left: 24px; }
  .steps li { margin: 3px 0; }
  .result { margin: 4px 0 8px; }
  .note { background: var(--note-bg); border-left: 3px solid var(--note-line); padding: 6px 10px; margin: 8px 0; font-size: 0.92rem; }
  .badge { display: inline-block; font-size: 0.7rem; font-weight: 600; padding: 1px 7px; border-radius: 10px; vertical-align: middle; letter-spacing: 0.03em; }
  .badge.vim { background: var(--vim-bg); color: var(--vim-fg); border: 1px solid var(--line); }
  pre { background: var(--code); border: 1px solid var(--line); border-radius: 6px; padding: 10px 14px; overflow-x: auto; font-size: 0.85rem; line-height: 1.45; margin: 6px 0; }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
  p code, li code, td code, h4 code, h3 code, a code { background: var(--code); padding: 1px 4px; border-radius: 4px; font-size: 0.88em; }
  table { border-collapse: collapse; width: 100%%; font-size: 0.9rem; margin: 8px 0; }
  th, td { border: 1px solid var(--line); padding: 6px 8px; text-align: left; vertical-align: top; }
  th { background: var(--code); }
  .top { font-size: 0.85rem; }
</style>
</head>
<body>
<div class="wrap">
<p style="margin:0 0 12px;font-size:0.9rem;"><a href="../Master%%20Index.html">&larr; All masters</a></p>
<h1>vi and Vim Exercises</h1>
<p class="subtitle">%d hands-on exercises, from your first <code>:q</code> to macros, regex and a .vimrc. Beginner &rarr; Intermediate &rarr; Advanced.</p>
%s
%s
%s
%s
<p class="top"><a href="#contents">&uarr; Back to contents</a></p>
</div>
</body>
</html>
""" % (TOTAL, "\n".join(toc), HOWTO % (vim_count, TOTAL), "\n".join(parts), CHEAT)

OUT.write_text(page)
print("exercises:", TOTAL, "vim-only:", vim_count)
for L in levels:
    print(" ", L["name"], sum(len(s["ex"]) for s in L["sections"]))
    for s in L["sections"]:
        print("    %-40s %3d-%3d (%d)" % (s["title"], s["first"], s["last"], len(s["ex"])))
