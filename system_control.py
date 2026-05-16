# SystemControlCenter: 任务编排 / 接口治理 / 冲突协调 / 演化控制
# Human-in-the-Loop: 人工介入治理层

import json
import time
import hashlib
from datetime import datetime
from typing import List, Dict, Optional, Callable
from data_objects import (
    ContentObject, UserProfileObject, RiskAssessmentObject,
    PropagationAlertObject, GovernanceActionObject, FeedbackUpdateObject, TaskState
)
from mas1_data_access import MAS1
from mas2_risk_identification import MAS2
from mas3_propagation import MAS3
from mas4_governance import MAS4


class SystemControlCenter:
    """
    系统控制中心 - PPT架构核心
    职责: 任务编排 / 接口治理 / 冲突协调 / 演化控制
    """

    def __init__(self, config, callback=None):
        self.config = config
        self.callback = callback
        self.mas1 = MAS1(callback)
        self.mas2 = MAS2(config, callback)
        self.mas3 = MAS3(callback)
        self.mas4 = MAS4(config, callback)
        self.task_state = None
        self.history = []  # 演化历史

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    # ============================================================
    # 任务编排 - 按MAS层级顺序执行
    # ============================================================

    def execute_full_pipeline(self, keyword, max_posts=200):
        """执行完整4层MAS流水线"""
        task_id = hashlib.md5(f"{keyword}_{datetime.now().isoformat()}".encode()).hexdigest()[:12]
        self.task_state = TaskState(
            task_id=task_id,
            keyword=keyword,
            status="created",
            current_mas=0,
            created_time=datetime.now().isoformat(),
        )

        self._log(f"[SCC] 任务 {task_id} 创建，关键词: {keyword}")
        results = {}

        try:
            # ---- MAS-1: 数据抓取与结构化 ----
            self.task_state.status = "mas1"
            self.task_state.current_mas = 1
            self._log("[SCC] ═══ MAS-1 数据抓取与结构化 ═══")
            t0 = time.time()
            contents, users, interactions, temporal_events = self.mas1.execute(keyword, max_posts)
            self.task_state.mas1_output = {
                'content_count': len(contents),
                'user_count': len(users),
                'interaction_count': len(interactions),
                'temporal_event_count': len(temporal_events),
            }
            results['contents'] = contents
            results['users'] = users
            results['interactions'] = interactions
            results['temporal_events'] = temporal_events
            self._log(f"[SCC] MAS-1 完成 ({time.time()-t0:.1f}s)")

            # 接口治理: 检查MAS-1输出格式
            if not self._validate_mas1_output(contents, users):
                self.task_state.status = "failed"
                self.task_state.error_log.append("MAS-1输出格式校验失败")
                return None

            # ---- MAS-2: 内容理解与风险识别 ----
            self.task_state.status = "mas2"
            self.task_state.current_mas = 2
            self._log("[SCC] ═══ MAS-2 内容理解与风险识别 ═══")
            t0 = time.time()
            assessments = self.mas2.execute(contents)
            self.task_state.mas2_output = {
                'assessment_count': len(assessments),
                'risk_distribution': self._count_by_field(assessments, 'risk_level'),
                'sentiment_distribution': self._count_by_field(assessments, 'sentiment'),
                'uncertain_count': sum(1 for a in assessments if a.uncertain_flag),
            }
            results['assessments'] = assessments
            self._log(f"[SCC] MAS-2 完成 ({time.time()-t0:.1f}s)")

            # 接口治理: 检查MAS-2输出
            if not self._validate_mas2_output(assessments):
                self.task_state.status = "failed"
                self.task_state.error_log.append("MAS-2输出格式校验失败")
                return None

            # ---- 冲突协调: 检查是否需要人工介入 ----
            uncertain_items = [a for a in assessments if a.uncertain_flag]
            if len(uncertain_items) > len(assessments) * 0.3:
                self.task_state.human_intervention_required = True
                self.task_state.human_intervention_reason = (
                    f"MAS-2中有{len(uncertain_items)}条({len(uncertain_items)*100//len(assessments)}%)"
                    f"标记为不确定，超过30%阈值，建议人工复核后继续"
                )
                self._log(f"[SCC] ⚠ 人工介入建议: {self.task_state.human_intervention_reason}")

            # ---- MAS-3: 传播研判与风险升级 ----
            self.task_state.status = "mas3"
            self.task_state.current_mas = 3
            self._log("[SCC] ═══ MAS-3 传播研判与风险升级 ═══")
            t0 = time.time()
            alerts = self.mas3.execute(contents, assessments, users)
            self.task_state.mas3_output = {
                'alert_count': len(alerts),
                'escalation_distribution': self._count_by_field(alerts, 'escalation_level'),
                'trend_distribution': self._count_by_field(alerts, 'trend'),
                'novel_pattern_count': sum(1 for a in alerts if a.novel_pattern_flag),
            }
            results['alerts'] = alerts
            self._log(f"[SCC] MAS-3 完成 ({time.time()-t0:.1f}s)")

            # ---- MAS-4: 治理执行与反馈 ----
            self.task_state.status = "mas4"
            self.task_state.current_mas = 4
            self._log("[SCC] ═══ MAS-4 治理执行与反馈 ═══")
            t0 = time.time()
            report_text, actions, feedbacks, update_suggestion = self.mas4.execute(
                contents, assessments, alerts, keyword
            )
            self.task_state.mas4_output = {
                'report_length': len(report_text),
                'action_count': len(actions),
                'feedback_count': len(feedbacks),
                'update_suggestion': update_suggestion,
            }
            results['report_text'] = report_text
            results['actions'] = actions
            results['feedbacks'] = feedbacks
            results['update_suggestion'] = update_suggestion
            self._log(f"[SCC] MAS-4 完成 ({time.time()-t0:.1f}s)")

            # ---- 完成 ----
            self.task_state.status = "completed"
            self._log(f"[SCC] 任务 {task_id} 全流程完成 ✓")

            # 记录演化历史
            self.history.append({
                'task_id': task_id,
                'keyword': keyword,
                'timestamp': datetime.now().isoformat(),
                'summary': {
                    'contents': len(contents),
                    'assessments': len(assessments),
                    'alerts': len(alerts),
                    'actions': len(actions),
                }
            })

            return results

        except Exception as e:
            self.task_state.status = "failed"
            self.task_state.error_log.append(f"MAS-{self.task_state.current_mas}异常: {str(e)}")
            self._log(f"[SCC] 任务失败: {str(e)}")
            raise

    # ============================================================
    # 接口治理 - 校验各MAS输出格式
    # ============================================================

    def _validate_mas1_output(self, contents, users):
        """检查MAS-1输出是否合规"""
        if not contents:
            self._log("[SCC-接口治理] MAS-1输出为空")
            return True  # 允许空结果(可能是关键词无匹配)
        for c in contents:
            if not isinstance(c, ContentObject):
                self._log("[SCC-接口治理] MAS-1输出包含非ContentObject对象")
                return False
        return True

    def _validate_mas2_output(self, assessments):
        """检查MAS-2输出是否合规"""
        if not assessments:
            self._log("[SCC-接口治理] MAS-2输出为空")
            return True
        for a in assessments:
            if not isinstance(a, RiskAssessmentObject):
                self._log("[SCC-接口治理] MAS-2输出包含非RiskAssessmentObject对象")
                return False
            if a.risk_level not in ['low', 'medium', 'high', 'critical']:
                self._log(f"[SCC-接口治理] MAS-2输出包含非法risk_level: {a.risk_level}")
                return False
        return True

    # ============================================================
    # 冲突协调 - 处理MAS间的判定冲突
    # ============================================================

    def resolve_conflicts(self, assessments, alerts):
        """协调MAS-2和MAS-3之间的冲突"""
        conflicts = []
        for rao, alert in zip(assessments, alerts):
            # 冲突1: MAS-2判定low但MAS-3扩散指数高
            if rao.risk_level == 'low' and alert.spread_score >= 70:
                conflicts.append({
                    'type': 'risk_spread_mismatch',
                    'content_id': rao.content_id,
                    'mas2_risk': rao.risk_level,
                    'mas3_spread': alert.spread_score,
                    'resolution': 'escalate_to_medium',
                })
                rao.risk_level = 'medium'  # 升级

            # 冲突2: MAS-2判定critical但MAS-3扩散低
            if rao.risk_level == 'critical' and alert.spread_score < 20:
                conflicts.append({
                    'type': 'risk_spread_mismatch',
                    'content_id': rao.content_id,
                    'mas2_risk': rao.risk_level,
                    'mas3_spread': alert.spread_score,
                    'resolution': 'flag_for_review',
                })
                rao.uncertain_flag = True
                rao.boundary_review = "高风险但低扩散，可能为孤立事件，建议复核"

        if conflicts:
            self._log(f"[SCC-冲突协调] 发现并处理 {len(conflicts)} 处MAS间冲突")
        return assessments, alerts, conflicts

    # ============================================================
    # 演化控制 - 基于反馈推动系统演化
    # ============================================================

    def evolve(self, feedbacks: List[FeedbackUpdateObject], update_suggestion: Dict):
        """基于反馈闭环推动系统演化"""
        self._log("[SCC-演化控制] 评估反馈闭环...")

        evolution_actions = []

        # 统计反馈
        if feedbacks:
            fb_types = {}
            for fb in feedbacks:
                fb_types[fb.feedback_type] = fb_types.get(fb.feedback_type, 0) + 1

            # 如果有误判反馈，触发规则更新
            false_pos = fb_types.get('false_positive', 0)
            false_neg = fb_types.get('false_negative', 0)

            if false_pos > 0:
                evolution_actions.append(
                    f"检测到{false_pos}例误报(false_positive)，建议调整分类阈值降低灵敏度"
                )
            if false_neg > 0:
                evolution_actions.append(
                    f"检测到{false_neg}例漏报(false_negative)，建议调整分类阈值提高灵敏度"
                )

        # 应用update_suggestion
        if update_suggestion:
            for rule in update_suggestion.get('rule_updates', []):
                evolution_actions.append(f"[规则演化] {rule}")
            for corpus in update_suggestion.get('corpus_updates', []):
                evolution_actions.append(f"[语料演化] {corpus}")
            if update_suggestion.get('model_update_flag'):
                evolution_actions.append("[模型演化] 建议重新训练或微调分类模型")

        self._log(f"[SCC-演化控制] 生成 {len(evolution_actions)} 条演化行动")
        return evolution_actions

    # ============================================================
    # 工具方法
    # ============================================================

    def _count_by_field(self, items, field):
        counts = {}
        for item in items:
            val = getattr(item, field, 'unknown')
            counts[val] = counts.get(val, 0) + 1
        return counts

    def get_task_summary(self):
        """获取当前任务摘要"""
        if not self.task_state:
            return {}
        return self.task_state.to_dict()


class HumanInTheLoop:
    """
    人工介入治理层
    提供复核/裁决/标注/反馈接口
    """

    def __init__(self, callback=None):
        self.callback = callback
        self.pending_reviews = []
        self.completed_reviews = []

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def collect_pending_reviews(self, assessments):
        """收集需要人工复核的条目"""
        self.pending_reviews = [
            rao for rao in assessments if rao.uncertain_flag
        ]
        self._log(f"[HITL] 收集 {len(self.pending_reviews)} 条待复核项")
        return self.pending_reviews

    def review_item(self, content_id, decision, new_risk_level=None, new_sentiment=None, note=""):
        """
        人工复核单条
        decision: confirm / override / dismiss
        """
        rao = next((r for r in self.pending_reviews if r.content_id == content_id), None)
        if not rao:
            self._log(f"[HITL] 未找到待复核项: {content_id}")
            return None

        review_result = {
            'content_id': content_id,
            'decision': decision,
            'original_risk_level': rao.risk_level,
            'original_sentiment': rao.sentiment,
            'new_risk_level': new_risk_level or rao.risk_level,
            'new_sentiment': new_sentiment or rao.sentiment,
            'note': note,
            'timestamp': datetime.now().isoformat(),
        }

        if decision == 'override':
            if new_risk_level:
                rao.risk_level = new_risk_level
            if new_sentiment:
                rao.sentiment = new_sentiment
            rao.uncertain_flag = False
            rao.boundary_review = f"人工覆写: {note}"
        elif decision == 'confirm':
            rao.uncertain_flag = False
            rao.boundary_review = f"人工确认: {note}"
        elif decision == 'dismiss':
            rao.uncertain_flag = False
            rao.boundary_review = f"人工驳回: {note}"

        self.pending_reviews = [r for r in self.pending_reviews if r.content_id != content_id]
        self.completed_reviews.append(review_result)
        self._log(f"[HITL] 复核完成: {content_id} → {decision}")

        # 生成反馈对象
        fb = FeedbackUpdateObject(
            update_id=hashlib.md5(f"hitl_{content_id}".encode()).hexdigest()[:12],
            action_id="",
            feedback_type="false_positive" if decision == 'dismiss' else "correct" if decision == 'confirm' else "partial",
            human_decision=decision,
            rule_updates=[note] if note else [],
            corpus_updates=[],
            model_update_flag=False,
            timestamp=datetime.now().isoformat(),
        )
        return fb

    def get_review_stats(self):
        """获取复核统计"""
        return {
            'pending': len(self.pending_reviews),
            'completed': len(self.completed_reviews),
            'decisions': {
                'confirm': sum(1 for r in self.completed_reviews if r['decision'] == 'confirm'),
                'override': sum(1 for r in self.completed_reviews if r['decision'] == 'override'),
                'dismiss': sum(1 for r in self.completed_reviews if r['decision'] == 'dismiss'),
            }
        }
