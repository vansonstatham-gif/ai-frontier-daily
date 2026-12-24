#!/usr/bin/env python3
"""抓取海外 AI 前沿资讯：Hacker News 首页 AI 相关热帖 + ArXiv 最新 cs.AI/LG/CL 论文。
英文源走本地代理 127.0.0.1:7890（Clash）。输出 brief/data.json。
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

import requests

PROXIES = {"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"}
UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}
TIMEOUT = 25

AI_KEYWORDS = [
    "ai", "llm", "gpt", "openai", "anthropic", "claude", "gemini", "deepseek",
    "kimi", "qwen", "model", "agent", " machine learning", "neural", "transformer",
    "diffusion", "reasoning", "inference", "gpu", "nvidia", "alignment", "agi",
    "robot", "mcp", "vector", "rag", "fine-tun", "pretrain", "foundation model",
    "multimodal", "voice", "speech", "copilot", "chatbot", "world model",
]


def _get(session, url, timeout=TIMEOUT):
    r = session.get(url, proxies=PROXIES, timeout=timeout)
    r.raise_for_status()
    return r


def fetch_hn(session):
    """首页 100 条里筛 AI 相关，按分数降序取前 15。"""
    r = _get(session, "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=100")
    hits = r.json().get("hits", [])
    out = []
    for h in hits:
        title = h.get("title") or ""
        low = title.lower()
        if any(k in low for k in AI_KEYWORDS):
            out.append({
                "title": title,
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                "points": h.get("points") or 0,
                "comments": h.get("num_comments") or 0,
                "author": h.get("author"),
                "time": h.get("created_at"),
            })
    out.sort(key=lambda x: -x["points"])
    return out[:15]


def _clean(s):
    return re.sub(r"\s+", " ", s).strip() if s else ""


def fetch_arxiv(session):
    """最新 cs.AI / cs.LG / cs.CL 论文，取前 12。"""
    url = (
        "http://export.arxiv.org/api/query?"
        "search_query=cat:cs.AI+OR+cat:cs.LG+OR+cat:cs.CL"
        "&sortBy=submittedDate&sortOrder=descending&max_results=60"
    )
    r = _get(session, url, timeout=35)
    entries = re.findall(r"<entry>(.*?)</entry>", r.text, re.S)
    out = []
    for e in entries:
        title = re.search(r"<title>(.*?)</title>", e, re.S)
        summary = re.search(r"<summary>(.*?)</summary>", e, re.S)
        link = re.search(r"<id>(.*?)</id>", e, re.S)
        pub = re.search(r"<published>(.*?)</published>", e, re.S)
        cats = re.findall(r'category term="([^"]+)"', e)
        out.append({
            "title": _clean(title.group(1)) if title else "",
            "summary": _clean(summary.group(1))[:500] if summary else "",
            "url": _clean(link.group(1)) if link else "",
            "published": pub.group(1) if pub else "",
            "categories": [c for c in cats if c.startswith("cs.")][:3],
        })
    return out[:12]


def main():
    session = requests.Session()
    session.trust_env = False
    session.headers.update(UA)

    data = {"fetched_at": datetime.now(timezone.utc).isoformat(), "hn": [], "arxiv": []}

    for key, fn in (("hn", fetch_hn), ("arxiv", fetch_arxiv)):
        try:
            data[key] = fn(session)
        except Exception as e:  # noqa: BLE001 - 代理偶尔挂，抓取失败要如实记录
            data[f"{key}_error"] = f"{type(e).__name__}: {e}"

    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"HN={len(data['hn'])} ARXIV={len(data['arxiv'])}")
    if "hn_error" in data:
        print("HN_ERROR:", data["hn_error"], file=sys.stderr)
    if "arxiv_error" in data:
        print("ARXIV_ERROR:", data["arxiv_error"], file=sys.stderr)


if __name__ == "__main__":
    main()
