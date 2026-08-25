"""热点雷达 (Hot Radar) — 多源热榜采集，替代已停更的 AIHot。

从多个免登录、免 Key 的公开热榜源并发拉取实时热点，按来源分组返回。
所有源失败即抛 HotRadarError，单个源失败只跳过并在 failed 中标注。

数据源（T1 核心源）：
  AI 趋势   — HuggingFace 镜像 / Hacker News
  国内热点 — 百度热搜 / IT之家 / 微博 / 知乎 / 抖音 / B站 / 小红书
  技术趋势 — GitHub 本周新星

仅用 Python 标准库（urllib + concurrent.futures），无第三方依赖。
"""

from __future__ import annotations

import json
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Any, Callable

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
TIMEOUT = 12
CACHE_TTL_SECONDS = 300


class HotRadarError(RuntimeError):
    """热点雷达全部源均不可用。"""


def fetch_json(url: str, headers: dict | None = None, data: dict | None = None,
               method: str | None = None) -> Any | None:
    """GET/POST 返回解析后的 JSON，失败返回 None。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    if data is not None:
        req.data = json.dumps(data).encode()
        req.add_header("Content-Type", "application/json")
    if method:
        req.method = method
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None


def _wan(value: Any) -> str:
    """把大整数格式化为「x.x万」，小数值原样返回。"""
    if value is None or value == "":
        return ""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return str(value)
    if n >= 10000:
        return f"{n / 10000:.1f}万"
    return str(n)


# ─── 源采集器（每个返回 list[dict] 或 None，item 含 title/hot/hot_label/url/extra） ───

def src_huggingface(limit: int = 5) -> list[dict] | None:
    """HF 镜像 trending models — AI 趋势锚点。"""
    d = fetch_json(f"https://hf-mirror.com/api/models?sort=trendingScore&direction=-1&limit={limit}")
    if not isinstance(d, list) or not d:
        return None
    return [{
        "title": m.get("id", "?"),
        "hot": m.get("trendingScore"),
        "hot_label": f"trend {m.get('trendingScore', '?')}",
        "url": f"https://huggingface.co/{m['id']}" if m.get("id") else None,
        "extra": f"下载 {_wan(m.get('downloads'))} · 赞 {m.get('likes', '?')}",
    } for m in d]


def src_hn(limit: int = 5) -> list[dict] | None:
    """Hacker News 首页（Algolia）。"""
    d = fetch_json(f"https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage={limit}")
    hits = (d or {}).get("hits", [])
    if not hits:
        return None
    out = []
    for h in hits:
        url = h.get("url") or (
            f"https://news.ycombinator.com/item?id={h['objectID']}" if h.get("objectID") else None
        )
        out.append({
            "title": h.get("title", "?"),
            "hot": h.get("points"),
            "hot_label": f"{h.get('points', '?')} pts",
            "url": url,
            "extra": f"{h.get('num_comments', '?')} 评论",
        })
    return out or None


def src_baidu(limit: int = 5) -> list[dict] | None:
    """百度热搜 — 必须 platform=pc，content 在单/双层嵌套间漂移。"""
    d = fetch_json("https://top.baidu.com/api/board?platform=pc&tab=realtime")
    try:
        content = d["data"]["cards"][0]["content"]
        if content and isinstance(content[0], dict) and "content" in content[0]:
            content = content[0]["content"]
        return [{
            "title": i.get("word", "?"),
            "hot": i.get("hotScore"),
            "hot_label": _wan(i.get("hotScore")),
            "url": i.get("rawUrl"),
            "extra": "",
        } for i in content[:limit]]
    except (TypeError, KeyError, IndexError):
        return None


def src_ithome(limit: int = 5) -> list[dict] | None:
    """IT之家 — hitcount/commentcount。"""
    d = fetch_json("https://api.ithome.com/json/newslist/news?r=0")
    items = (d or {}).get("newslist", [])
    if not items:
        return None
    return [{
        "title": i.get("title", "?"),
        "hot": i.get("hitcount"),
        "hot_label": _wan(i.get("hitcount")),
        "url": i.get("url"),
        "extra": f"{i.get('commentcount', '?')} 评论",
    } for i in items[:limit]]


def src_uapis(platform: str, limit: int = 5) -> list[dict] | None:
    """uapis.cn 多平台聚合（微博/知乎/抖音/B站/小红书）。"""
    d = fetch_json(f"https://uapis.cn/api/v1/misc/hotboard?type={platform}")
    items = (d or {}).get("list", []) if isinstance(d, dict) else None
    if not items:
        return None
    out = []
    for i in items[:limit]:
        out.append({
            "title": i.get("title", "?"),
            "hot": i.get("hot_value"),
            "hot_label": _wan(i.get("hot_value")),
            "url": i.get("url") or i.get("link"),
            "extra": "",
        })
    return out or None


def src_github(limit: int = 5) -> list[dict] | None:
    """GitHub 本周新建高 star repo — 增量趋势。"""
    since = (date.today() - timedelta(days=7)).isoformat()
    d = fetch_json(
        f"https://api.github.com/search/repositories"
        f"?q=created:>{since}+stars:>100&sort=stars&order=desc&per_page={limit}"
    )
    items = (d or {}).get("items", [])
    if not items:
        return None
    return [{
        "title": i.get("full_name", "?"),
        "hot": i.get("stargazers_count"),
        "hot_label": f"{i.get('stargazers_count', '?')} ⭐",
        "url": i.get("html_url"),
        "extra": (i.get("description") or "")[:40],
    } for i in items]


# ─── 编排 ───

# (组 key, 组名, [(源 key, 源名, 采集函数)])
T1_GROUPS: list[tuple[str, str, list[tuple[str, str, Callable[[int], list[dict] | None]]]]] = [
    ("ai_trend", "AI 趋势", [
        ("hf", "HuggingFace 镜像", src_huggingface),
        ("hn", "Hacker News", src_hn),
    ]),
    ("cn", "国内热点", [
        ("baidu", "百度热搜", src_baidu),
        ("ithome", "IT之家", src_ithome),
        ("weibo", "微博", lambda limit: src_uapis("weibo", limit)),
        ("zhihu", "知乎", lambda limit: src_uapis("zhihu", limit)),
        ("douyin", "抖音", lambda limit: src_uapis("douyin", limit)),
        ("bilibili", "B站", lambda limit: src_uapis("bilibili", limit)),
        ("xiaohongshu", "小红书", lambda limit: src_uapis("xiaohongshu", limit)),
    ]),
    ("tech", "技术趋势", [
        ("github", "GitHub 本周新星", src_github),
    ]),
]


def collect_all(limit: int = 5) -> dict:
    """并发拉取全部 T1 源，返回分组结构。全部失败抛 HotRadarError。"""
    jobs: list[tuple[str, str, str, str, Callable[[int], list[dict] | None]]] = []
    for gkey, gname, sources in T1_GROUPS:
        for skey, sname, fn in sources:
            jobs.append((gkey, gname, skey, sname, fn))

    def work(job):
        gkey, gname, skey, sname, fn = job
        try:
            return (gkey, gname, skey, sname, fn(limit))
        except Exception:
            return (gkey, gname, skey, sname, None)

    ordered: dict[tuple[str, str], list[tuple[str, str, list[dict]]]] = {}
    failed: list[str] = []
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        for gkey, gname, skey, sname, items in ex.map(work, jobs):
            if items:
                ordered.setdefault((gkey, gname), []).append((skey, sname, items))
            else:
                failed.append(sname)

    if not ordered:
        raise HotRadarError("热点雷达暂无可用的热榜源")

    groups = []
    for (gkey, gname), srcs in ordered.items():
        sources = []
        for skey, sname, items in srcs:
            for idx, it in enumerate(items, 1):
                it["rank"] = idx
            sources.append({"key": skey, "name": sname, "items": items})
        groups.append({"key": gkey, "name": gname, "sources": sources})

    return {
        "date": date.today().isoformat(),
        "source": "hot-radar",
        "groups": groups,
        "failed": failed,
    }


# ─── 带 TTL 缓存的接口入口 ───

_cache_lock = threading.Lock()
_cache: dict[str, Any] = {"ts": 0.0, "data": None}


def get_hot_topics(force: bool = False, limit: int = 5) -> dict:
    """获取热点榜，5 分钟内命中缓存直接返回。"""
    with _cache_lock:
        now = time.time()
        if not force and _cache["data"] is not None and (now - _cache["ts"]) < CACHE_TTL_SECONDS:
            return _cache["data"]

    data = collect_all(limit=limit)  # 全源失败时内部会抛 HotRadarError
    with _cache_lock:
        _cache["ts"] = time.time()
        _cache["data"] = data
    return data


# ─── CLI ───

def _ensure_utf8_stdout() -> None:
    """Windows 控制台默认 GBK，强制 UTF-8 避免中文/emoji 打印崩溃。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass


def main() -> None:
    _ensure_utf8_stdout()
    as_json = "--json" in sys.argv
    try:
        data = collect_all(limit=8)
    except HotRadarError as exc:
        print(str(exc))
        sys.exit(1)

    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    print(f"═══ 热点雷达 · {data['date']} ═══\n")
    for group in data["groups"]:
        print(f"── {group['name']} ──")
        for src in group["sources"]:
            print(f"\n【{src['name']}】")
            for it in src["items"]:
                print(f"  {it['rank']}. {it['title'][:45]} | {it['hot_label']}")
        print()
    if data["failed"]:
        print(f"⚠️ 失败源: {', '.join(data['failed'])}")


if __name__ == "__main__":
    main()
