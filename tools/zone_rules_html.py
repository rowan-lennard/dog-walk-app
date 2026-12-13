"""Turns docs/zone-rules.md into a phone-friendly single-page HTML (the artifact copy).
Usage: python3 tools/zone_rules_html.py docs/zone-rules.md out.html"""
import re, sys, html
src = open(sys.argv[1]).read().split("\n")
def inline(s):
    s = html.escape(s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s
out, stack, para = [], [], []   # stack holds list kinds, one per open depth
def close_to(n):
    while len(stack) > n: out.append("</li></%s>" % stack.pop())
def flush():
    if para: out.append("<p>%s</p>" % inline(" ".join(para))); para.clear()
title = "Zone design rules"
for line in src:
    if line.startswith("# "): title = line[2:]; out.append("<h1>%s</h1>" % inline(title)); continue
    if line.startswith("## "): flush(); close_to(0); out.append("<h2>%s</h2>" % inline(line[3:])); continue
    m = re.match(r"^(\s*)(-|\d+\.)\s+(.*)", line)
    if m:
        flush(); depth = len(m.group(1)) // 2 + 1; kind = "ol" if m.group(2)[0].isdigit() else "ul"
        if len(stack) < depth: out.append("<%s>" % kind); stack.append(kind)
        else:
            close_to(depth); out.append("</li>")
        out.append("<li>%s" % inline(m.group(3))); continue
    if line.strip() == "": flush(); continue
    if stack and line.startswith("  "): out.append(" " + inline(line.strip())); continue
    close_to(0); para.append(line.strip())
flush(); close_to(0)
page = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title>
<meta name="claude:search" content="Design rules for how beach dog-rule zones look and behave on a coastal map: where zones go, shapes and cuts, colours and patterns, labels, the headline, and a checklist for adding new beaches. A readable reference page, like a style guide or rulebook.">
<style>
:root{color-scheme:light dark;--bg:#fdfaf2;--ink:#1d2623;--mute:#56605d;--line:#e4dccb;--teal:#0e8a73;--card:#fff}
@media(prefers-color-scheme:dark){:root{--bg:#181d1b;--ink:#eef1ec;--mute:#a8b2ad;--line:#343c39;--teal:#5cc7b0;--card:#1c2321}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:680px;margin:0 auto;padding:20px 18px 60px}h1{font-size:28px;line-height:1.2;margin:8px 0 14px}
h2{font-size:20px;margin:30px 0 8px;padding-top:14px;border-top:1px solid var(--line);color:var(--teal)}
p{margin:10px 0}ul,ol{padding-left:22px;margin:8px 0}li{margin:7px 0}li>ul,li>ol{margin:4px 0}
code{background:var(--card);border:1px solid var(--line);border-radius:5px;padding:1px 5px;font-size:.88em;word-break:break-word}
b{font-weight:700}a{color:var(--teal)}
</style></head><body><main>
%s
</main></body></html>""" % (html.escape(title), "\n".join(out))
open(sys.argv[2], "w").write(page)
