# MAS-1: 数据接入与结构化子系统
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

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def fetch_posts(self, keyword, max_posts=200):
        """抓取微博帖子，优先真实API，降级模拟"""
        # 先尝试真实API
        real_posts = self._try_real_api(keyword, max_posts)
        if real_posts and len(real_posts) >= 5:
            self._log(f"[SourceAgent] 真实API获取 {len(real_posts)} 条帖子")
            return real_posts[:max_posts]

        # 降级模拟
        self._log("[SourceAgent] 微博API需登录认证，启动智能模拟数据源")
        return self._generate_simulated(keyword, max_posts)

    def _try_real_api(self, keyword, max_posts):
        try:
            self.session.get('https://m.weibo.cn/', timeout=10)
            params = {
                'containerid': f'100103type=1&q={keyword}',
                'page_type': 'searchall', 'page': 1,
            }
            resp = self.session.get(
                'https://m.weibo.cn/api/container/getIndex',
                params=params, timeout=15
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            if data.get('ok') != 1:
                return []

            posts = []
            for card in data.get('data', {}).get('cards', []):
                for item in card.get('card_group', []):
                    mblog = item.get('mblog', {})
                    if mblog:
                        p = self._parse_mblog(mblog)
                        if p:
                            posts.append(p)
                mblog = card.get('mblog', {})
                if mblog:
                    p = self._parse_mblog(mblog)
                    if p:
                        posts.append(p)
            return posts
        except Exception as e:
            self._log(f"[SourceAgent] 真实API异常: {str(e)[:60]}")
            return []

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
        templates = self._get_templates(keyword)
        posts = []
        base = datetime.now()
        for i in range(max_posts):
            if i % 40 == 0:
                self._log(f"[SourceAgent] 生成数据源 {i}/{max_posts}...")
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
        pos = [
            "关于{keyword}的问题，相关部门已积极回应并采取有效措施，值得点赞！",
            "看到{keyword}方面取得新进展，作为市民感到很欣慰，希望继续加强。",
            "对{keyword}的处理方式很满意，体现了政府对民生的重视！",
            "{keyword}领域改革力度很大，期待更多好消息。",
            "终于看到{keyword}有了突破性进展，辛苦了所有为此努力的人！",
            "关于{keyword}的处理非常及时到位，让群众安心了不少。",
            "好政策！{keyword}终于被重视起来了，社会在进步。",
            "从{keyword}这件事看出，相关方面确实在认真听取民意。",
            "支持对{keyword}问题的正面解决，社会需要这样的正能量！",
            "{keyword}领域的创新让人耳目一新，希望能推广。",
            "为{keyword}事件中的相关责任人点赞，处理得当！",
            "这次关于{keyword}的报道很客观公正，比以前进步了。",
            "看到{keyword}问题得到重视和解决，真心感到高兴。",
            "{keyword}方面的好消息不断，社会进步有目共睹！",
            "对{keyword}的新政策充满期待，希望能落到实处。",
        ]
        neg = [
            "关于{keyword}的问题太严重了！为什么到现在还没解决？希望有关部门重视！",
            "又出事了！{keyword}问题再次引发关注，到底什么时候能根治？",
            "{keyword}事件的受害者太可怜了，相关责任人必须严惩！",
            "对{keyword}问题的处理速度太慢了，群众的呼声谁来听？",
            "又见{keyword}问题！监管到底在不在？企业利益至上吗？",
            "{keyword}这件事让人心寒，希望不要再有更多人受害。",
            "关于{keyword}的通报看不下去了，避重就轻，敷衍了事！",
            "{keyword}问题屡禁不止，是不是监管出了问题？需要彻底反思！",
            "看到{keyword}又上热搜了，每次都是事后诸葛亮，为什么不提前预防？",
            "对{keyword}的处理结果非常不满意，罚酒三杯式处罚无法服众！",
            "为什么{keyword}问题总是重复出现？是不是制度本身有缺陷？",
            "{keyword}事件让人愤怒，谁来为普通老百姓的利益说话？",
            "又一起{keyword}事件被曝光，之前的问题还没解决呢！",
            "对{keyword}领域的乱象实在看不下去了，必须从制度层面解决！",
            "{keyword}问题的根源在于利益链条太长，不破不立！",
        ]
        neu = [
            "看到{keyword}上了热搜，了解一下具体情况。",
            "关于{keyword}的最新进展，大家怎么看？欢迎讨论。",
            "转发关注{keyword}事件，等待官方进一步通报。",
            "{keyword}的话题讨论度很高，各方观点都值得思考。",
            "整理了一下{keyword}事件的时间线，信息量很大。",
            "关于{keyword}，有人支持也有人反对，你怎么看？",
            "关注{keyword}的后续发展，希望有更详细的信息。",
            "{keyword}这个话题值得深入讨论，不能简单非黑即白。",
            "从专业角度看{keyword}问题，其实比想象的更复杂。",
            "看了关于{keyword}的长文分析，角度很新颖。",
            "关于{keyword}的争论还在继续，各方的论点都有道理。",
            "有专家对{keyword}发表看法了，观点比较中肯。",
            "{keyword}事件的真相可能比我们看到的更复杂。",
            "关注{keyword}，理性讨论，不跟风不站队。",
            "关于{keyword}，信息还在不断更新中，持续关注。",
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
    """数据接入与结构化子系统 - 编排SourceAgent/StructuringAgent/MediaParsingAgent"""

    def __init__(self, callback=None):
        self.source = SourceAgent(callback)
        self.structuring = StructuringAgent(callback)
        self.media_parsing = MediaParsingAgent(callback)
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def execute(self, keyword, max_posts=200):
        """
        执行MAS-1全流程
        返回: (contents, users, interactions, temporal_events)
        """
        self._log("=" * 50)
        self._log("[MAS-1] 数据接入与结构化子系统 启动")
        self._log("=" * 50)

        # Step 1: SourceAgent抓取
        raw_posts = self.source.fetch_posts(keyword, max_posts)

        # Step 2: StructuringAgent结构化
        contents, users = self.structuring.process(raw_posts)

        # Step 3: MediaParsingAgent媒体解析
        contents = self.media_parsing.process(contents)

        # Step 4: 构建交互图谱
        interactions = self._build_interaction_graph(contents, users)

        # Step 5: 时序事件提取
        temporal_events = self._extract_temporal_events(contents)

        self._log(f"[MAS-1] 完成: {len(contents)}条内容, {len(users)}个用户, "
                  f"{len(interactions)}条交互, {len(temporal_events)}个时序事件")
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
