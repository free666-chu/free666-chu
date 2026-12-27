#!/usr/bin/env python3
"""按 GitHub API 生成主页的项目列表，写回 README 的 PROJECTS 区块。"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

USER = os.environ.get("GH_USER", "free666-chu")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
README = os.environ.get("README_PATH", "README.md")
MAX_ROWS = 12
SKIP = {USER.lower()}  # 主页仓库本身不进列表

START = "<!-- PROJECTS:START -->"
END = "<!-- PROJECTS:END -->"

LANG_LABEL = {
    "Python": "Python",
    "C": "C",
    "JavaScript": "JavaScript",
    "TypeScript": "TypeScript",
    "HTML": "HTML",
    "Shell": "Shell",
    "PowerShell": "PowerShell",
    "Batchfile": "Batch",
    "Rust": "Rust",
    "Go": "Go",
    "Java": "Java",
    "C++": "C++",
    "Vue": "Vue",
    "Dockerfile": "Docker",
}


def fetch_repos():
    repos, page = [], 1
    while page <= 5:
        url = (
            f"https://api.github.com/users/{USER}/repos"
            f"?per_page=100&page={page}&sort=pushed&type=owner"
        )
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        if TOKEN:
            req.add_header("Authorization", f"Bearer {TOKEN}")
        req.add_header("User-Agent", f"{USER}-profile-updater")
        with urllib.request.urlopen(req, timeout=30) as resp:
            batch = json.load(resp)
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def pick(repos):
    out = []
    for r in repos:
        if r.get("fork") or r.get("private") or r.get("archived"):
            continue
        if r["name"].lower() in SKIP:
            continue
        out.append(r)
    out.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    return out


def human_time(iso):
    if not iso:
        return ""
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=8)))
    except ValueError:
        return iso[:10]
    now = datetime.now(timezone(timedelta(hours=8)))
    days = (now - t).days
    if days <= 0:
        return "今天"
    if days == 1:
        return "昨天"
    if days < 30:
        return f"{days} 天前"
    if days < 365:
        return f"{days // 30} 个月前"
    return f"{days // 365} 年前"


def cell(text, limit=120):
    text = (text or "").replace("|", "/").replace("\n", " ").strip()
    if not text:
        return "（还没写简介）"
    if len(text) <= limit:
        return text
    cut = max(text.rfind(mark, 0, limit) for mark in ("。", "；"))
    return text[: cut + 1] if cut > limit // 2 else text[: limit - 1] + "…"


def build_table(repos):
    rows = ["| 仓库 | 一句简介 | 语言 | 最近推送 |", "| :--- | :--- | :--- | :--- |"]
    for r in repos[:MAX_ROWS]:
        name = r["name"]
        desc = cell(r.get("description"))
        if r.get("archived"):
            desc += "（已归档）"
        lang = LANG_LABEL.get(r.get("language") or "", r.get("language") or "—")
        rows.append(
            f"| **[{name}]({r['html_url']})** | {desc} | `{lang}` | {human_time(r.get('pushed_at'))} |"
        )
    if len(repos) > MAX_ROWS:
        rows.append("")
        rows.append(f"*表里放前 {MAX_ROWS} 个，其余 {len(repos) - MAX_ROWS} 个在 [仓库列表](https://github.com/{USER}?tab=repositories) 里。*")
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    rows.append("")
    rows.append(f"<sub>列表由仓库自动生成，覆盖于 {stamp}（北京时间）；新仓库推上去后最迟 3 小时出现。</sub>")
    return "\n".join(rows)


def main():
    try:
        repos = pick(fetch_repos())
    except urllib.error.HTTPError as e:
        print(f"GitHub API 返回 {e.code}，中止本次更新", file=sys.stderr)
        return 1

    with open(README, "r", encoding="utf-8") as f:
        text = f.read()

    if START not in text or END not in text:
        print("README 里没找到 PROJECTS 标记，跳过", file=sys.stderr)
        return 1

    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    block = f"{START}\n{build_table(repos)}\n{END}"
    new_text = head + block + tail

    if new_text == text:
        print("内容没变化")
        return 0

    with open(README, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_text)
    print(f"已更新，收录 {min(len(repos), MAX_ROWS)} 个仓库")
    return 0


if __name__ == "__main__":
    sys.exit(main())
