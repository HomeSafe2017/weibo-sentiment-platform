# MAS-2: 内容理解与风险识别子系统
# 内部角色: MultimodalAgent / YouthCultureAgent / RiskClassifierAgent / RuleReviewAgent

import requests
import json
import numpy as np
from typing import List, Dict
from data_objects import ContentObject, RiskAssessmentObject


class MultimodalAgent:
    """多模态语义理解 - 基于SiliconFlow Embeddings"""

    def __init__(self, config, callback=None):
        self.api_key = config['siliconflow']['api_key']
        self.base_url = config['siliconflow']['base_url']
        self.model = config['siliconflow']['model']
        self.dimensions = config['siliconflow'].get('dimensions', 1024)
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def get_embeddings(self, texts, batch_size=20):
        """调用SiliconFlow API获取embedding向量"""
        all_embeddings = []
        total = len(texts)

        for i in range(0, total, batch_size):
            batch = texts[i:i + batch_size]
            self._log(f"[MultimodalAgent] 生成嵌入向量: {min(i+batch_size, total)}/{total}")

            try:
                resp = requests.post(
                    self.base_url,
                    headers={
                        'Authorization': f'Bearer {self.api_key}',
                        'Content-Type': 'application/json',
                    },
                    json={
                        'model': self.model,
                        'input': batch,
                        'encoding_format': 'float',
                    },
                    timeout=60
                )

                if resp.status_code == 200:
                    data = resp.json()
                    sorted_data = sorted(data['data'], key=lambda x: x['index'])
                    for item in sorted_data:
                        all_embeddings.append(item['embedding'])
                else:
                    self._log(f"[MultimodalAgent] API错误 {resp.status_code}: {resp.text[:80]}")
                    for _ in batch:
                        all_embeddings.append([0.0] * self.dimensions)
            except Exception as e:
                self._log(f"[MultimodalAgent] 请求异常: {str(e)[:60]}")
                for _ in batch:
                    all_embeddings.append([0.0] * self.dimensions)

        return all_embeddings

    def _cosine_similarity(self, a, b):
        a_arr = np.array(a)
        b_arr = np.array(b)
        norm_a = np.linalg.norm(a_arr)
        norm_b = np.linalg.norm(b_arr)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a_arr, b_arr) / (norm_a * norm_b))


class YouthCultureAgent:
    """青少年圈层黑话、谐音梗、隐喻识别"""

    # 常见网络黑话/谐音梗/隐喻词典
    SLANG_DICT = {
        'yyds': '永远的神(极度赞美)', 'xswl': '笑死我了',
        'awsl': '啊我死了(可爱到不行)', 'zqsg': '真情实感',
        'u1s1': '有一说一', 'xjj': '小姐姐', 'nsdd': '你说得对',
        'plmm': '漂亮妹妹', 'pyq': '朋友圈', 'bdjw': '不懂就问',
        'srds': '虽然但是', 'jrm': '家人们', '栓Q': 'thank you(无奈)',
        '绝绝子': '极度(好或坏)', '摆烂': '放弃抵抗/不作为',
        '内卷': '过度竞争', '躺平': '消极抵抗/不参与竞争',
        '卷王': '过度努力的人', '韭菜': '被收割的普通人',
        '割韭菜': '重复收割利益', '打工人': '上班族(自嘲)',
        '社死': '社会性死亡(极度尴尬)', '摸鱼': '上班偷懒',
        '带薪摸鱼': '上班偷懒', 'emo': '情绪低落',
        '破防': '心理防线被击穿', '下头': '扫兴/令人失望',
        '上头': '令人兴奋', '无语子': '非常无语',
        '大无语': '非常无语', '麻了': '麻木/无奈',
        '润了': '跑了/离开', '赢麻了': '赢得太多了',
        '格局小了': '视野狭窄', '别管': '不用管/无所谓',
        '真香': '打脸/改变看法', '懂的都懂': '不便明说',
        '细狗': '瘦弱(贬义)', '普信': '普通却自信(贬义)',
        '泰裤辣': '太酷了', '遥遥领先': '大幅领先(反讽用)',
        '遥先': '遥遥领先简写', '上岸': '成功/被录取',
        '小作文': '长篇控诉/揭露文', '塌房': '偶像丑闻曝光',
        '翻车': '事情败露/出问题', '吃瓜': '围观事件',
        '瓜': '八卦/事件', '锤': '证据/实锤',
        '实锤': '确凿证据', '洗白': '澄清/辩解',
        '带节奏': '引导舆论', '节奏': '舆论导向',
        '网暴': '网络暴力', '人肉': '人肉搜索',
        '造谣': '编造谣言', '传谣': '传播谣言',
        '带哥': '带头的人', '水军': '付费发帖者',
        '控评': '控制评论导向', '买热搜': '花钱上热搜',
        '撤热搜': '花钱下热搜', '封口费': '沉默报酬',
        '保护伞': '背后保护势力', '甩锅': '推卸责任',
        '背锅': '承担责任(非自身)', '和稀泥': '模糊处理',
    }

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def detect(self, text):
        """检测文本中的黑话/谐音梗/隐喻，返回标记列表"""
        flags = []
        text_lower = text.lower()
        for slang, explanation in self.SLANG_DICT.items():
            if slang in text_lower:
                flags.append(f"{slang}→{explanation}")
        return flags


class RiskClassifierAgent:
    """风险类型与等级初判 - 基于Embedding相似度分类"""

    def __init__(self, config, callback=None):
        self.config = config
        self.sentiment_categories = config['sentiment']['categories']
        self.opinion_types = config['sentiment']['opinion_types']
        self.callback = callback
        self.multimodal = MultimodalAgent(config, callback)

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def classify(self, contents: List[ContentObject]) -> List[RiskAssessmentObject]:
        """对所有内容进行情感+舆情分类"""
        self._log("[RiskClassifierAgent] 开始情感与风险分类...")

        texts = [c.text for c in contents]

        # 1. 获取帖子embeddings
        self._log("[RiskClassifierAgent] 获取帖子嵌入向量...")
        post_embs = self.multimodal.get_embeddings(texts)

        # 2. 使用描述句锚点获取类别embeddings（比单字标签语义更丰富）
        self._log("[RiskClassifierAgent] 获取情感类别向量...")
        sent_anchors = {
            '正面': '表达对某人或某事的支持、赞扬、满意、肯定或积极评价。内容令人感到高兴、鼓舞、欣慰或充满希望，体现了认可和正向态度。',
            '负面': '表达对某人或某事的批评、不满、担忧、愤怒、讽刺或负面评价。内容令人感到失望、愤怒、心寒、不安或恶心，体现了反对和负面态度。',
            '中性': '客观陈述事实、分享信息、转发消息或询问问题，没有明显的正面或负面情感倾向。内容是中立的描述、一般性讨论或信息传递。',
        }
        sent_labels = list(sent_anchors.keys())
        sent_descs = list(sent_anchors.values())
        sent_embs = self.multimodal.get_embeddings(sent_descs)

        self._log("[RiskClassifierAgent] 获取舆情类型向量...")
        opt_anchors = {
            '积极讨论': '人们对这个话题进行了积极的讨论，表达了支持和乐观的态度，整体氛围友好向上。',
            '消极讨论': '人们对这个话题进行了消极的讨论，表达了不满和批评，整体氛围负面。',
            '中立讨论': '人们对这个话题进行了中立的讨论，各自表达了不同的看法，没有明显倾向。',
            '事实分享': '分享关于这个话题的事实、数据、新闻或信息，主要是信息传递而非表达观点。',
            '观点表达': '表达个人对这个话题的看法、立场或见解，带有明显的主观判断。',
            '其他': '与以上类别都不匹配的其他类型内容。',
        }
        opt_labels = list(opt_anchors.keys())
        opt_descs = list(opt_anchors.values())
        opt_embs = self.multimodal.get_embeddings(opt_descs)

        # 3. 逐条分类（使用softmax归一化置信度）
        self._log("[RiskClassifierAgent] 执行分类判定...")
        results = []

        for i, content in enumerate(contents):
            emb = post_embs[i]

            # 情感分类（用描述句锚点）
            sent_scores = {}
            for j, cat in enumerate(sent_labels):
                if j < len(sent_embs):
                    sent_scores[cat] = self.multimodal._cosine_similarity(emb, sent_embs[j])
                else:
                    sent_scores[cat] = 0.0
            sentiment = max(sent_scores, key=sent_scores.get)

            # 舆情类型分类（用描述句锚点）
            opt_scores = {}
            for j, opt in enumerate(opt_labels):
                if j < len(opt_embs):
                    opt_scores[opt] = self.multimodal._cosine_similarity(emb, opt_embs[j])
                else:
                    opt_scores[opt] = 0.0
            opinion_type = max(opt_scores, key=opt_scores.get)

            # Step 1: 3类softmax置信度
            import math
            sims = list(sent_scores.values())
            exp_sims = [math.exp(s * 10) for s in sims]
            sum_exp = sum(exp_sims)
            probs = [e / sum_exp for e in exp_sims] if sum_exp > 0 else [0.0] * len(exp_sims)
            confidence = max(probs)

            # Step 2: 反问/讽刺检测（用正负分差距判断阴阳怪气）
            # 原理：正常正面文本的正分远高于负分；
            # 阴阳怪气/反问句表面说好话，但嵌入上正负分非常接近
            is_sarcasm = False
            if sentiment in ('正面', '中性'):
                pos_sim = sent_scores['正面']
                neg_sim = sent_scores['负面']
                gap_ratio = pos_sim / max(neg_sim, 0.001)
                # 规则A: gap很小(正负分几乎一样) → 阴阳怪气
                # 规则B: 正负分都较高(文本同时含正负信号) → 阴阳怪气
                if gap_ratio < 1.15 or (pos_sim > 0.28 and neg_sim > 0.25):
                    is_sarcasm = True
                    sentiment = '负面'
                    exp_neg = math.exp(neg_sim * 10)
                    exp_neu = math.exp(sent_scores['中性'] * 10)
                    sum_exp2 = exp_neg + exp_neu
                    confidence = exp_neg / sum_exp2 if sum_exp2 > 0 else 0.5

            risk_level = self._determine_risk_level(sentiment, confidence, content)

            # 提取证据
            evidence = self._extract_evidence(content.text, sentiment)

            sent_scores_clean = {k: round(v, 4) for k, v in sent_scores.items()}
            if is_sarcasm:
                if not evidence:
                    evidence = ["[反问/讽刺语气]"]
                elif "[反问/讽刺语气]" not in str(evidence):
                    evidence.insert(0, "[反问/讽刺语气]")

            rao = RiskAssessmentObject(
                content_id=content.content_id,
                risk_type=opinion_type,
                risk_level=risk_level,
                evidence=evidence,
                confidence=round(confidence, 4),
                sentiment=sentiment,
                sentiment_scores=sent_scores_clean,
                embedding_vector=emb if emb != [0.0] * 1024 else [],
            )
            results.append(rao)

        self._log(f"[RiskClassifierAgent] 分类完成: {len(results)} 条")
        return results

    def _determine_risk_level(self, sentiment, confidence, content):
        """综合判定风险等级 - 不预设领域偏见"""
        if sentiment == '负面' and confidence > 0.75:
            return 'medium'
        elif sentiment == '负面':
            return 'low'
        elif sentiment == '正面':
            return 'low'
        else:
            return 'low'

    def _extract_evidence(self, text, sentiment):
        """提取关键证据短语 - 使用通用情感关键词，不偏袒任何领域"""
        evidence = []
        # 纯通用情感关键词 — 仅做证据提取参考，不用于分类判定
        risk_keywords = {
            '失望', '愤怒', '心寒', '震惊', '恶心',
            '危险', '担心', '害怕', '恐怖',
            '虚假', '欺骗', '造假',
        }
        for kw in risk_keywords:
            if kw in text:
                # 提取包含关键词的句子片段
                idx = text.find(kw)
                start = max(0, idx - 10)
                end = min(len(text), idx + len(kw) + 10)
                fragment = text[start:end]
                evidence.append(fragment)
        return evidence[:5]  # 最多5条证据


class RuleReviewAgent:
    """规则审议与边界复核 - 检查分类是否越界/需人工介入"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def review(self, assessments: List[RiskAssessmentObject]) -> List[RiskAssessmentObject]:
        """审议每条分类结果，标记需人工复核的条目"""
        self._log("[RuleReviewAgent] 开始规则审议与边界复核...")
        reviewed_count = 0

        for rao in assessments:
            # 规则1: 置信度极低 + 无证据支撑 + 非中性 → 需人工复核
            if rao.confidence < 0.12:
                if not rao.evidence:
                    rao.uncertain_flag = True
                    rao.boundary_review = "置信度极低且无关键词证据，建议人工复核"
                    reviewed_count += 1
                    continue
                # 有证据即使低置信度也通过
                rao.boundary_review = f"置信度偏低但有关键词证据({len(rao.evidence)}条)，分类确认"

            # 规则2: 正面情感但标记高风险 → 矛盾，需复核
            if rao.sentiment == '正面' and rao.risk_level in ['high', 'critical']:
                rao.uncertain_flag = True
                rao.boundary_review = "正面情感但高风险标记，分类矛盾，需复核"
                reviewed_count += 1
                continue

            # 规则3: 负面+高置信度 → 标记为medium风险（不过度升级）
            if rao.sentiment == '负面' and rao.confidence > 0.7:
                rao.risk_level = 'medium'
                rao.boundary_review = "负面高置信度，标记medium风险"

            # 规则4: 设置边界审核说明（证据仅做展示参考，不用于决策是否复核）
            if rao.evidence and len(rao.evidence) >= 1:
                if rao.sentiment == '负面':
                    rao.boundary_review = f"负面情感+关键词证据({len(rao.evidence)}条)"
                else:
                    rao.boundary_review = f"关键词证据({len(rao.evidence)}条)"
            else:
                # 无证据不标记复核 — 语义嵌入分类结果本身可信
                if rao.sentiment == '负面':
                    rao.boundary_review = "负面情感（语义判定，无特定关键词）"
                else:
                    rao.boundary_review = f"{rao.sentiment}情感（语义判定）"

        self._log(f"[RuleReviewAgent] 复核完成: {reviewed_count} 条标记需人工介入")
        return assessments


class MAS2:
    """内容理解与风险识别子系统 - 编排4个Agent"""

    def __init__(self, config, callback=None):
        self.youth_culture = YouthCultureAgent(callback)
        self.risk_classifier = RiskClassifierAgent(config, callback)
        self.rule_review = RuleReviewAgent(callback)
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def execute(self, contents: List[ContentObject]) -> List[RiskAssessmentObject]:
        """
        执行MAS-2全流程
        输入: MAS-1输出的ContentObject列表
        输出: RiskAssessmentObject列表
        """
        self._log("=" * 50)
        self._log("[MAS-2] 内容理解与风险识别子系统 启动")
        self._log("=" * 50)

        # Step 1: YouthCultureAgent - 黑话识别
        self._log("[MAS-2] Step1: 圈层黑话与隐喻识别...")
        for c in contents:
            flags = self.youth_culture.detect(c.text)
            # 存储到content对象（后面会用到）
            c._youth_flags = flags

        # Step 2: RiskClassifierAgent - 风险分类
        self._log("[MAS-2] Step2: 多模态语义理解与风险分类...")
        assessments = self.risk_classifier.classify(contents)

        # Step 3: 将黑话标记写入assessment
        for i, rao in enumerate(assessments):
            if i < len(contents) and hasattr(contents[i], '_youth_flags'):
                rao.youth_culture_flags = contents[i]._youth_flags

        # Step 4: RuleReviewAgent - 规则审议
        self._log("[MAS-2] Step3: 规则审议与边界复核...")
        assessments = self.rule_review.review(assessments)

        # 统计
        risk_counts = {'low': 0, 'medium': 0, 'high': 0, 'critical': 0}
        uncertain_count = 0
        for rao in assessments:
            risk_counts[rao.risk_level] = risk_counts.get(rao.risk_level, 0) + 1
            if rao.uncertain_flag:
                uncertain_count += 1

        self._log(f"[MAS-2] 完成: 风险分布={risk_counts}, 需人工复核={uncertain_count}")
        return assessments
