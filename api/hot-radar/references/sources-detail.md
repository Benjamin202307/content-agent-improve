# 热榜源完整手册(28源全档案)

> 2026-08-12全量curl实测。判断标准:body有今日数据+热度字段,不看状态码。
> 本文件是深度参考 — SKILL.md只带必要信息,字段细节/坑/历史样本在这里。

## 目录
1. [第一梯队(6源)](#第一梯队)
2. [第二梯队(4源)](#第二梯队)
3. [第三梯队(8源)](#第三梯队)
4. [备用箱(9源)](#备用箱)
5. [死源清单](#死源清单)
6. [自部署方案](#自部署方案)
7. [网络封锁说明](#网络封锁)

---

## 第一梯队

### 1. HuggingFace 镜像(hf-mirror.com)⭐ AI趋势锚点
- **端点**: `GET https://hf-mirror.com/api/models?sort=trendingScore&direction=-1&limit=20`
- **变体**:
  - datasets: `/api/datasets?sort=trendingScore`(无trendingScore字段,有downloads/likes)
  - spaces: `/api/spaces?sort=trendingScore`(靠likes排)
  - 单模型详情: `/api/models/{org}/{name}` — ⚠️详情接口**没有**trendingScore,趋势数据只能从列表拿
- **字段**: `id` / `trendingScore` / `downloads` / `likes` / `pipeline_tag` / `tags[]` / `lastModified`
- **2026-08-12实测top5**: MiniMaxAI/MiniMax-H3(trend=1360) / meta-models/Muse-Glimmer-30B(1047) / deepseek-ai/DeepSeek-V4-Flash(675,104万dl) / larryvrh/MiniMax-H3-Turbo-Lora(610) / Comfy-Org/MiniMax-H3(539,679万dl)
- **trendingScore含义**: HF官方算法=近期下载增量+点赞增速,本质是热度加速度
- **注意**: huggingface.co官方域名被墙(HTTP 000),hf-mirror.com国内直连OK

### 2. Hacker News Algolia
- **端点**: `GET https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=20`
- **字段**: `hits[].title` / `points` / `num_comments` / `url` / `created_at_i`
- **变体**:
  - 按时间: `?tags=story&numericFilters=points>100&hitsPerPage=20`(search_by_date)
  - Firebase版: `hacker-news.firebaseio.com/v0/topstories.json`(备用,需二次查`/v0/item/{id}.json`)
- **优势**: Algolia一次调用拿全points+comments+时间戳;全场唯一原生支持时间范围筛选(created_at_i)可直接算velocity

### 3. 百度热搜
- **端点**: `GET https://top.baidu.com/api/board?platform=pc&tab=realtime`
- **解析路径**: `data.cards[0].content[0].content[]`(⚠️双层content嵌套)
- **字段**: `word` / `hotScore` / `rawUrl` / `desc`
- **坑**:
  - 必须`platform=pc` — wise版只有word无hotScore
  - 需带UA,裸curl可能被拒
- **实测样本**: 郭兰英逝世(7808612) / 多地试点直升高中(7711832)

### 4. IT之家 JSON
- **端点**: `GET https://api.ithome.com/json/newslist/news?r=0`
- **字段**: `newslist[].title/hitcount/commentcount/url`, `toplist[]`(编辑置顶2-3条)
- **衍生指标**: 评论率=commentcount/hitcount,>2%=争议度高
- **风险**: 非官方App内部接口,无SLA — RSS版`https://www.ithome.com/rss/`(60条)作fallback

### 5. uapis.cn(8平台聚合)
- **端点**: `GET https://uapis.cn/api/v1/misc/hotboard?type={平台}`
- **平台**: weibo / zhihu / baidu / douyin / bilibili / toutiao / kuaishou / xiaohongshu
- **字段**: `list[].title/hot_value/index`
- **风险**: 单点故障无SLA — 备选apizero.cn(POST `https://v1.apizero.cn/api/hot-search` body `{"platform":"weibo"}`,解析`data.platforms.{平台}.items[]`,仅4平台)

### 6. GitHub Search API(trending替代)
- **端点**: `GET https://api.github.com/search/repositories?q=created:>{日期}+stars:>100&sort=stars&order=desc&per_page=10`
- **两种查法**:
  - 本周新星: `created:>2026-08-05+stars:>100`(增量=趋势)
  - 近期活跃: `stars:>1000+pushed:2026-08-01`
- **字段**: `items[].full_name/stargazers_count/description/created_at`
- **实测样本**: ShawnPana/phone-harness(1517⭐,agent控制手机) / oil-oil/oil-motion(1488⭐) / antirez/h3.c(1293⭐,MiniMax推理引擎)
- **注意**: github.com网页被墙但api.github.com可达;Trending页面无官方API,此为最佳替代;**只看增量,存量stars无选题价值**

---

## 第二梯队

### 7. CSDN热榜
- **端点**: `GET https://blog.csdn.net/phoenix/web/blog/hot-rank?page=0&pageSize=20&childType=hot`
- **字段**: `data[].articleTitle/hotRankScore/nickName/viewCount/commentCount`
- **坑**: SEO农场污染 — hot高的文章半数是关键词堆砌,只看话题方向不看文章质量

### 8. npm downloads
- **端点**: `GET https://api.npmjs.org/downloads/point/last-week/{包名}`
- **字段**: `downloads`(周下载) / `package`
- **范围变体**: `last-month` / `last-day` / `{起始日}:{结束日}`
- **用途**: 佐证工具真实采用度。openai/langchain等AI包走势=AI开发采用率参考

### 9. dev.to
- **端点**: `GET https://dev.to/api/articles?top=7&per_page=10`
- **变体**: `?latest`最新 / `?top=7`周热
- **字段**: `title/positive_reactions_count/comments_count/url/published_timestamp`

### 10. 百度贴吧
- **端点**: `GET https://tieba.baidu.com/hottopic/browse/topicList?ie=utf-8`
- **解析路径**: `data.bang_topic.topic_list[]`(⚠️bang_topic是dict不是list)
- **字段**: `topic_name/discuss_num`
- **坑**: 水军污染,讨论数含噪音;比微博滞后1-2天

---

## 第三梯队(只有标题,手动扫)

### 11. 量子位RSS
- `https://www.qbitai.com/feed` — 国内AI报道标杆,10条

### 12. 知乎日报
- `https://news-at.zhihu.com/api/4/news/latest` — `stories[].title`,每日4条,date字段验证新鲜度

### 13. 今日头条热榜
- `https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc` — `data[].Title`,无热度数值但推荐算法是领先指标

### 14. 澎湃新闻
- `https://cache.thepaper.cn/contentapi/wwwIndex/rightSidebar` — `data.hotNews[].name`(20条)+`editorHandpicked`(10条)

### 15. 掘金热榜
- `POST https://api.juejin.cn/recommend_api/v1/article/recommend_all_feed`
- body: `{"id_type":2,"client_type":2608,"sort_type":200,"cursor":"0","limit":10}`
- 解析: `data[].item_info.article_info.title`(⚠️两层嵌套)
- sort_type: 200=综合 / 300=热榜

### 16. InfoQ中文RSS
- `https://www.infoq.cn/feed` — 20条,技术架构深度

### 17. 奇客Solidot RSS
- `https://www.solidot.org/index.rss` — 20条,精选科技情报

### 18. 少数派
- 无可用API(500错误),手动网页`https://sspai.com` — 效率工具深度用户=潜在咨询客户

---

## 备用箱

### 19. ProductHunt RSS
- `https://www.producthunt.com/feed` — Atom XML,50条,免Key。GraphQL API需developer token(免费注册)才有votes

### 20. StackExchange
- `https://api.stackexchange.com/2.3/questions?order=desc&sort=hot&site=stackoverflow&pagesize=10`
- 字段: `items[].title/score/view_count/creation_date`。可换site: serverfault/superuser等

### 21. ArXiv cs.AI
- `http://export.arxiv.org/api/query?search_query=cat:cs.AI&sortBy=submittedDate&sortOrder=descending&max_results=10`
- Atom XML。无流行度指标,只看最新

### 22. IT之家RSS
- `https://www.ithome.com/rss/` — 60条,JSON版挂掉时fallback

### 23. HN Firebase
- `https://hacker-news.firebaseio.com/v0/topstories.json`(500 ids)→`/v0/item/{id}.json`逐条查 — Algolia挂掉时fallback

### 24. Apple RSS
- `https://rss.applemarketingtools.com/api/v2/us/apps/top-free/10/apps.json`
- 变体: `top-paid` / `podcasts/top` / 国家码us→cn/gb/jp

### 25. Ars Technica
- `https://feeds.arstechnica.com/arstechnica/index` — 20条,深度科技

### 26. Techmeme
- `https://www.techmeme.com/feed.xml` — 15条,编辑精选聚合

### 27. 60s viki.moe(残存端点)
- `https://60s.viki.moe/v2/{端点}` — it-news/ai-news/douyin/zhihu/rednote/toutiao/ncm-rank仍活
- ⚠️CF WAF主动拦截(1015),请求间隔需>3秒,weibo端点基本废 — 结构性不可靠,只做补充

### 28. apizero.cn
- `POST https://v1.apizero.cn/api/hot-search` body `{"platform":"weibo"}`
- 解析: `data.platforms.{平台}.items[].title/hot`
- 免费2000次/日,仅weibo/zhihu/bilibili/tieba 4平台 — uapis的备胎

---

## 死源清单(2026-08-12实测,勿浪费时间)

### DNS封锁/网络层(HTTP 000)
Reddit全站 / github.com网页 / techcrunch.com / theverge.com / news.google.com / hub.docker.com / huggingface.co(用hf-mirror) / ghapi.huchen.dev / hot.imsyy.top / gh-trending-api.herokuapp.com / rss.cnbeta.com / v2ex.com / api.bilibili.com(popular)

### 风控拦截
微博m站(432) / 抖音iesdouyin(403) / 雪球(WAF) / api.guole.fun(403) / 60s部分端点(CF 1015)

### 服务端死亡
tophub.today(DNS) / api.vvhan.com(DNS) / dailyhot.howtopm.top(DNS) / Qimi-API(全DNS) / 36氪API(500) / 少数派API(500) / 虎嗅(datalist空) / 酷安(body空) / SegmentFault(404) / 网易3g(404) / api.gitterapp.com(404) / 知乎原生(401) / 简书(HTML) / A站(空) / 界面(404) / 央视/梨视频(401/blocked)

---

## 自部署方案(需要更多平台时)

| 项目 | 覆盖 | 地址 |
|---|---|---|
| hotsearch-monitor | 47平台 | `ghcr.io/baoxinwen/hotsearch-monitor-backend`(Docker) |
| DailyHotApi | 40+平台 | `github.com/imsyy/DailyHotApi`(公共镜像全死,需自部署) |
| TrendRadar | 35平台+AI分析 | `github.com/abelhou/TrendRadar` |
| trend-pulse | 20+国际源零auth | `github.com/claude-world/trend-pulse` |
| HotPush | 13平台+推送 | `github.com/JackyST0/hotpush` |
| 60s-php | 国内主流 | `github.com/lzwme/60s-php` |

**决策**(agent team 2026-08-12):自部署仅条件触发 — uapis+ALAPI组合确认无法覆盖微博/B站热度后再上DailyHotApi,只开微博/B站/抖音三端点。

---

## 网络封锁说明

本清单在中国大陆网络环境实测。HTTP 000=本地DNS/防火墙封锁,**不代表API本身死了**——有梯子的环境下Reddit/GitHub网页/TechCrunch等仍可用。判定逻辑:
- 000+无梯子 → 网络层封锁,换镜像或跳过
- 403/432/1015 → 平台风控,加UA/delay/换端点或放弃
- 4xx/5xx有body → 看body判断是端点变更还是真死

## 需token选项(备查)

| 服务 | 成本 | 说明 |
|---|---|---|
| ALAPI | ¥10/3000次 | 扫码关注公众号获取token,覆盖微博/B站等数百源 |
| Trends API | 免费100次/月 | trendsapi.ai,Google Trends+30+国际源 |
| ProductHunt GraphQL | 免费 | developer token,有votes数据 |
