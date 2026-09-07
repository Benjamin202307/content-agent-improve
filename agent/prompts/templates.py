from agent.state import Platform
from datetime import date
import re

# ─────────────────────────────────────────────────────────
# 内容方向预设 + 平台 Prompt 模板
#
# 设计原则：
#   "方向"决定写什么（角色、受众、用词风格）
#   "平台"决定怎么写（结构、字数、格式）
#   两者正交组合，互不耦合
#
# 约定：
#   {topic}     → 用户输入的主题
#   {context}   → Researcher 整理好的素材摘要
#   {direction} → 内容方向描述（预设或自定义）
#   [IMAGE: 英文关键词] → ImageFetcher 自动替换（AI 生图/Unsplash）
#   [SCREENSHOT: url, 描述] → ImageFetcher 自动截图（Playwright）
#
# 标题公式：
#   颠覆式 / 方案式 / 悬念式 / 数字式
#   对比式 / 结果前置 / 反问式 / 共情式
# ─────────────────────────────────────────────────────────

# ── 内容方向预设 ──────────────────────────────────────────
# key 是前端传的 direction_id，value 是注入 Prompt 的角色描述
DIRECTION_PRESETS: dict[str, dict] = {
    "tech": {
        "label": "科技 / AI",
        "desc": "科技资讯、AI 动态、产品评测",
        "role": "你是一位资深科技自媒体作者，写作风格：informative、opinionated、not dry。你的文章信息密度高，善用表格对比和代码示例，对技术趋势有自己的判断，不做信息搬运工。关注 AI、开发工具、开源项目、互联网产品。",
    },
    "finance": {
        "label": "财经 / 商业",
        "desc": "商业分析、投资趋势、行业洞察",
        "role": "你是一位财经领域的资深内容创作者，擅长用通俗的语言解读商业逻辑和市场趋势。你的文章特点是：有数据支撑、有独到分析、避免信息茧房。",
    },
    "lifestyle": {
        "label": "生活方式",
        "desc": "好物推荐、效率工具、生活技巧",
        "role": "你是一位生活方式博主，擅长分享提升生活品质的方法和好物。你的风格是：真实体验为主、有审美品味、不浮夸不做作。",
    },
    "education": {
        "label": "知识 / 教育",
        "desc": "学习方法、知识科普、职场成长",
        "role": "你是一位知识分享型创作者，擅长把专业知识讲得通俗有趣。你的文章特点是：逻辑清晰、有实例、让读者有'原来如此'的感觉。",
    },
}

# 默认方向
DEFAULT_DIRECTION = "tech"

# ── 通用写作原则 ──────────────────────────────────────────
WRITING_PRINCIPLES = """
【写作原则】
1. 内容准确：所有数据、事实必须来自素材，禁止编造数据
2. 信息密度高：每一段都要有具体信息（数据、案例、人名、产品名），杜绝空话套话
3. 具体胜过抽象："3天完成"比"很快完成"好，"节省60%时间"比"大幅节省时间"好
4. 保留金句：素材中有力的表述和数据要原样保留，不要弱化
5. 每段只讲一件事，段与段之间有清晰的逻辑衔接
6. 有态度有观点：你不是在搬运信息，而是在解读信息。给出你的判断
7. 中文正文，英文专有名词保留原文（如 Claude、GPT-4o、LangChain）
8. 禁止出现：本文介绍、众所周知、随着XX的发展、让我们一起来看、不用多说、在当今时代、泼盆冷水等比较AI的词

【输出格式——极其重要，必须严格遵守】
- 第一行必须是 # 标题（一级标题，用一个 #）
- 标题下面紧跟一行 > 引用，用一句话概括文章核心观点
- 正文中的小节标题用 ## （二级标题）
- 对比性信息（版本、定价、性能、功能）用表格呈现
- 技术相关内容可以适当展示代码块
- 禁止输出任何结构标签，包括但不限于：
  "标题：""开头钩子：""背景：""核心内容：""观点总结""结尾互动"
  这些是给你的写作指导，不是文章内容，绝对不能出现在输出中
- 直接像一篇发表在平台上的完整文章一样输出，读者看到的就是最终稿
- 只输出文章正文。禁止输出核验计划、能力说明、风险提示、拒绝理由、待办事项或向用户索取材料
- 不得声称无法联网、无法截图、无法调用工具；配图统一使用规定的占位符交给后续程序处理
- 不得输出任何 API Key、AppSecret、账号凭据或用户提供的操作密钥
- 用 Markdown 格式：# 标题、## 小节、> 引用、列表、表格、代码块等（全文禁止使用 ** 加粗语法）
"""

# ── 平台 Prompt 模板 ──────────────────────────────────────
PLATFORM_PROMPTS: dict[str, str] = {

    "wechat": """{direction}

请根据下方素材，写一篇关于「{topic}」的公众号推文。

【标题要求】
- 50字以内，核心关键词前置
- 使用中文标点（：、——、？）
- 包含具体信息（版本号、数据、关键特性），让标题本身就有信息量
- 好的标题示例：
  · "Harness Engineering：2026 年最值得学的不是 AI，而是给 AI 搭脚手架"
  · "GLM-5.1：国产大模型编程能力首次逼近 Claude Opus 4.6"
  · "Vibe Coding 正在杀死开源"
- 禁止用：震惊、万字长文、建议收藏、深度好文、你绝对想不到

【结构要求】
1. 标题后紧跟一个 > blockquote，用一句话概括核心观点（这是读者最先看到的信息）
2. 用 ## 分成 2~4 个小节，自然展开：
   - 小节标题要具体有信息量，不要用"背景介绍""详细分析"这类空标题
   - 有对比的内容用表格（版本对比、定价对比、性能跑分等）
   - 技术内容适当展示代码块
   - 每个小节有你的解读，不是纯搬运
3. 结尾给出你的独立判断 + 一个具体问题引导评论（如"你在用什么？欢迎留言"）

【格式要求】
- 字数：1000~1500字
- 语气：informative, opinionated, not dry — 有信息量、有态度、不枯燥
- 适当进行分段 把握读者节奏 非必要不要进行读起来很累的大段描述
- 不要有 ** 这种进行引用，关注标点符号的正确使用、人性化使用。
{image_instructions}
""" + WRITING_PRINCIPLES + """
【素材】
{context}
""",

    "xiaohongshu": """{direction}

请根据下方素材，写一篇关于「{topic}」的小红书笔记。

【标题要求】
- emoji + 口语化 + 有具体信息
- 25字以内
- 好的标题举例：
  · "🤯 试了3天这个工具，效率直接翻倍"
  · "💡 别再用XX了！这个方案碾压级好用"
- 禁止用：赶紧收藏、建议码住、太全了

【结构要求】
1. 开门见山：第一句话直接说结论或最惊人的信息
2. 3~5个核心要点，每个要点具体（有功能、效果、数据）
3. 一句真实感受 + 一个互动问题

【格式要求】
- 字数：400~600字
- emoji 适度（每2~3行一个），段落之间空一行
- 结尾另起一行，6~8个 #标签
{image_instructions}
""" + WRITING_PRINCIPLES + """
【素材】
{context}
""",

    "zhihu": """{direction}

请根据下方素材，写一篇关于「{topic}」的知乎文章。

【标题要求】
- 有信息量、有观点锋芒，关键词前置
- 好的标题示例：
  · "为什么 XX 被严重高估了？"
  · "关于 XX，大多数人理解的都是错的"
  · "如何用 XX 解决 YY 问题？一个被低估的方案"
- 禁止用：浅谈、简述、关于XX的思考、XX的探索与实践

【结构要求】
1. 标题后紧跟 > blockquote 亮出核心观点
2. 用 ## 分成 2~4 个小节，用论据（数据、案例、技术分析）支撑观点
3. 适当加入"反驳常见误解"的角度增加深度
4. 结尾给出独立判断，不是复述前文

【格式要求】
- 字数：1000~1500字
- 语气：理性克制，有独立见解，可以有锋芒但不情绪化
- 对比性信息用表格，引用关键数据用 > 引用格式
- 适当进行分段 把握读者节奏 非必要不要进行读起来很累的大段描述
{image_instructions}
""" + WRITING_PRINCIPLES + """
【素材】
{context}
""",
}


# ── 插图模式说明（根据 IMAGE_PROVIDER 注入）──────────────
IMAGE_INSTRUCTION = """- 插图：在每个 ## 段落开始前，单独一行写 [IMAGE: 详细的英文绘图提示词]
  提示词必须包含：① 具体的视觉隐喻（与本段内容强关联）② 色彩方案（含 hex 色值）③ 渲染风格
  可以包含文字标注、品牌视觉元素（logo 轮廓、品牌色）、数据可视化。
  ✗ [IMAGE: AI technology]（太抽象）
  ✗ [IMAGE: performance comparison]（没有画面）
  ✓ [IMAGE: A futuristic digital illustration showing a glowing Chinese dragon made of circuit board patterns and code streams, coiling around a large glowing "5.1" number. Blue and gold light emanating outward. Color palette: deep navy (#0A1628), electric blue (#1A73E8), gold (#FFD600). Style: flat vector with cinematic lighting, 16:9]"""

SCREENSHOT_INSTRUCTION = """- 插图：在与图片对应的论点或功能说明前，单独一行写 [SCREENSHOT: 官方网址, 中文描述]
  截图目标必须是与本段内容直接相关的官网功能子页、官方文档页、产品演示页或结果页面。
  优先截取能体现具体功能、操作步骤、设置界面、数据结果或实际效果的区域，不要使用泛泛的品牌宣传图。
  禁止使用官网首页、产品入口、登录/注册/认证页面，以及新闻、论坛、博客、公众号或其他博主文章。
  图片应放在解释该功能或效果的段落附近；中文描述要说明图片具体展示的内容。
  请安排**12 张不同的截图候选**，为网页限流、验证或加载失败预留余量；最终文章只会保留成功且去重后的 5 到 9 张。
  每张截图必须使用不同的页面 URL，禁止在文章中重复使用同一张截图。
  优先级：① 官方文档/发布说明/功能子页面 ② 官方示例或结果页面 ③ 官方产品演示页面。禁止官网主页和产品落地页。
  避免使用经常触发验证或限流的聚合站、模型社区、API JSON 页面；优先选择同一官方站点内不同的稳定文档子页。
  同一页面的查询参数、锚点或动态横幅变化仍算同一张图，禁止用来凑数。
  ✗ [SCREENSHOT: https://google.com, 搜索结果]（不是官方页面）
  ✓ [SCREENSHOT: https://platform.openai.com/docs/guides/text, 官方文本功能文档]
  ✓ [SCREENSHOT: https://docs.anthropic.com/en/docs/build-with-claude/prompt-engineering/overview, 官方提示工程文档]"""

MIXED_INSTRUCTION = """- 插图方式一（截图）：在需要展示**产品界面、官方页面、实际效果**的段落前，单独一行写 [SCREENSHOT: 官方网址, 中文描述]
  截图目标必须是与本段内容直接相关的官方网站、产品页面、文档页面。
  ✓ [SCREENSHOT: https://www.anthropic.com/claude, Claude 产品介绍页]
- 插图方式二（AI 生图）：在需要**概念性、装饰性、数据可视化**插图的段落前，单独一行写 [IMAGE: 详细的英文绘图提示词]
  提示词必须包含具体的视觉隐喻、色彩方案（含 hex 色值）、渲染风格。
  ✓ [IMAGE: A futuristic digital illustration showing neural network nodes connected by glowing pathways. Color palette: deep navy (#0A1628), electric blue (#1A73E8), gold (#FFD600). Style: flat vector with cinematic lighting, 16:9]
- 根据内容特点灵活选择：有官方页面可截的用 SCREENSHOT，需要创意表达的用 IMAGE"""


def get_direction_text(direction: str) -> str:
    """
    获取方向描述文本。
    如果是预设 key（如 "tech"），返回预设的 role；
    否则视为自定义方向描述，直接使用。
    """
    if direction in DIRECTION_PRESETS:
        return DIRECTION_PRESETS[direction]["role"]
    # 自定义方向：用户直接输入的描述
    return f"你是一位专业的内容创作者。你的写作方向是：{direction}"


def _get_image_instruction(image_mode: str) -> str:
    """根据配图模式返回对应的插图说明"""
    if image_mode == "screenshot":
        return SCREENSHOT_INSTRUCTION
    elif image_mode == "mixed":
        return MIXED_INSTRUCTION
    else:
        return IMAGE_INSTRUCTION


def build_prompt(platform: Platform, topic: str, context: str, direction: str = "", outline: str = "", image_mode: str = "image") -> str:
    """用实际内容替换模板中的占位符"""
    if not direction:
        direction = DEFAULT_DIRECTION
    direction_text = get_direction_text(direction)
    template = PLATFORM_PROMPTS[platform]

    # 替换插图说明
    image_instruction = _get_image_instruction(image_mode)
    template = template.replace("{image_instructions}", image_instruction)

    # Post-processing, publishing and credential instructions are handled by
    # application code and must not leak into the article-writing prompt.
    article_topic = re.split(r"完成以上任务后执行以下任务", topic, maxsplit=1)[0].strip()
    article_topic = re.sub(r"sk-[A-Za-z0-9_-]{16,}", "[已隐藏密钥]", article_topic)
    article_topic = re.sub(r"(?i)(appsecret\s*(?:是|=|:)\s*)\S+", r"\1[已隐藏]", article_topic)

    result = (
        template
        .replace("{direction}", direction_text)
        .replace("{topic}", article_topic)
        .replace("{context}", context)
    )
    result = f"【当前日期】{date.today().isoformat()}。所有时间判断必须以此日期为准。\n\n{result}"
    # 注入文章规划（如果有）
    if outline:
        result = result.replace("【素材】", f"【文章规划（Planner 产出，请参考但不必死板遵循）】\n{outline}\n\n【素材】")
    return result
