# MAS-3: 传播研判与风险升级子系统
# 内部角色: DiffusionAgent / ForecastAgent / RiskExplorerAgent

import json
import random
import hashlib
from datetime import datetime
from typing import List, Dict
from data_objects import ContentObject, RiskAssessmentObject, PropagationAlertObject, UserProfileObject


class DiffusionAgent:
    """传播路径与关键节点识别"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def analyze(self, contents, assessments, users):
        """分析传播路径，识别关键传播节点"""
        self._log("[DiffusionAgent] 分析传播路径与关键节点...")

        alerts = []

        for i, rao in enumerate(assessments):
            content = contents[i] if i < len(contents) else None
            if not content:
                continue

            # 计算传播扩散指数(0-100)
            spread_score = self._calc_spread_score(content, rao, users)

            # 识别关键传播节点
            key_nodes = self._find_key_nodes(content, users)

            # 构建传播路径
            diffusion_path = self._build_diffusion_path(content, rao, key_nodes)

            alert = PropagationAlertObject(
                content_id=rao.content_id,
                spread_score=spread_score,
                key_nodes=key_nodes,
                trend="",  # 由ForecastAgent填充
                escalation_level="",  # 由RiskExplorerAgent填充
                novel_pattern_flag=False,
                diffusion_path=diffusion_path,
            )
            alerts.append(alert)

        self._log(f"[DiffusionAgent] 传播分析完成: {len(alerts)} 条")
        return alerts

    def _calc_spread_score(self, content, rao, users):
        """计算扩散指数(0-100)"""
        score = 0.0

        # 基于热度文本推断(模拟数据)
        text = content.text
        hot_keywords = ['曝光', '热搜', '转发', '扩散', '关注', '举报', '严查', '追责']
        for kw in hot_keywords:
            if kw in text:
                score += 8

        # 负面加权
        if rao.sentiment == '负面':
            score += 15
        if rao.risk_level in ['high', 'critical']:
            score += 20

        # 高置信度加权
        score += rao.confidence * 15

        # 加入随机波动(模拟不同帖子的差异)
        score += random.uniform(0, 20)

        return min(round(score, 1), 100.0)

    def _find_key_nodes(self, content, users):
        """识别关键传播节点(KOL等)"""
        key_nodes = []
        for uid, user in users.items():
            if user.is_key_opinion_leader:
                key_nodes.append(f"KOL:{user.username}")
        # 模拟额外关键节点
        if random.random() < 0.3:
            key_nodes.append("媒体节点:某新闻官微")
        if random.random() < 0.2:
            key_nodes.append("大V节点:某意见领袖")
        return key_nodes[:5]

    def _build_diffusion_path(self, content, rao, key_nodes):
        """构建简化传播路径"""
        path = []
        # 原始发布
        path.append({
            "stage": "origin",
            "user": "原始发布者",
            "time": content.created_at,
            "action": "发布",
        })
        # 关键节点转发
        for i, node in enumerate(key_nodes[:3]):
            path.append({
                "stage": f"amplification_{i+1}",
                "user": node,
                "time": content.created_at,  # 简化
                "action": "转发扩散",
            })
        # 大众传播
        if rao.risk_level in ['high', 'critical']:
            path.append({
                "stage": "mass_spread",
                "user": "大众用户群",
                "time": content.created_at,
                "action": "大规模转发讨论",
            })
        return path


class ForecastAgent:
    """扩散趋势、峰值、窗口预测"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def forecast(self, alerts, contents):
        """为每条传播预警补充趋势预测"""
        self._log("[ForecastAgent] 预测扩散趋势与峰值...")

        for alert in alerts:
            # 趋势判定
            if alert.spread_score >= 70:
                alert.trend = "rising"
            elif alert.spread_score >= 40:
                alert.trend = random.choice(["rising", "peak"])
            else:
                alert.trend = random.choice(["stable", "declining"])

            # 峰值预测
            if alert.trend == "rising":
                alert.predicted_peak_time = "24-48小时内"
                alert.predicted_peak_volume = int(alert.spread_score * random.uniform(50, 200))
            elif alert.trend == "peak":
                alert.predicted_peak_time = "已达峰值"
                alert.predicted_peak_volume = int(alert.spread_score * random.uniform(30, 100))
            else:
                alert.predicted_peak_time = "已过峰值"
                alert.predicted_peak_volume = int(alert.spread_score * random.uniform(10, 30))

        self._log(f"[ForecastAgent] 趋势预测完成")
        return alerts


class RiskExplorerAgent:
    """新型风险、变体表达、异常传播样态发现"""

    def __init__(self, callback=None):
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def explore(self, alerts, assessments):
        """发现新型风险模式和升级信号"""
        self._log("[RiskExplorerAgent] 探测新型风险与异常模式...")

        critical_count = sum(1 for a in assessments if a.risk_level == 'critical')
        high_count = sum(1 for a in assessments if a.risk_level == 'high')
        uncertain_count = sum(1 for a in assessments if a.uncertain_flag)

        for alert in alerts:
            # 升级判定
            if alert.spread_score >= 80 and critical_count > 3:
                alert.escalation_level = "critical"
            elif alert.spread_score >= 60 or high_count > 5:
                alert.escalation_level = "urgent"
            elif alert.spread_score >= 30 or uncertain_count > 3:
                alert.escalation_level = "warning"
            else:
                alert.escalation_level = "normal"

            # 新型模式检测
            # 规则: 高扩散+低置信度 = 可能的新型风险
            rao = next((a for a in assessments if a.content_id == alert.content_id), None)
            if rao and alert.spread_score > 50 and rao.confidence < 0.4:
                alert.novel_pattern_flag = True

            # 高风险+大量关键节点 = 需升级
            if alert.escalation_level in ['urgent', 'critical'] and len(alert.key_nodes) >= 2:
                alert.novel_pattern_flag = True

        self._log(f"[RiskExplorerAgent] 风险升级判定完成")
        return alerts


class MAS3:
    """传播研判与风险升级子系统 - 编排3个Agent"""

    def __init__(self, callback=None):
        self.diffusion = DiffusionAgent(callback)
        self.forecast = ForecastAgent(callback)
        self.risk_explorer = RiskExplorerAgent(callback)
        self.callback = callback

    def _log(self, msg):
        if self.callback:
            self.callback(msg)

    def execute(self, contents, assessments, users):
        """
        执行MAS-3全流程
        输入: MAS-1的contents+users, MAS-2的assessments
        输出: PropagationAlertObject列表
        """
        self._log("=" * 50)
        self._log("[MAS-3] 传播研判与风险升级子系统 启动")
        self._log("=" * 50)

        # Step 1: DiffusionAgent
        alerts = self.diffusion.analyze(contents, assessments, users)

        # Step 2: ForecastAgent
        alerts = self.forecast.forecast(alerts, contents)

        # Step 3: RiskExplorerAgent
        alerts = self.risk_explorer.explore(alerts, assessments)

        # 统计
        escalation_counts = {'normal': 0, 'warning': 0, 'urgent': 0, 'critical': 0}
        trend_counts = {'rising': 0, 'peak': 0, 'declining': 0, 'stable': 0}
        novel_count = 0
        for a in alerts:
            escalation_counts[a.escalation_level] = escalation_counts.get(a.escalation_level, 0) + 1
            trend_counts[a.trend] = trend_counts.get(a.trend, 0) + 1
            if a.novel_pattern_flag:
                novel_count += 1

        self._log(f"[MAS-3] 完成: 升级分布={escalation_counts}, "
                  f"趋势={trend_counts}, 新型模式={novel_count}")
        return alerts
