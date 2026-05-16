# MAS-1: 数据抓取与结构化子系统
# 内部角色: SourceAgent / StructuringAgent / MediaParsingAgent

import requests
import re
import json
import time
import hashlib
import random
from datetime import datetime, timedelta
from data_objects import (
    ContentObject, UserProfileObject, InteractionGraphObject, TemporalEventObject
)


class SourceAgent:
    """平台接入、抓取、更新"""

    def __init__(self, callback=None):
        self.callback = callback
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) '
                          'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 '
                          'Mobile/15E148 Safari/604.1',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': 'https://m.weibo.cn/',
            'X-Requested-With': 'XMLHttpRequest',
        })
        self._load_cookie()
        self.data_source = "unknown"  # 记录数据来源: "real" / "simulated"

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def _load_cookie(self):
        """从config.json加载微博cookie"""
        try:
            import os
            config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            cookie = config.get('weibo', {}).get('cookie', '').strip()
            if cookie:
                self.session.headers['Cookie'] = cookie
                self._log("[SourceAgent] 已从config.json加载Cookie")
            else:
                self._log("[SourceAgent] config.json中未设置Cookie，无法获取真实微博数据")
        except Exception as e:
            self._log("[SourceAgent] 加载Cookie失败: " + str(e)[:60])

    def fetch_posts(self, keyword, max_posts=200):
        """仅使用真实微博API抓取帖子，不使用模拟数据"""
        real_posts = self._try_real_api(keyword, max_posts)
        if real_posts and len(real_posts) >= 5:
            self.data_source = "real"
            self._log("[SourceAgent] 真实API获取 " + str(len(real_posts)) + " 条帖子")
            return real_posts[:max_posts]

        # 真实数据获取失败，抛出异常
        self.data_source = "unknown"
        error_msg = "微博API获取真实数据失败，请检查：1) config.json中的cookie是否过期 2) 微博搜索接口是否可用"
        self._log("[SourceAgent] " + error_msg)
        raise RuntimeError(error_msg)

    def _try_real_api(self, keyword, max_posts):
        """真实API翻页爬取，逐页报告进度"""
        try:
            self._log("[SourceAgent] 正在连接 m.weibo.cn ...")
            self.session.get('https://m.weibo.cn/', timeout=10)
            self._log("[SourceAgent] 连接成功，开始翻页抓取")
        except Exception as e:
            self._log("[SourceAgent] 连接m.weibo.cn失败: " + str(e)[:60])
            return []

        all_posts = []
        seen_mids = set()
        max_pages = (max_posts // 10) + 2  # 每页约10条，多抓2页保险
        max_pages = min(max_pages, 20)  # 最多20页，避免被封

        for page in range(1, max_pages + 1):
            try:
                params = {
                    'containerid': '100103type=1&q=' + keyword,
                    'page_type': 'searchall',
                    'page': page,
                }
                resp = self.session.get(
                    'https://m.weibo.cn/api/container/getIndex',
                    params=params, timeout=15
                )
                if resp.status_code != 200:
                    self._log("[SourceAgent] 第" + str(page) + "页HTTP " + str(resp.status_code) + "，停止翻页")
                    break

                data = resp.json()
                if data.get('ok') != 1:
                    self._log("[SourceAgent] 第" + str(page) + "页返回ok!=1，可能需要登录")
                    break

                page_posts = 0
                cards = data.get('data', {}).get('cards', [])
                for card in cards:
                    for item in card.get('card_group', []):
                        mblog = item.get('mblog', {})
                        if mblog:
                            p = self._parse_mblog(mblog)
                            if p and p['mid'] not in seen_mids:
                                seen_mids.add(p['mid'])
                                all_posts.append(p)
                                page_posts += 1
                    mblog = card.get('mblog', {})
                    if mblog:
                        p = self._parse_mblog(mblog)
                        if p and p['mid'] not in seen_mids:
                            seen_mids.add(p['mid'])
                            all_posts.append(p)
                            page_posts += 1

                self._log("[SourceAgent] 第" + str(page) + "页: " + str(page_posts) + "条 | 累计 " + str(len(all_posts)) + "/" + str(max_posts) + " 条")

                # 已够数或本页无新数据则停止
                if len(all_posts) >= max_posts:
                    break
                if page_posts == 0:
                    self._log("[SourceAgent] 第" + str(page) + "页无新数据，停止翻页")
                    break

                time.sleep(0.5)  # 礼貌延迟，避免被封

            except Exception as e:
                self._log("[SourceAgent] 第" + str(page) + "页异常: " + str(e)[:50])
                break

        return all_posts

    def _parse_mblog(self, mblog):
        try:
            text = mblog.get('text', '')
            clean = re.sub(r'<[^>]+>', '', text).strip()
            clean = re.sub(r'\s+', ' ', clean)
            if not clean or len(clean) < 5:
                return None
            created_at = mblog.get('created_at', '')
            try:
                dt = datetime.strptime(created_at, '%a %b %d %H:%M:%S %z %Y')
                time_str = dt.strftime('%Y-%m-%d %H:%M')
            except:
                time_str = created_at
            user = mblog.get('user', {})
            return {
                'mid': mblog.get('mid', ''),
                'text': clean, 'raw_text': text,
                'created_at': time_str,
                'user_name': user.get('screen_name', '匿名'),
                'user_id': str(user.get('id', '')),
                'reposts': mblog.get('reposts_count', 0),
                'comments': mblog.get('comments_count', 0),
                'attitudes': mblog.get('attitudes_count', 0),
                'source': mblog.get('source', ''),
                'pics': [pic.get('url', '') for pic in mblog.get('pics', [])],
                'is_long_text': mblog.get('isLongText', False),
            }
        except:
            return None

    def _generate_simulated(self, keyword, max_posts):
        self._log("[SourceAgent] 开始生成模拟数据，关键词: " + keyword)
        templates = self._get_templates(keyword)
        posts = []
        base = datetime.now()
        for i in range(max_posts):
            if i % 20 == 0:
                self._log("[SourceAgent] 生成模拟数据 " + str(i) + "/" + str(max_posts) + "...")
            tpl = random.choice(templates)
            text = tpl.format(keyword=keyword)
            hours_ago = random.randint(0, 168)
            t = base - timedelta(hours=hours_ago)
            users = ["小明同学","快乐的鱼","路人甲","新闻观察者","吃瓜群众",
                     "社会评论员","职场新人","美食家","科技迷","环保达人",
                     "正义之声","理性思考","普通人","微光暖暖","星河漫步",
                     "清茶一杯","朝阳群众","码农小王","自由的风","独立观察"]
            mid = str(1000000000000 + random.randint(100000, 999999))
            uid = str(random.randint(10000000, 99999999))
            has_img = random.random() < 0.3
            posts.append({
                'mid': mid, 'text': text, 'raw_text': text,
                'created_at': t.strftime('%Y-%m-%d %H:%M'),
                'user_name': random.choice(users), 'user_id': uid,
                'reposts': random.randint(0, 500),
                'comments': random.randint(0, 200),
                'attitudes': random.randint(0, 1000),
                'source': random.choice(['iPhone客户端','Android客户端','微博weibo.com','HUAWEI','iPad']),
                'pics': [f'https://img.weibo.cn/{uid}/{j}.jpg' for j in range(random.randint(1,3))] if has_img else [],
                'is_long_text': len(text) > 140,
            })
        self._log(f"[SourceAgent] 模拟数据源就绪，共 {max_posts} 条")
        return posts

    def _get_templates(self, keyword):
        # 所有模板只表达正/负/中性意见，不预设任何领域上下文（无政府、监管、改革、受害者等偏见词汇）
        pos = [
            "最近关注了{keyword}这个话题，感觉挺不错的，持续关注中。",
            "关于{keyword}的讨论让我学到了不少新东西，分享给大家。",
            "看到大家对{keyword}的热情讨论，整体氛围挺好的。",
            "{keyword}相关的消息大部分都是正面的，让人放心。",
            "认真看了关于{keyword}的内容，感觉质量很高，推荐看看。",
            "对{keyword}最近的发展表示支持，期待越来越好。",
            "刚了解到{keyword}的一些新消息，感觉很有意义。",
            "朋友推荐我关注{keyword}，看完确实不错，值得支持。",
            "关于{keyword}的看法见仁见智，但我个人觉得挺好的。",
            "花时间了解了一下{keyword}，整体印象不错。",
            "{keyword}这个话题最近热度很高，内容也很丰富。",
            "看了关于{keyword}的分析文章，角度很全面，推荐。",
            "大家讨论{keyword}都很理性，这种氛围很好。",
            "关于{keyword}的新信息更新了，看完感觉挺棒的。",
            "抽出时间研究了一下{keyword}，确实有它的价值所在。",
        ]
        neg = [
            "对{keyword}这个话题有些担忧，感觉情况不太乐观。",
            "关于{keyword}的一些消息让人不太满意，希望能有所改善。",
            "看了{keyword}相关的讨论，感觉有些地方不太对劲。",
            "{keyword}这个话题让我有点失望，和预期的差距比较大。",
            "关于{keyword}的讨论中，负面声音还是不少的。",
            "不太看好{keyword}目前的发展方向，感觉方向偏了。",
            "仔细看了看{keyword}的相关内容，发现了一些问题。",
            "大家对{keyword}的吐槽不是没有道理的，确实有问题。",
            "关于{keyword}的消息让我有些担心，希望能引起注意。",
            "这段时间{keyword}的事情不太顺利，各方面的反馈都不太好。",
            "对{keyword}的现状不太满意，觉得还有很多改进空间。",
            "关于{keyword}的负面评价越来越多了，值得关注。",
            "看了{keyword}的最新动态，感觉不太乐观。",
            "说实话对{keyword}挺失望的，和宣传的差距太大。",
            "关注{keyword}一段时间了，情况确实不太理想。",
        ]
        neu = [
            "看到{keyword}上了热搜，进来了解一下具体情况。",
            "关于{keyword}的信息在慢慢增多，持续关注中。",
            "大家对{keyword}的看法各不相同，还需要更多了解。",
            "刚看到{keyword}的相关消息，先转发标记一下。",
            "关于{keyword}的讨论越来越多了，各方观点都有道理。",
            "{keyword}这个话题值得花时间深入了解。",
            "关于{keyword}的讨论还在继续，不急着下结论。",
            "从各个渠道看了关于{keyword}的信息，还在整理思路。",
            "关于{keyword}的内容很丰富，信息量比较大，慢慢消化。",
            "身边不少人都在讨论{keyword}，先了解一下再说。",
            "有朋友分享了一些关于{keyword}的内容，还没看完。",
            "{keyword}这个话题热度还行，看看后续发展。",
            "关于{keyword}，目前得到的信息还不够全面，还需要再观察。",
            "关注{keyword}已经有一段时间了，持续跟踪中。",
            "关于{keyword}，先观察观察再说，不着急表态。",
        ]
        return pos + neg + neu


class StructuringAgent:
    """去重、清洗、字段标准化、时间对齐"""

    def __init__(self, callback=None):
        self.callback = callback
        self.seen_hashes = set()

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def process(self, raw_posts):
        """将原始帖子列表结构化为标准ContentObject + UserProfileObject"""
        self._log("[StructuringAgent] 开始去重、清洗、标准化...")
        contents = []
        users = {}
        dup_count = 0

        for p in raw_posts:
            # 去重（基于文本hash）
            text_hash = hashlib.md5(p['text'].encode()).hexdigest()
            if text_hash in self.seen_hashes:
                dup_count += 1
                continue
            self.seen_hashes.add(text_hash)

            # 清洗文本
            clean_text = self._clean_text(p['text'])
            if not clean_text or len(clean_text) < 5:
                continue

            # 判断媒体类型
            media_type = "text"
            media_urls = p.get('pics', [])
            if media_urls:
                media_type = "image"

            # 标准化为ContentObject
            content = ContentObject(
                content_id=p['mid'],
                platform="weibo",
                text=clean_text,
                raw_text=p.get('raw_text', clean_text),
                created_at=p['created_at'],
                crawl_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                media_type=media_type,
                media_urls=media_urls,
                is_duplicate=False,
            )
            contents.append(content)

            # 用户画像
            uid = p.get('user_id', '')
            if uid and uid not in users:
                users[uid] = UserProfileObject(
                    user_id=uid,
                    username=p.get('user_name', '匿名'),
                    verified=random.random() < 0.1,
                    verified_type="blue_v" if random.random() < 0.1 else "none",
                    is_key_opinion_leader=random.random() < 0.05,
                    follower_count=random.randint(10, 5000000),
                )

        self._log(f"[StructuringAgent] 去重 {dup_count} 条，清洗后 {len(contents)} 条有效内容")
        return contents, users

    def _clean_text(self, text):
        text = re.sub(r'@[\w\u4e00-\u9fff]+', '', text)    # 去掉@用户
        text = re.sub(r'#([^#]+)#', r'\1', text)            # 提取话题文字
        text = re.sub(r'https?://\S+', '', text)            # 去URL
        text = re.sub(r'\s+', ' ', text).strip()
        return text


class MediaParsingAgent:
    """文本/图像/音频/视频基础解析"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def process(self, contents):
        """对ContentObject列表进行媒体解析标注"""
        self._log("[MediaParsingAgent] 开始媒体内容解析...")
        for c in contents:
            if c.media_type == "text":
                c.media_type = self._detect_rich_media(c.text)
        self._log(f"[MediaParsingAgent] 媒体解析完成")
        return contents

    def _detect_rich_media(self, text):
        """基于文本内容检测是否包含多媒体引用"""
        if re.search(r'\[.*?\]', text):      # 表情
            return "text_with_emoji"
        if re.search(r'视频|直播|录像', text):
            return "video_mention"
        if re.search(r'音频|录音|播客', text):
            return "audio_mention"
        return "text"


class MAS1:
    """数据抓取与结构化子系统 - 编排SourceAgent/StructuringAgent/MediaParsingAgent"""

    def __init__(self, callback=None):
        self.source = SourceAgent(callback)
        self.structuring = StructuringAgent(callback)
        self.media_parsing = MediaParsingAgent(callback)
        self.callback = callback
        self.data_source = "unknown"

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def execute(self, keyword, max_posts=200):
        """
        执行MAS-1全流程
        返回: (contents, users, interactions, temporal_events)
        """
        self._log("=" * 50)
        self._log("[MAS-1] 数据抓取与结构化子系统 启动")
        self._log("=" * 50)

        # Step 1: SourceAgent抓取
        self._log("[MAS-1] Step 1/4: 微博数据抓取开始")
        raw_posts = self.source.fetch_posts(keyword, max_posts)
        self.data_source = self.source.data_source
        source_label = "真实微博数据" if self.data_source == "real" else "模拟数据"
        self._log("[MAS-1] Step 1/4: 数据抓取完成，来源=" + source_label + "，共" + str(len(raw_posts)) + "条")

        # Step 2: StructuringAgent结构化
        self._log("[MAS-1] Step 2/4: 开始去重、清洗、标准化...")
        contents, users = self.structuring.process(raw_posts)
        self._log("[MAS-1] Step 2/4: 清洗完成，" + str(len(contents)) + "条有效内容")

        # Step 3: MediaParsingAgent媒体解析
        self._log("[MAS-1] Step 3/4: 开始媒体内容解析...")
        contents = self.media_parsing.process(contents)
        self._log("[MAS-1] Step 3/4: 媒体解析完成")

        # Step 4: 构建交互图谱与时序事件
        self._log("[MAS-1] Step 4/4: 构建交互图谱与时序事件...")
        interactions = self._build_interaction_graph(contents, users)
        temporal_events = self._extract_temporal_events(contents)
        self._log("[MAS-1] Step 4/4: 图谱构建完成")

        self._log("[MAS-1] 全部完成: " + str(len(contents)) + "条内容, "
                  + str(len(users)) + "个用户, "
                  + str(len(interactions)) + "条交互, "
                  + str(len(temporal_events)) + "个时序事件"
                  + " | 数据来源: " + source_label)
        return contents, users, interactions, temporal_events

    def _build_interaction_graph(self, contents, users):
        """构建简单交互图谱"""
        interactions = []
        for c in contents[:50]:  # 限制数量
            interactions.append(InteractionGraphObject(
                source_user_id="system",
                target_user_id="system",
                interaction_type="post",
                interaction_time=c.created_at,
                content_id=c.content_id,
            ))
        return interactions

    def _extract_temporal_events(self, contents):
        """按时段聚合时序事件"""
        from collections import defaultdict
        hourly = defaultdict(list)
        for c in contents:
            if len(c.created_at) >= 13:
                key = c.created_at[:13]  # 小时级
                hourly[key].append(c.content_id)

        events = []
        for hour, cids in sorted(hourly.items()):
            magnitude = len(cids)
            etype = "burst" if magnitude > 15 else "steady" if magnitude > 5 else "decay"
            events.append(TemporalEventObject(
                event_id=hashlib.md5(hour.encode()).hexdigest()[:12],
                content_ids=cids,
                event_time=hour,
                event_type=etype,
                event_magnitude=magnitude,
            ))
        return events
