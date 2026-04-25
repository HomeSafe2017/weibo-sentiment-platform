# MAS-4: 治理执行与反馈子系统
# 内部角色: GovernanceAgent / AuditAgent / FeedbackAgent / UpdateAgent

import json
import hashlib
import random
from datetime import datetime
from typing import List, Dict
from data_objects import (
    ContentObject, RiskAssessmentObject, PropagationAlertObject,
    GovernanceActionObject, FeedbackUpdateObject, UserProfileObject
)


class GovernanceAgent:
    """治理策略生成 - 基于豆包大模型"""

    def __init__(self, config, callback=None):
        self.model_name = config['llm']['model_name']
        self.base_url = config['llm']['base_url']
        self.api_key = config['llm']['api_key']
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def generate_strategy(self, contents, assessments, alerts, keyword):
        """生成治理策略和政策指导"""
        self._log("[GovernanceAgent] 调用豆包大模型生成治理策略...")

        # 统计概览
        total = len(assessments)
        risk_counts = {}
        sent_counts = {}
        escalation_counts = {}
        for rao in assessments:
            risk_counts[rao.risk_type] = risk_counts.get(rao.risk_type, 0) + 1
            sent_counts[rao.sentiment] = sent_counts.get(rao.sentiment, 0) + 1
        for a in alerts:
            escalation_counts[a.escalation_level] = escalation_counts.get(a.escalation_level, 0) + 1

        # 选取代表性帖子
        pos_posts = [c for c, r in zip(contents, assessments) if r.sentiment == '正面'][:3]
        neg_posts = [c for c, r in zip(contents, assessments) if r.sentiment == '负面'][:3]
        critical_posts = [c for c, r in zip(contents, assessments) if r.risk_level in ['high', 'critical']][:3]

        # 高扩散帖子
        high_spread = [a for a in alerts if a.spread_score >= 60][:3]

        context = f"""
## 舆情关键词: {keyword}

### 数据概览
- 总帖子数: {total}
- 情感分布: {json.dumps(sent_counts, ensure_ascii=False)}
- 舆情类型: {json.dumps(risk_counts, ensure_ascii=False)}
- 风险升级: {json.dumps(escalation_counts, ensure_ascii=False)}

### 代表性正面帖子
{self._fmt(pos_posts)}

### 代表性负面帖子
{self._fmt(neg_posts)}

### 高风险帖子
{self._fmt(critical_posts)}

### 高扩散预警
{self._fmt_alerts(high_spread)}
"""

        prompt = f"""你是一位资深的舆情分析专家和政策顾问。基于以下微博舆情监测数据，请生成完整的分析报告和治理策略。

{context}

请按照以下格式输出：

## 一、舆情概述
（用2-3段话概括当前舆情态势、主要关注点和舆论走向）

## 二、情感分析总结
（分析正、中、负面情感的深层原因和趋势）

## 三、核心舆情风险点
（列出3-5个关键风险点，每个包含：风险描述、影响范围、紧急程度、建议应对级别）

## 四、传播态势研判
（分析传播路径特征、关键节点影响、扩散趋势预测）

## 五、政策建议与应对指导
（针对每个风险点给出具体可操作的政策建议和应对措施，明确责任方和执行时间线）

## 六、舆论引导策略
（提出正面宣传和舆论引导的具体方案，包含内容方向、投放渠道、关键话术）

## 七、后续监测建议
（建议重点关注的方向和关键词、监测频率、预警阈值设置）
"""

        try:
            result = self._call_llm(prompt)
            self._log("[GovernanceAgent] 治理策略生成完成")
            return result
        except Exception as e:
            self._log(f"[GovernanceAgent] LLM调用失败: {str(e)[:80]}")
            return f"治理策略生成失败: {str(e)}"

    def generate_governance_actions(self, assessments, alerts):
        """为每条高风险内容生成治理行动"""
        actions = []
        for i, rao in enumerate(assessments):
            if rao.risk_level in ['high', 'critical']:
                alert = next((a for a in alerts if a.content_id == rao.content_id), None)
                spread = alert.spread_score if alert else 0

                if rao.risk_level == 'critical' and spread >= 70:
                    action_type = "escalate"
                    strategy = "立即启动应急响应机制，组织跨部门协同处置"
                elif rao.risk_level == 'critical':
                    action_type = "respond"
                    strategy = "及时发布官方回应，引导舆论走向，遏制不实信息传播"
                else:
                    action_type = "monitor"
                    strategy = "持续监测动态，准备预案，必要时升级响应"

                action = GovernanceActionObject(
                    action_id=hashlib.md5(f"{rao.content_id}_{datetime.now().isoformat()}".encode()).hexdigest()[:12],
                    content_ids=[rao.content_id],
                    risk_level=rao.risk_level,
                    action_type=action_type,
                    strategy=strategy,
                    policy_guidance="",
                    timeline="24小时内" if rao.risk_level == 'critical' else "48小时内",
                    responsible_party="舆情应急小组" if rao.risk_level == 'critical' else "日常监测组",
                )
                actions.append(action)

        return actions

    def _fmt(self, posts):
        lines = []
        for i, p in enumerate(posts, 1):
            text = p.text[:100] if hasattr(p, 'text') else str(p)[:100]
            lines.append(f"{i}. {text}")
        return '\n'.join(lines) if lines else '暂无'

    def _fmt_alerts(self, alerts):
        lines = []
        for a in alerts:
            lines.append(f"- 扩散指数:{a.spread_score} 趋势:{a.trend} 升级:{a.escalation_level}")
        return '\n'.join(lines) if lines else '暂无'

    def _call_llm(self, prompt):
        import requests
        url = f"{self.base_url}/chat/completions"
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.api_key}',
        }
        payload = {
            'model': self.model_name,
            'messages': [
                {'role': 'system', 'content': '你是一位资深的舆情分析专家和政策顾问，擅长从海量社交媒体数据中提炼核心观点，评估风险，并给出专业可操作的政策建议。'},
                {'role': 'user', 'content': prompt}
            ],
            'temperature': 0.7,
            'max_tokens': 4096,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=120)
        if resp.status_code == 200:
            return resp.json()['choices'][0]['message']['content']
        else:
            raise Exception(f"LLM API错误: {resp.status_code} - {resp.text[:200]}")


class AuditAgent:
    """处置记录、证据链、可追溯性"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def audit(self, actions, assessments, alerts):
        """为每个治理行动补充审计信息"""
        self._log("[AuditAgent] 生成处置审计记录...")

        for action in actions:
            # 关联风险评估证据
            related_raos = [r for r in assessments if r.content_id in action.content_ids]
            related_alerts = [a for a in alerts if a.content_id in action.content_ids]

            evidence_chain = []
            for rao in related_raos:
                evidence_chain.append({
                    "content_id": rao.content_id,
                    "risk_type": rao.risk_type,
                    "risk_level": rao.risk_level,
                    "confidence": rao.confidence,
                    "evidence": rao.evidence,
                    "boundary_review": rao.boundary_review,
                })
            for alert in related_alerts:
                evidence_chain.append({
                    "content_id": alert.content_id,
                    "spread_score": alert.spread_score,
                    "escalation_level": alert.escalation_level,
                    "trend": alert.trend,
                })

            # 写入行动的审计字段
            action.policy_guidance = json.dumps(evidence_chain, ensure_ascii=False)[:500]

        self._log(f"[AuditAgent] 审计记录完成: {len(actions)} 条")
        return actions


class FeedbackAgent:
    """收集执行结果、误判、复议"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def collect_feedback(self, actions, assessments):
        """为每个行动生成反馈模板"""
        self._log("[FeedbackAgent] 生成反馈模板...")

        feedbacks = []
        for action in actions:
            # 模拟初始反馈状态(未执行)
            fb = FeedbackUpdateObject(
                update_id=hashlib.md5(f"fb_{action.action_id}".encode()).hexdigest()[:12],
                action_id=action.action_id,
                feedback_type="pending",   # 待执行
                human_decision="",
                rule_updates=[],
                corpus_updates=[],
                model_update_flag=False,
                timestamp=datetime.now().isoformat(),
            )
            feedbacks.append(fb)

        self._log(f"[FeedbackAgent] 反馈模板就绪: {len(feedbacks)} 条")
        return feedbacks


class UpdateAgent:
    """推动规则库、语料库、模型更新"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def suggest_updates(self, assessments, feedbacks):
        """基于分析结果和反馈建议规则/语料/模型更新"""
        self._log("[UpdateAgent] 评估规则/语料/模型更新需求...")

        rule_updates = []
        corpus_updates = []
        model_update = False

        # 规则更新建议
        uncertain_count = sum(1 for a in assessments if a.uncertain_flag)
        if uncertain_count > 5:
            rule_updates.append(f"有{uncertain_count}条低置信度分类，建议增加该领域的分类规则")

        novel_risk_count = sum(1 for a in assessments if a.risk_type == '其他' and a.sentiment == '负面')
        if novel_risk_count > 3:
            rule_updates.append(f"有{novel_risk_count}条负面内容归为'其他'类，建议增设细分舆情类型")

        # 语料更新建议
        youth_flagged = [a for a in assessments if a.youth_culture_flags]
        if youth_flagged:
            corpus_updates.append(f"发现{len(youth_flagged)}条含网络黑话/谐音梗的内容，建议更新语料库")

        # 模型更新建议
        low_conf = sum(1 for a in assessments if a.confidence < 0.3)
        if low_conf > len(assessments) * 0.2:
            model_update = True

        update_suggestion = {
            'rule_updates': rule_updates,
            'corpus_updates': corpus_updates,
            'model_update_flag': model_update,
            'summary': f"规则更新{len(rule_updates)}项, 语料更新{len(corpus_updates)}项, "
                       f"模型优化{'需要' if model_update else '暂不需要'}",
        }

        self._log(f"[UpdateAgent] {update_suggestion['summary']}")
        return update_suggestion


class MAS4:
    """治理执行与反馈子系统 - 编排4个Agent"""

    def __init__(self, config, callback=None):
        self.governance = GovernanceAgent(config, callback)
        self.audit = AuditAgent(callback)
        self.feedback = FeedbackAgent(callback)
        self.update = UpdateAgent(callback)
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def execute(self, contents, assessments, alerts, keyword):
        """
        执行MAS-4全流程
        输入: 前三个MAS的输出
        输出: (report_text, actions, feedbacks, update_suggestion)
        """
        self._log("=" * 50)
        self._log("[MAS-4] 治理执行与反馈子系统 启动")
        self._log("=" * 50)

        # Step 1: GovernanceAgent - 治理策略
        report_text = self.governance.generate_strategy(contents, assessments, alerts, keyword)

        # Step 2: GovernanceAgent - 生成治理行动
        actions = self.governance.generate_governance_actions(assessments, alerts)

        # Step 3: AuditAgent - 审计
        actions = self.audit.audit(actions, assessments, alerts)

        # Step 4: FeedbackAgent - 反馈模板
        feedbacks = self.feedback.collect_feedback(actions, assessments)

        # Step 5: UpdateAgent - 更新建议
        update_suggestion = self.update.suggest_updates(assessments, feedbacks)

        self._log(f"[MAS-4] 完成: 报告{len(report_text)}字, "
                  f"行动{len(actions)}条, 反馈{len(feedbacks)}条")
        return report_text, actions, feedbacks, update_suggestion
