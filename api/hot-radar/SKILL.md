---
name: hot-radar
description: 热点雷达 — 实时采集国内外28个热榜源(微博/知乎/抖音/百度/HN/GitHub/HuggingFace/IT之家/CSDN等),带热度数值和趋势信号。当用户要"看看今天热点/热榜/热搜/AI趋势/爆款话题/选题灵感",或要分析"最近什么火/什么在上升/值得写什么"时使用本skill。无论用户说"帮我看看热点"、"今天有什么大新闻"、"最近AI圈什么最火"、"找选题"、"热榜收集",都应触发本skill。
version: 1.0.0
---

# 热点雷达 (Hot Radar)

实时拉取国内外热榜,输出带热度数值的排行报告。所有源均为**免登录免Key**,任何能发HTTP请求的AI平台都能直接执行。

## 核心原则

1. **看body不看状态码** — 每个源必须解析出实际条目才算成功,空body=死源
2. **热度数值优先** — 有hot值/trendingScore/points的源优先报告,只有标题的源放次要位置
3. **失败就跳过** — 单源失败不阻塞整体,报告末尾标注哪些源失败
4. **认产品名不认字面** — 豆包/Kimi/Qwen/DeepSeek/Cursor这些词都算AI相关,不要只匹配"AI"两个字

## 快速开始

**有Python就先跑加速脚本**(一次性拉全部核心源):
```bash
python3 scripts/collect.py
```
脚本失败或无Python环境时,按下面分组逐个curl。

## 源清单(按优先级分组)

### 🥇 第一梯队 · 必查(有热度数值+趋势)

#### 1. HuggingFace 镜像 — AI趋势锚点
```bash
curl -sL "https://hf-mirror.com/api/models?sort=trendingScore&direction=-1&limit=20"
```
- 解析: JSON数组,每项取 `id` / `trendingScore` / `downloads` / `likes`
- 用途: trendingScore>500的新模型=本周AI选题信号,比中文媒体快1-2周
- ⚠️ trendingScore只在列表接口返回,单模型详情接口没有
- 免梯子(hf-mirror.com国内直连,huggingface.co被墙)

#### 2. Hacker News (Algolia) — 国际科技
```bash
curl -sL "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=20"
```
- 解析: `hits[]`,每项取 `title` / `points` / `num_comments` / `url`
- 用途: points>200且comments>100=国际圈正在吵。比中文媒体早12-24h

#### 3. 百度热搜 — 中文破圈判定
```bash
curl -sL -A "Mozilla/5.0" "https://top.baidu.com/api/board?platform=pc&tab=realtime"
```
- 解析: `data.cards[0].content[0].content[]`,每项取 `word` / `hotScore`
- ⚠️ 必须`platform=pc`,wise版无hotScore;content双层嵌套
- 用途: 科技话题上百度热搜=扩散到非科技人群=焦虑贩卖窗口

#### 4. IT之家 — 国内科技热点
```bash
curl -sL "https://api.ithome.com/json/newslist/news?r=0"
```
- 解析: `newslist[]`取`title`/`hitcount`/`commentcount`, `toplist[]`是编辑置顶
- 用途: hitcount高+commentcount>500=有争议可炒作

#### 5. uapis.cn — 国内8平台聚合
```bash
curl -sL "https://uapis.cn/api/v1/misc/hotboard?type={平台}"
```
- 平台参数: `weibo` / `zhihu` / `baidu` / `douyin` / `bilibili` / `toutiao` / `kuaishou` / `xiaohongshu`
- 解析: `list[]`取`title` / `hot_value` / `index`
- 用途: 单端点扫8平台,效率最高。微博=舆论供给侧,小红书=消费视角

#### 6. GitHub Trending — 技术采用趋势
```bash
curl -sL "https://api.github.com/search/repositories?q=created:>{7天前日期}+stars:>100&sort=stars&order=desc&per_page=10"
```
- 解析: `items[]`取`full_name` / `stargazers_count` / `description`
- 用途: 本周新repo star暴涨=下周科技号都会写。存量stars无意义,只看新建

### 🥈 第二梯队 · 验证(确认热度真实性)

#### 7. CSDN热榜 — 开发者焦虑验证
```bash
curl -sL "https://blog.csdn.net/phoenix/web/blog/hot-rank?page=0&pageSize=20&childType=hot"
```
- 解析: `data[]`取`articleTitle` / `hotRankScore` / `nickName`
- ⚠️ SEO农场污染,hot高≠文章好,只看话题不看质量 · 偶发限流:连续跑两次第二次会挂,隔开跑即恢复

#### 8. npm downloads — 技术采用佐证
```bash
curl -sL "https://api.npmjs.org/downloads/point/last-week/{包名}"
```
- 解析: `downloads`(周下载量) / `package`
- 用途: 验证HN/GitHub发现的工具"确实在被大规模采用"

#### 9. dev.to — 英文开发者社区
```bash
curl -sL "https://dev.to/api/articles?top=7&per_page=10"
```
- 解析: 数组,每项取`title` / `positive_reactions_count` / `url`

#### 10. 贴吧热搜 — 草根情绪
```bash
curl -sL -A "Mozilla/5.0" "https://tieba.baidu.com/hottopic/browse/topicList?ie=utf-8"
```
- 解析: `data.bang_topic.topic_list[]`取`topic_name` / `discuss_num`
- ⚠️ `bang_topic`是dict不是list,条目在`topic_list`里(多一层)

### 🥉 第三梯队 · 话题发现(只有标题,无数值)

| 源 | 端点 | 解析 |
|---|---|---|
| 量子位(AI垂直) | `https://www.qbitai.com/feed` | RSS `item[].title` |
| 知乎热榜 | `https://api.zhihu.com/topstory/hot-list?limit=10` | `data[].target.title` + `data[].detail_text`(含"512 万热度") |
| 今日头条热榜 | `https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc` | `data[].Title` |
| 澎湃新闻 | `https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar` | `data.hotNews[].name` |
| 掘金热榜 | `POST https://api.juejin.cn/recommend_api/v1/article/recommend_all_feed` body:`{"id_type":2,"client_type":2608,"sort_type":200,"cursor":"0","limit":10}` | `data[].item_info.article_info.title` |
| InfoQ中文 | `https://www.infoq.cn/feed` | RSS `item[].title` |
| Solidot | `https://www.solidot.org/index.rss` | RSS `item[].title` |

### 🎒 备用箱(特殊场景)

| 源 | 端点 | 场景 |
|---|---|---|
| ProductHunt | `https://www.producthunt.com/feed` | 海外新AI产品(Atom XML,50条) |
| StackOverflow | `https://api.stackexchange.com/2.3/questions?order=desc&sort=hot&site=stackoverflow&pagesize=10` | 常青技术痛点 |
| ArXiv cs.AI | `http://export.arxiv.org/api/query?search_query=cat:cs.AI&sortBy=submittedDate&sortOrder=descending&max_results=10` | 学术AI论文 |
| IT之家RSS | `https://www.ithome.com/rss/` | JSON版挂掉时fallback(60条) |
| HN Firebase | `https://hacker-news.firebaseio.com/v0/topstories.json` | Algolia挂掉时fallback(需二次查`/v0/item/{id}.json`) |
| Apple App榜 | `https://rss.applemarketingtools.com/api/v2/us/apps/top-free/10/apps.json` | App趋势,可换cn/gb/jp国家码 |
| Ars Technica | `https://feeds.arstechnica.com/arstechnica/index` | 深度科技报道 |
| Techmeme | `https://www.techmeme.com/feed.xml` | 科技新闻聚合精选 |

## 执行流程

1. **先跑脚本**: `python3 scripts/collect.py` — 一次拉全第一/二梯队
2. **脚本失败则分组curl**: 按第一梯队→第二梯队顺序逐个拉
3. **聚合分析**: 跨源找重叠话题(同一话题出现在≥2个源=真热点)
4. **输出报告**(格式见下)

## 输出报告格式

```markdown
# 热点雷达报告 — {日期}

## 🔥 跨源重叠热点(≥2源,最值得写)
| 话题 | 出现源 | 热度证据 | 趋势判断 |

## 🥇 AI/科技趋势(T1: HF+HN+GitHub)
- **{模型/项目名}**: trendingScore={X}, downloads={Y} — {一句话:这是什么+为什么在涨}

## 🇨🇳 国内热点(T3+T4+T5: 百度+IT之家+uapis)
### 百度热搜(破圈信号)
### 微博/知乎(uapis)
### IT之家(科技密度)

## 💡 选题建议
- 焦虑贩卖角度: {哪些话题适合"你还在用X?别人已经Y了"句式}
- 技术合作角度: {哪些trending项目=潜在合作对象}

## ⚠️ 源健康度
- ✅ 成功: {列表}
- ❌ 失败: {列表+原因}
```

## 判定规则

- **真热点**: 同一话题出现在≥2个不同源
- **AI相关**: 认产品名(豆包/Kimi/Qwen/DeepSeek/Claude/GPT/Gemini/Cursor/MiniMax/混元/通义等),不只看"AI"字面
- **上升信号**: HF trendingScore高+新面孔 / HN新帖points增速快 / GitHub新repo star周增>500
- **破圈信号**: 科技话题登上百度热搜/微博热搜
- **争议信号**: IT之家评论率>2%(commentcount/hitcount)

## 已知死源(2026-08实测,勿浪费时间)

Reddit直连 / GitHub.com网页直连 / TechCrunch / The Verge / Google News / Docker Hub(以上DNS封锁HTTP 000) · 60s viki.moe(CF WAF主动拦截) · 微博m站(432) / B站popular / 抖音(403) / 酷安 / 虎嗅 / 36氪 / 少数派 / V2EX / SegmentFault / cnBeta / 雪球 / tophub.today / vvhan.com / hot.imsyy.top / api.guole.fun

## references/

- [sources-detail.md](references/sources-detail.md) — 全部28源的完整字段说明+历史实测样本+死源清单+自部署方案
