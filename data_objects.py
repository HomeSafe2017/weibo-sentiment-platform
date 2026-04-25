# 微博舆情管理平台 - 标准化数据对象定义
# 遵循PPT中"接口治理"要求：定义各子MAS输入/输出格式，控制中间对象标准

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional
from datetime import datetime
import json


# ============================================================
# MAS-1 输出对象
# ============================================================

@dataclass
class ContentObject:
    """内容对象 - MAS-1核心输出"""
    content_id: str = ""
    platform: str = "weibo"
    text: str = ""
    raw_text: str = ""
    created_at: str = ""
    crawl_time: str = ""
    media_type: str = "text"        # text/image/video/audio
    media_urls: List[str] = field(default_factory=list)
    is_duplicate: bool = False
    language: str = "zh"

    def to_dict(self): return asdict(self)


@dataclass
class UserProfileObject:
    """用户画像对象"""
    user_id: str = ""
    username: str = ""
    follower_count: int = 0
    following_count: int = 0
    post_count: int = 0
    verified: bool = False
    verified_type: str = ""         # blue_v / yellow_v / none
    is_key_opinion_leader: bool = False
    account_age_days: int = 0

    def to_dict(self): return asdict(self)


@dataclass
class InteractionGraphObject:
    """交互图谱对象"""
    source_user_id: str = ""
    target_user_id: str = ""
    interaction_type: str = ""      # repost / comment / like / mention
    interaction_time: str = ""
    content_id: str = ""

    def to_dict(self): return asdict(self)


@dataclass
class TemporalEventObject:
    """时序事件对象"""
    event_id: str = ""
    content_ids: List[str] = field(default_factory=list)
    event_time: str = ""
    event_type: str = ""           # burst / steady / decay
    event_magnitude: float = 0.0   # 热度值

    def to_dict(self): return asdict(self)


# ============================================================
# MAS-2 输出对象
# ============================================================

@dataclass
class RiskAssessmentObject:
    """风险评估对象 - MAS-2核心输出"""
    content_id: str = ""
    risk_type: str = ""             # 产品质量/服务态度/价格争议/安全事故/虚假宣传/隐私泄露/环境污染/劳资纠纷/其他
    risk_level: str = ""            # low / medium / high / critical
    evidence: List[str] = field(default_factory=list)
    confidence: float = 0.0         # 0.0 ~ 1.0
    boundary_review: str = ""       # 规则边界复核结论
    uncertain_flag: bool = False    # 是否需要人工复核
    sentiment: str = ""             # 正面/负面/中性
    sentiment_scores: Dict[str, float] = field(default_factory=dict)
    youth_culture_flags: List[str] = field(default_factory=list)  # 黑话/谐音梗/隐喻标记
    embedding_vector: List[float] = field(default_factory=list)

    def to_dict(self):
        d = asdict(self)
        # embedding太大，to_dict时不包含
        d.pop('embedding_vector', None)
        return d


# ============================================================
# MAS-3 输出对象
# ============================================================

@dataclass
class PropagationAlertObject:
    """传播预警对象 - MAS-3核心输出"""
    content_id: str = ""
    spread_score: float = 0.0       # 0~100 扩散指数
    key_nodes: List[str] = field(default_factory=list)   # 关键传播节点用户ID
    trend: str = ""                 # rising / peak / declining / stable
    escalation_level: str = ""      # normal / warning / urgent / critical
    novel_pattern_flag: bool = False  # 是否发现新型传播模式
    predicted_peak_time: str = ""
    predicted_peak_volume: int = 0
    diffusion_path: List[Dict] = field(default_factory=list)  # 传播路径

    def to_dict(self): return asdict(self)


# ============================================================
# MAS-4 输出对象
# ============================================================

@dataclass
class GovernanceActionObject:
    """治理行动对象 - MAS-4核心输出"""
    action_id: str = ""
    content_ids: List[str] = field(default_factory=list)
    risk_level: str = ""
    action_type: str = ""           # monitor / respond / escalate / suppress
    strategy: str = ""              # 治理策略文本
    policy_guidance: str = ""       # 政策指导文本
    timeline: str = ""              # 建议执行时间线
    responsible_party: str = ""     # 建议责任方

    def to_dict(self): return asdict(self)


@dataclass
class FeedbackUpdateObject:
    """反馈更新对象"""
    update_id: str = ""
    action_id: str = ""
    feedback_type: str = ""         # correct / false_positive / false_negative / partial
    human_decision: str = ""        # 人工裁决
    rule_updates: List[str] = field(default_factory=list)
    corpus_updates: List[str] = field(default_factory=list)
    model_update_flag: bool = False
    timestamp: str = ""

    def to_dict(self): return asdict(self)


# ============================================================
# 全局任务状态对象
# ============================================================

@dataclass
class TaskState:
    """全局任务状态 - SystemControlCenter维护"""
    task_id: str = ""
    keyword: str = ""
    status: str = ""                # created / mas1 / mas2 / mas3 / mas4 / completed / failed
    current_mas: int = 0
    created_time: str = ""
    mas1_output: Optional[Dict] = None
    mas2_output: Optional[Dict] = None
    mas3_output: Optional[Dict] = None
    mas4_output: Optional[Dict] = None
    error_log: List[str] = field(default_factory=list)
    human_intervention_required: bool = False
    human_intervention_reason: str = ""

    def to_dict(self): return asdict(self)
