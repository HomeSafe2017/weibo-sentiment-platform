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

        # 2. 获取类别embeddings
        self._log("[RiskClassifierAgent] 获取情感类别向量...")
        sent_embs = self.multimodal.get_embeddings(self.sentiment_categories)

        self._log("[RiskClassifierAgent] 获取舆情类型向量...")
        opt_embs = self.multimodal.get_embeddings(self.opinion_types)

        # 3. 逐条分类
        self._log("[RiskClassifierAgent] 执行分类判定...")
        results = []

        for i, content in enumerate(contents):
            emb = post_embs[i]

            # 情感分类
            sent_scores = {}
            for j, cat in enumerate(self.sentiment_categories):
                if j < len(sent_embs):
                    sent_scores[cat] = self.multimodal._cosine_similarity(emb, sent_embs[j])
                else:
                    sent_scores[cat] = 0.0
            sentiment = max(sent_scores, key=sent_scores.get)

            # 舆情类型分类
            opt_scores = {}
            for j, opt in enumerate(self.opinion_types):
                if j < len(opt_embs):
                    opt_scores[opt] = self.multimodal._cosine_similarity(emb, opt_embs[j])
                else:
                    opt_scores[opt] = 0.0
            opinion_type = max(opt_scores, key=opt_scores.get)

            # 风险等级判定
            confidence = max(sent_scores.values())
            risk_level = self._determine_risk_level(sentiment, confidence, content)

            # 提取证据
            evidence = self._extract_evidence(content.text, sentiment)

            rao = RiskAssessmentObject(
                content_id=content.content_id,
                risk_type=opinion_type,
                risk_level=risk_level,
                evidence=evidence,
                confidence=round(confidence, 4),
                sentiment=sentiment,
                sentiment_scores={k: round(v, 4) for k, v in sent_scores.items()},
                embedding_vector=emb if emb != [0.0] * 1024 else [],
            )
            results.append(rao)

        self._log(f"[RiskClassifierAgent] 分类完成: {len(results)} 条")
        return results

    def _determine_risk_level(self, sentiment, confidence, content):
        """综合判定风险等级"""
        if sentiment == '负面' and confidence > 0.6:
            return 'high'
        elif sentiment == '负面':
            return 'medium'
        elif sentiment == '中性' and confidence > 0.7:
            return 'low'
        elif sentiment == '正面':
            return 'low'
        else:
            return 'medium'

    def _extract_evidence(self, text, sentiment):
        """提取关键证据短语"""
        evidence = []
        risk_keywords = {
            '严重', '恶劣', '违法', '犯罪', '黑心', '骗', '坑',
            '投诉', '举报', '维权', '曝光', '追责', '严惩',
            '失望', '愤怒', '心寒', '可怕', '恐怖', '震惊',
            '污染', '泄露', '隐患', '事故', '伤亡', '损失',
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
            # 规则1: 置信度过低 → 需人工复核
            if rao.confidence < 0.3:
                rao.uncertain_flag = True
                rao.boundary_review = "置信度过低(<0.3)，建议人工复核"
                reviewed_count += 1
                continue

            # 规则2: 正面情感但标记高风险 → 矛盾，需复核
            if rao.sentiment == '正面' and rao.risk_level in ['high', 'critical']:
                rao.uncertain_flag = True
                rao.boundary_review = "正面情感但高风险标记，分类矛盾，需复核"
                reviewed_count += 1
                continue

            # 规则3: 负面+高置信度 → critical升级
            if rao.sentiment == '负面' and rao.confidence > 0.7:
                rao.risk_level = 'critical'
                rao.boundary_review = "负面高置信度，升级为critical"

            # 规则4: 证据充分 → 确认
            if rao.evidence and len(rao.evidence) >= 2:
                rao.boundary_review = f"证据充分({len(rao.evidence)}条)，分类确认"
            elif not rao.evidence and rao.sentiment == '负面':
                rao.uncertain_flag = True
                rao.boundary_review = "负面判定但无直接证据，建议复核"
                reviewed_count += 1
                continue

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
