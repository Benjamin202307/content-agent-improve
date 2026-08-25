import unittest
from unittest import mock

from api import hot_radar
from api.hot_radar import HotRadarError


def _fake_fetch_json(url, **kwargs):
    """按 URL 路由返回各源的假数据，避免测试触网。"""
    if "hf-mirror.com" in url:
        return [
            {"id": "org/model-a", "trendingScore": 1360, "downloads": 1040000, "likes": 500},
            {"id": "org/model-b", "trendingScore": 675, "downloads": 3000, "likes": 20},
        ]
    if "hn.algolia.com" in url:
        return {"hits": [
            {"title": "How Europe is killing makers", "points": 540, "num_comments": 230,
             "url": "https://example.com/a", "objectID": "1"},
            {"title": "Ask HN: something", "points": 120, "num_comments": 80,
             "url": None, "objectID": "2"},
        ]}
    if "top.baidu.com" in url:
        return {"data": {"cards": [{"content": [{"content": [
            {"word": "热点甲", "hotScore": 7808612, "rawUrl": "https://baidu/a"},
            {"word": "热点乙", "hotScore": 100, "rawUrl": "https://baidu/b"},
        ]}]}]}}
    if "api.ithome.com" in url:
        return {"newslist": [
            {"title": "IT新闻甲", "hitcount": 30000, "commentcount": 600, "url": "https://ithome/a"},
            {"title": "IT新闻乙", "hitcount": 500, "commentcount": 10, "url": "https://ithome/b"},
        ]}
    if "uapis.cn" in url:
        return {"list": [
            {"title": "平台热点甲", "hot_value": 5120000, "url": None},
            {"title": "平台热点乙", "hot_value": 100, "url": None},
        ]}
    if "api.github.com" in url:
        return {"items": [
            {"full_name": "org/repo", "stargazers_count": 1517,
             "description": "a repo", "html_url": "https://github.com/org/repo"},
        ]}
    return None


class HotRadarTests(unittest.TestCase):
    def tearDown(self):
        hot_radar._cache["ts"] = 0.0
        hot_radar._cache["data"] = None

    def test_collect_all_groups_and_sources(self):
        with mock.patch.object(hot_radar, "fetch_json", side_effect=_fake_fetch_json):
            data = hot_radar.collect_all(limit=2)

        self.assertEqual(data["source"], "hot-radar")
        self.assertEqual(data["failed"], [])

        groups = {g["key"]: g for g in data["groups"]}
        self.assertEqual(set(groups), {"ai_trend", "cn", "tech"})

        # 国内热点含 7 个 uapis 平台 + 百度 + IT之家
        cn_source_keys = [s["key"] for s in groups["cn"]["sources"]]
        self.assertEqual(
            cn_source_keys,
            ["baidu", "ithome", "weibo", "zhihu", "douyin", "bilibili", "xiaohongshu"],
        )

        # 条目带 rank + hot_label，且百度热度按「万」格式化
        baidu = groups["cn"]["sources"][0]
        self.assertEqual(baidu["items"][0]["rank"], 1)
        self.assertEqual(baidu["items"][0]["hot_label"], "780.9万")
        self.assertEqual(baidu["items"][0]["url"], "https://baidu/a")

    def test_hn_url_fallback(self):
        with mock.patch.object(hot_radar, "fetch_json", side_effect=_fake_fetch_json):
            items = hot_radar.src_hn(limit=5)
        # 无 url 的 HN 条目回退到 HN 详情页
        self.assertEqual(items[1]["url"], "https://news.ycombinator.com/item?id=2")

    def test_single_source_failure_reported(self):
        def fake(url, **kwargs):
            if "hf-mirror.com" in url:
                return None  # HF 源失败
            return _fake_fetch_json(url, **kwargs)

        with mock.patch.object(hot_radar, "fetch_json", side_effect=fake):
            data = hot_radar.collect_all(limit=2)

        self.assertIn("HuggingFace 镜像", data["failed"])
        groups = {g["key"]: g for g in data["groups"]}
        # HF 失败不影响其余分组
        self.assertIn("cn", groups)

    def test_all_sources_fail_raises(self):
        with mock.patch.object(hot_radar, "fetch_json", return_value=None):
            with self.assertRaises(HotRadarError):
                hot_radar.collect_all(limit=2)

    def test_get_hot_topics_caches(self):
        calls = {"n": 0}

        def fake_collect(limit=5):
            calls["n"] += 1
            return {"date": "2026-08-25", "source": "hot-radar", "groups": [], "failed": []}

        with mock.patch.object(hot_radar, "collect_all", side_effect=fake_collect):
            hot_radar.get_hot_topics()
            hot_radar.get_hot_topics()          # 命中缓存
            self.assertEqual(calls["n"], 1)
            hot_radar.get_hot_topics(force=True)  # 强制刷新
            self.assertEqual(calls["n"], 2)

    def test_wan_formatting(self):
        self.assertEqual(hot_radar._wan(7808612), "780.9万")
        self.assertEqual(hot_radar._wan(540), "540")
        self.assertEqual(hot_radar._wan(None), "")
        self.assertEqual(hot_radar._wan(""), "")


if __name__ == "__main__":
    unittest.main()
