"""
微博舆情管理平台 - 多Agent架构版
基于4层MAS架构: 数据接入→风险识别→传播研判→治理反馈
前端: Streamlit + Plotly
"""
import streamlit as st
import json
import time
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
from data_objects import (
    ContentObject, RiskAssessmentObject, PropagationAlertObject,
    GovernanceActionObject, FeedbackUpdateObject
)
from system_control import SystemControlCenter, HumanInTheLoop

# ============================================================
# 页面配置
# ============================================================
st.set_page_config(
    page_title="微博舆情管理平台 · 多Agent架构",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 自定义CSS
st.markdown("""
<style>
    .mas-header { font-size: 1.1rem; font-weight: 700; margin: 0.5rem 0; }
    .agent-tag { display: inline-block; padding: 2px 8px; border-radius: 4px;
                 font-size: 0.8rem; margin-right: 4px; color: white; }
    .tag-source { background: #2563eb; }
    .tag-struct { background: #7c3aed; }
    .tag-media { background: #0891b2; }
    .tag-multi { background: #059669; }
    .tag-youth { background: #d97706; }
    .tag-risk { background: #dc2626; }
    .tag-rule { background: #9333ea; }
    .tag-diff { background: #2563eb; }
    .tag-forecast { background: #0891b2; }
    .tag-explorer { background: #dc2626; }
    .tag-gov { background: #059669; }
    .tag-audit { background: #7c3aed; }
    .tag-fb { background: #d97706; }
    .tag-update { background: #9333ea; }
    .log-box { max-height: 300px; overflow-y: auto; font-family: monospace;
               font-size: 0.8rem; background: #1e293b; color: #94a3b8;
               padding: 12px; border-radius: 8px; }
    .review-card { border: 1px solid #334155; border-radius: 8px;
                   padding: 12px; margin: 6px 0; }
    .evolution-item { padding: 6px 10px; margin: 4px 0; border-left: 3px solid #7c3aed;
                      background: #1e1b4b; border-radius: 0 6px 6px 0; font-size: 0.85rem; }
</style>
""", unsafe_allow_html=True)

# ============================================================
# 初始化Session State
# ============================================================
def init_state():
    defaults = {
        'pipeline_running': False,
        'pipeline_done': False,
        'results': None,
        'logs': [],
        'task_summary': {},
        'hitl': None,
        'scc': None,
        'review_feedbacks': [],
        'conflicts': [],
        'evolution_actions': [],
        'active_tab': "tab_overview",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# ============================================================
# 加载配置
# ============================================================
@st.cache_resource
def load_config():
    with open('config.json') as f:
        return json.load(f)

config = load_config()

# ============================================================
# 侧边栏
# ============================================================
with st.sidebar:
    st.title("🛡️ 舆情管理平台")
    st.caption("多Agent架构 · 4层MAS系统")

    st.divider()
    st.subheader("⚙️ 系统配置")

    keyword = st.text_input("🔍 监测关键词", value="食品安全", key="keyword")
    max_posts = st.slider("📊 采集数量", 50, 500, config.get('weibo', {}).get('max_posts', 200), 50)

    st.divider()

    # 架构展示
    st.subheader("🏗️ MAS架构")
    mas_info = [
        ("MAS-1", "数据接入与结构化", ["Source", "Structuring", "MediaParsing"]),
        ("MAS-2", "内容理解与风险识别", ["Multimodal", "YouthCulture", "RiskClassifier", "RuleReview"]),
        ("MAS-3", "传播研判与风险升级", ["Diffusion", "Forecast", "RiskExplorer"]),
        ("MAS-4", "治理执行与反馈", ["Governance", "Audit", "Feedback", "Update"]),
    ]
    for mas_name, mas_desc, agents in mas_info:
        st.markdown(f"**{mas_name}** {mas_desc}")
        agent_tags = " ".join([f'<span class="agent-tag tag-{a.lower()[:4]}">{a}</span>' for a in agents])
        st.markdown(agent_tags, unsafe_allow_html=True)

    st.divider()

    # 启动按钮
    run_btn = st.button("🚀 启动全流程分析", type="primary", use_container_width=True,
                        disabled=st.session_state.pipeline_running)

    if st.session_state.pipeline_done:
        if st.button("🔄 重新分析", use_container_width=True):
            for k in list(st.session_state.keys()):
                if k not in ['keyword']:
                    del st.session_state[k]
            init_state()
            st.rerun()

    st.divider()
    st.caption("Powered by SiliconFlow Embeddings + 豆包大模型")

# ============================================================
# 主区域
# ============================================================

# ---- 进度指示器(流水线运行时) ----
if st.session_state.pipeline_running:
    steps = ["MAS-1 数据接入", "MAS-2 风险识别", "MAS-3 传播研判", "MAS-4 治理反馈"]
    current_mas = st.session_state.get('current_mas', 0)
    progress = st.progress(0)
    step_cols = st.columns(4)
    for i, (col, step) in enumerate(zip(step_cols, steps)):
        with col:
            if i + 1 < current_mas:
                st.success(f"✅ {step}")
            elif i + 1 == current_mas:
                st.info(f"🔄 {step}")
                progress.progress((i + 1) / 4)
            else:
                st.empty().markdown(f"⬜ {step}")

    # 实时日志
    log_container = st.container()
    with log_container:
        st.markdown("#### 📋 实时运行日志")
        log_text = "\n".join(st.session_state.logs[-80:])
        st.markdown(f'<div class="log-box"><pre>{log_text}</pre></div>', unsafe_allow_html=True)

# ---- 启动流水线 ----
if run_btn and not st.session_state.pipeline_running:
    st.session_state.pipeline_running = True
    st.session_state.logs = []
    st.session_state.pipeline_done = False
    st.session_state.results = None
    st.session_state.review_feedbacks = []
    st.session_state.conflicts = []
    st.session_state.evolution_actions = []
    st.rerun()

if st.session_state.pipeline_running and not st.session_state.pipeline_done:
    def log_callback(msg):
        st.session_state.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

    scc = SystemControlCenter(config, callback=log_callback)
    hitl = HumanInTheLoop(callback=log_callback)
    st.session_state.scc = scc
    st.session_state.hitl = hitl

    # 更新进度显示
    st.session_state.current_mas = 1
    st.rerun()

# ---- 实际执行流水线(第二次rerun后) ----
if (st.session_state.pipeline_running and not st.session_state.pipeline_done
        and st.session_state.scc is not None):

    scc = st.session_state.scc
    hitl = st.session_state.hitl

    # 在后台执行全流程
    try:
        results = scc.execute_full_pipeline(keyword, max_posts)

        if results:
            st.session_state.results = results
            st.session_state.task_summary = scc.get_task_summary()

            # 冲突协调
            assessments = results['assessments']
            alerts = results['alerts']
            assessments, alerts, conflicts = scc.resolve_conflicts(assessments, alerts)
            st.session_state.conflicts = conflicts
            results['assessments'] = assessments
            results['alerts'] = alerts

            # 人工介入收集
            pending = hitl.collect_pending_reviews(assessments)

            # 演化闭环
            feedbacks = results.get('feedbacks', [])
            update_suggestion = results.get('update_suggestion', {})
            all_feedbacks = feedbacks + st.session_state.review_feedbacks
            evolution_actions = scc.evolve(all_feedbacks, update_suggestion)
            st.session_state.evolution_actions = evolution_actions

    except Exception as e:
        st.session_state.logs.append(f"[ERROR] {str(e)}")

    st.session_state.pipeline_running = False
    st.session_state.pipeline_done = True
    st.rerun()

# ============================================================
# 结果展示(流水线完成后)
# ============================================================
if st.session_state.pipeline_done and st.session_state.results:
    results = st.session_state.results
    contents = results['contents']
    assessments = results['assessments']
    alerts = results['alerts']
    users = results['users']
    temporal_events = results.get('temporal_events', [])
    interactions = results.get('interactions', [])
    report_text = results.get('report_text', '')
    actions = results.get('actions', [])
    feedbacks = results.get('feedbacks', [])
    update_suggestion = results.get('update_suggestion', {})
    task_summary = st.session_state.task_summary
    conflicts = st.session_state.conflicts
    evolution_actions = st.session_state.evolution_actions

    # ---- 顶部概览 ----
    st.title("🛡️ 舆情分析报告")
    st.caption(f"关键词: **{keyword}** | 分析时间: {datetime.now().strftime('%Y-%m-%d %H:%M')} | "
               f"采集: {len(contents)}条 | 任务ID: {task_summary.get('task_id', '-')}")

    # KPI卡片
    kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)

    risk_dist = {}
    sent_dist = {}
    esc_dist = {}
    for a in assessments:
        risk_dist[a.risk_level] = risk_dist.get(a.risk_level, 0) + 1
        sent_dist[a.sentiment] = sent_dist.get(a.sentiment, 0) + 1
    for a in alerts:
        esc_dist[a.escalation_level] = esc_dist.get(a.escalation_level, 0) + 1

    with kpi1:
        st.metric("📊 总帖子", len(contents))
    with kpi2:
        st.metric("😠 负面", sent_dist.get('负面', 0),
                  delta=f"-{sent_dist.get('负面',0)}", delta_color="inverse")
    with kpi3:
        st.metric("🔴 高风险", risk_dist.get('high', 0) + risk_dist.get('critical', 0))
    with kpi4:
        st.metric("⚡ 紧急/危殆", esc_dist.get('urgent', 0) + esc_dist.get('critical', 0))
    with kpi5:
        st.metric("⚠ 需复核", sum(1 for a in assessments if a.uncertain_flag))

    st.divider()

    # ---- 标签页 ----
    tab_overview, tab_mas1, tab_mas2, tab_mas3, tab_mas4, tab_hitl, tab_evolution = st.tabs([
        "📊 总览", "📥 MAS-1 数据", "🔍 MAS-2 风险",
        "📈 MAS-3 传播", "📋 MAS-4 治理", "👤 人工复核", "🔄 演化闭环"
    ])

    # ============================================================
    # Tab: 总览
    # ============================================================
    with tab_overview:
        col_chart1, col_chart2 = st.columns(2)

        with col_chart1:
            st.subheader("🎭 情感分布")
            sent_df = pd.DataFrame([
                {'情感': k, '数量': v} for k, v in sent_dist.items()
            ])
            fig_sent = px.pie(sent_df, values='数量', names='情感',
                              color='情感', color_discrete_map={
                                  '正面': '#22c55e', '负面': '#ef4444', '中性': '#6b7280'
                              })
            fig_sent.update_traces(textposition='inside', textinfo='percent+label')
            st.plotly_chart(fig_sent, use_container_width=True)

        with col_chart2:
            st.subheader("⚠️ 风险等级分布")
            risk_order = ['low', 'medium', 'high', 'critical']
            risk_labels = {'low': '低', 'medium': '中', 'high': '高', 'critical': '危殆'}
            risk_df = pd.DataFrame([
                {'等级': risk_labels.get(k, k), '数量': risk_dist.get(k, 0)}
                for k in risk_order if risk_dist.get(k, 0) > 0
            ])
            fig_risk = px.bar(risk_df, x='等级', y='数量', color='等级',
                              color_discrete_map={
                                  '低': '#22c55e', '中': '#f59e0b',
                                  '高': '#ef4444', '危殆': '#7f1d1d'
                              })
            st.plotly_chart(fig_risk, use_container_width=True)

        # 舆情类型柱状图
        st.subheader("🏷️ 舆情类型分布")
        type_dist = {}
        for a in assessments:
            type_dist[a.risk_type] = type_dist.get(a.risk_type, 0) + 1
        type_df = pd.DataFrame([
            {'类型': k, '数量': v} for k, v in sorted(type_dist.items(), key=lambda x: -x[1])
        ])
        fig_type = px.bar(type_df, x='类型', y='数量', color='数量', color_continuous_scale='Reds')
        st.plotly_chart(fig_type, use_container_width=True)

        # 多维雷达图
        st.subheader("🕸️ 舆情多维雷达图")
        radar_cats = ['传播力', '负面强度', '风险等级', '不确定性', '扩散趋势', '新型模式']
        max_spread = max((a.spread_score for a in alerts), default=1) or 1
        max_novel = max(1, len(alerts))
        radar_values = [
            max_spread,
            sent_dist.get('负面', 0) / max(1, len(assessments)) * 100,
            (risk_dist.get('high', 0) + risk_dist.get('critical', 0)) / max(1, len(assessments)) * 100,
            sum(1 for a in assessments if a.uncertain_flag) / max(1, len(assessments)) * 100,
            sum(1 for a in alerts if a.trend == 'rising') / max(1, len(alerts)) * 100,
            sum(1 for a in alerts if a.novel_pattern_flag) / max(1, len(alerts)) * 100,
        ]
        fig_radar = go.Figure(data=go.Scatterpolar(
            r=radar_values + [radar_values[0]],
            theta=radar_cats + [radar_cats[0]],
            fill='toself',
            fillcolor='rgba(239, 68, 68, 0.3)',
            line=dict(color='#ef4444', width=2),
        ))
        fig_radar.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                                showlegend=False, height=450)
        st.plotly_chart(fig_radar, use_container_width=True)

        # 趋势图
        st.subheader("📉 时间趋势分析")
        if temporal_events:
            trend_df = pd.DataFrame([
                {'时间': e.event_time, '热度': e.event_magnitude, '类型': e.event_type}
                for e in temporal_events
            ])
            fig_trend = px.area(trend_df, x='时间', y='热度', color='类型',
                                color_discrete_map={
                                    'burst': '#ef4444', 'steady': '#f59e0b', 'decay': '#22c55e'
                                })
            fig_trend.update_layout(xaxis_title="时间", yaxis_title="帖子数量")
            st.plotly_chart(fig_trend, use_container_width=True)

        # 情感趋势堆叠面积图
        st.subheader("📊 情感趋势堆叠图")
        if temporal_events:
            # 按时间段统计情感
            from collections import defaultdict
            hourly_sent = defaultdict(lambda: {'正面': 0, '负面': 0, '中性': 0})
            for c, rao in zip(contents, assessments):
                if len(c.created_at) >= 13:
                    key = c.created_at[:13]
                    hourly_sent[key][rao.sentiment] = hourly_sent[key].get(rao.sentiment, 0) + 1

            sent_trend_data = []
            for hour, counts in sorted(hourly_sent.items()):
                for sent_name, count in counts.items():
                    sent_trend_data.append({'时间': hour, '数量': count, '情感': sent_name})
            if sent_trend_data:
                st_df = pd.DataFrame(sent_trend_data)
                fig_stack = px.area(st_df, x='时间', y='数量', color='情感',
                                    color_discrete_map={
                                        '正面': '#22c55e', '负面': '#ef4444', '中性': '#6b7280'
                                    })
                st.plotly_chart(fig_stack, use_container_width=True)

    # ============================================================
    # Tab: MAS-1 数据
    # ============================================================
    with tab_mas1:
        st.subheader("📥 MAS-1: 数据接入与结构化")
        st.caption("SourceAgent → StructuringAgent → MediaParsingAgent")

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("内容条数", len(contents))
        with c2:
            st.metric("用户数", len(users))
        with c3:
            st.metric("交互关系", len(interactions))
        with c4:
            st.metric("时序事件", len(temporal_events))

        # 帖子列表
        st.subheader("📝 帖子数据")
        post_data = []
        for c in contents[:100]:
            rao = next((a for a in assessments if a.content_id == c.content_id), None)
            post_data.append({
                '时间': c.created_at,
                '内容': c.text[:80],
                '媒体类型': c.media_type,
                '情感': rao.sentiment if rao else '-',
                '风险': rao.risk_level if rao else '-',
                '舆情类型': rao.risk_type if rao else '-',
            })
        st.dataframe(pd.DataFrame(post_data), use_container_width=True, height=400)

        # 用户画像
        st.subheader("👥 关键用户画像")
        kol_users = [u for u in users.values() if u.is_key_opinion_leader or u.follower_count > 100000]
        if kol_users:
            for u in kol_users[:10]:
                col_u1, col_u2, col_u3 = st.columns([2, 1, 1])
                with col_u1:
                    badge = "🔷" if u.verified else "👤"
                    kol = "⭐KOL" if u.is_key_opinion_leader else ""
                    st.markdown(f"{badge} **{u.username}** {kol}")
                with col_u2:
                    st.caption(f"粉丝: {u.follower_count:,}")
                with col_u3:
                    st.caption(f"认证: {u.verified_type}")
        else:
            st.info("本次采集未发现KOL用户")

    # ============================================================
    # Tab: MAS-2 风险
    # ============================================================
    with tab_mas2:
        st.subheader("🔍 MAS-2: 内容理解与风险识别")
        st.caption("MultimodalAgent → YouthCultureAgent → RiskClassifierAgent → RuleReviewAgent")

        # 风险分类详情
        st.subheader("🎯 风险分类详情")
        risk_detail = []
        for rao in assessments:
            if rao.risk_level in ['high', 'critical'] or rao.uncertain_flag:
                content = next((c for c in contents if c.content_id == rao.content_id), None)
                risk_detail.append({
                    'ID': rao.content_id[:8],
                    '内容': content.text[:60] if content else '-',
                    '情感': rao.sentiment,
                    '舆情类型': rao.risk_type,
                    '风险等级': rao.risk_level,
                    '置信度': f"{rao.confidence:.2f}",
                    '证据': '; '.join(rao.evidence[:2]) if rao.evidence else '-',
                    '边界复核': rao.boundary_review[:40] if rao.boundary_review else '-',
                    '需复核': '⚠️' if rao.uncertain_flag else '✅',
                })
        if risk_detail:
            st.dataframe(pd.DataFrame(risk_detail), use_container_width=True, height=350)
        else:
            st.success("未发现高风险或需复核条目 ✅")

        # 黑话识别
        st.subheader("🗣️ 圈层黑话识别 (YouthCultureAgent)")
        youth_posts = [(c, rao) for c, rao in zip(contents, assessments) if rao.youth_culture_flags]
        if youth_posts:
            for c, rao in youth_posts[:10]:
                st.markdown(f"**{c.text[:60]}...**")
                st.markdown(" → " + ", ".join([f"`{f}`" for f in rao.youth_culture_flags]))
        else:
            st.info("未检测到网络黑话/谐音梗")

        # 规则审议结果
        st.subheader("⚖️ 规则审议结果 (RuleReviewAgent)")
        review_summary = {
            '确认分类': sum(1 for a in assessments if not a.uncertain_flag),
            '需人工复核': sum(1 for a in assessments if a.uncertain_flag),
        }
        st.bar_chart(pd.DataFrame([review_summary]))

    # ============================================================
    # Tab: MAS-3 传播
    # ============================================================
    with tab_mas3:
        st.subheader("📈 MAS-3: 传播研判与风险升级")
        st.caption("DiffusionAgent → ForecastAgent → RiskExplorerAgent")

        # 扩散指数分布
        st.subheader("🔥 扩散指数分布")
        spread_scores = [a.spread_score for a in alerts]
        fig_spread = px.histogram(x=spread_scores, nbins=20, labels={'x': '扩散指数'},
                                  color_discrete_sequence=['#ef4444'])
        st.plotly_chart(fig_spread, use_container_width=True)

        # 升级分布
        esc1, esc2 = st.columns(2)
        with esc1:
            st.subheader("🚨 风险升级分布")
            esc_df = pd.DataFrame([
                {'等级': k, '数量': v} for k, v in esc_dist.items()
            ])
            esc_labels = {'normal': '正常', 'warning': '预警', 'urgent': '紧急', 'critical': '危殆'}
            esc_df['等级'] = esc_df['等级'].map(lambda x: esc_labels.get(x, x))
            fig_esc = px.pie(esc_df, values='数量', names='等级',
                             color='等级', color_discrete_map={
                                 '正常': '#22c55e', '预警': '#f59e0b',
                                 '紧急': '#ef4444', '危殆': '#7f1d1d'
                             })
            st.plotly_chart(fig_esc, use_container_width=True)

        with esc2:
            st.subheader("📉 趋势预测")
            trend_dist = {}
            for a in alerts:
                trend_dist[a.trend] = trend_dist.get(a.trend, 0) + 1
            trend_labels = {'rising': '上升', 'peak': '峰值', 'declining': '下降', 'stable': '稳定'}
            trend_df = pd.DataFrame([
                {'趋势': trend_labels.get(k, k), '数量': v}
                for k, v in trend_dist.items()
            ])
            fig_trend_pie = px.pie(trend_df, values='数量', names='趋势',
                                   color='趋势', color_discrete_map={
                                       '上升': '#ef4444', '峰值': '#f59e0b',
                                       '下降': '#22c55e', '稳定': '#6b7280'
                                   })
            st.plotly_chart(fig_trend_pie, use_container_width=True)

        # 关键传播路径
        st.subheader("🔗 关键传播路径")
        high_alerts = [a for a in alerts if a.spread_score >= 50]
        if high_alerts:
            for alert in high_alerts[:5]:
                content = next((c for c in contents if c.content_id == alert.content_id), None)
                with st.expander(f"扩散指数 {alert.spread_score} | {alert.escalation_level} | "
                                 f"趋势: {alert.trend}", expanded=False):
                    if content:
                        st.markdown(f"**内容**: {content.text[:100]}")
                    st.markdown(f"**关键节点**: {', '.join(alert.key_nodes) if alert.key_nodes else '无'}")
                    st.markdown(f"**预测峰值**: {alert.predicted_peak_time} (约{alert.predicted_peak_volume}条)")
                    if alert.novel_pattern_flag:
                        st.warning("⚠️ 检测到新型传播模式")
                    # 传播路径
                    if alert.diffusion_path:
                        for step in alert.diffusion_path:
                            st.markdown(f"  → {step['stage']}: {step['user']} - {step['action']}")
        else:
            st.info("未发现高扩散内容")

    # ============================================================
    # Tab: MAS-4 治理
    # ============================================================
    with tab_mas4:
        st.subheader("📋 MAS-4: 治理执行与反馈")
        st.caption("GovernanceAgent → AuditAgent → FeedbackAgent → UpdateAgent")

        # LLM分析报告
        st.subheader("📄 舆情分析报告")
        if report_text:
            # 渲染markdown报告
            st.markdown(report_text)
        else:
            st.warning("报告生成失败")

        st.divider()

        # 治理行动
        st.subheader("🎯 治理行动清单")
        if actions:
            for action in actions:
                action_labels = {
                    'monitor': '👀 监测', 'respond': '🗣️ 回应',
                    'escalate': '🚨 升级', 'suppress': '🛑 压制'
                }
                with st.expander(
                    f"{action_labels.get(action.action_type, action.action_type)} | "
                    f"{action.risk_level} | {action.timeline}",
                    expanded=False
                ):
                    st.markdown(f"**策略**: {action.strategy}")
                    st.markdown(f"**责任方**: {action.responsible_party}")
                    st.markdown(f"**关联内容**: {', '.join(action.content_ids[:3])}")
        else:
            st.success("无需立即采取治理行动 ✅")

    # ============================================================
    # Tab: 人工复核
    # ============================================================
    with tab_hitl:
        st.subheader("👤 Human-in-the-Loop 人工复核")
        st.caption("对MAS-2标记的不确定条目进行人工裁决，推动反馈闭环")

        hitl = st.session_state.hitl
        if hitl:
            pending = hitl.pending_reviews
            stats = hitl.get_review_stats()

            c1, c2, c3 = st.columns(3)
            with c1:
                st.metric("待复核", stats['pending'])
            with c2:
                st.metric("已复核", stats['completed'])
            with c3:
                st.metric("复核率",
                          f"{stats['completed']}/{stats['completed']+stats['pending']}"
                          if stats['completed'] + stats['pending'] > 0 else "0/0")

            if pending:
                st.subheader(f"⚠️ 待复核条目 ({len(pending)})")
                for rao in pending[:20]:
                    content = next((c for c in contents if c.content_id == rao.content_id), None)
                    with st.container():
                        st.markdown(f'<div class="review-card">', unsafe_allow_html=True)
                        col_r1, col_r2 = st.columns([3, 1])
                        with col_r1:
                            if content:
                                st.markdown(f"**内容**: {content.text[:100]}")
                            st.markdown(f"**当前判定**: 情感={rao.sentiment} | "
                                        f"风险={rao.risk_level} | 类型={rao.risk_type}")
                            st.markdown(f"**复核原因**: {rao.boundary_review}")
                            if rao.evidence:
                                st.markdown(f"**证据**: {'; '.join(rao.evidence[:2])}")
                        with col_r2:
                            key_base = f"hitl_{rao.content_id[:8]}"
                            decision = st.radio("裁决", ["confirm", "override", "dismiss"],
                                                format_func=lambda x: {
                                                    "confirm": "✅ 确认",
                                                    "override": "🔄 覆写",
                                                    "dismiss": "❌ 驳回"
                                                }[x],
                                                key=f"{key_base}_dec")
                            if decision == "override":
                                new_risk = st.selectbox("新风险等级",
                                                        ["low", "medium", "high", "critical"],
                                                        key=f"{key_base}_risk")
                                new_sent = st.selectbox("新情感", ["正面", "负面", "中性"],
                                                        key=f"{key_base}_sent")
                            else:
                                new_risk = None
                                new_sent = None
                            note = st.text_input("备注", key=f"{key_base}_note", placeholder="复核意见...")
                            if st.button("提交", key=f"{key_base}_btn"):
                                fb = hitl.review_item(
                                    rao.content_id, decision, new_risk, new_sent, note
                                )
                                if fb:
                                    st.session_state.review_feedbacks.append(fb)
                                st.rerun()
                        st.markdown('</div>', unsafe_allow_html=True)
            else:
                st.success("所有条目已完成复核 ✅")

            # 已完成复核记录
            if hitl.completed_reviews:
                st.subheader("📝 复核记录")
                review_df = pd.DataFrame(hitl.completed_reviews)
                st.dataframe(review_df, use_container_width=True, height=200)
        else:
            st.info("请先运行全流程分析")

    # ============================================================
    # Tab: 演化闭环
    # ============================================================
    with tab_evolution:
        st.subheader("🔄 反馈与演化闭环")
        st.caption("基于人工复核反馈和系统分析结果，推动规则库/语料库/模型持续演化")

        # 冲突协调
        st.subheader("⚖️ MAS间冲突协调")
        if conflicts:
            for c in conflicts[:10]:
                st.markdown(f'<div class="evolution-item">'
                            f'冲突类型: {c["type"]} | '
                            f'MAS-2风险: {c["mas2_risk"]} | MAS-3扩散: {c["mas3_spread"]} | '
                            f'处置: {c["resolution"]}'
                            f'</div>', unsafe_allow_html=True)
        else:
            st.success("MAS间未发现冲突 ✅")

        st.divider()

        # 演化行动
        st.subheader("🧬 演化行动建议")
        if evolution_actions:
            for action in evolution_actions:
                st.markdown(f'<div class="evolution-item">{action}</div>',
                            unsafe_allow_html=True)
        else:
            st.info("暂无演化行动建议")

        st.divider()

        # 更新建议
        st.subheader("📦 系统更新建议")
        if update_suggestion:
            col_u1, col_u2, col_u3 = st.columns(3)
            with col_u1:
                st.markdown("**规则库更新**")
                for r in update_suggestion.get('rule_updates', []):
                    st.markdown(f"- {r}")
                if not update_suggestion.get('rule_updates'):
                    st.caption("暂无")
            with col_u2:
                st.markdown("**语料库更新**")
                for c in update_suggestion.get('corpus_updates', []):
                    st.markdown(f"- {c}")
                if not update_suggestion.get('corpus_updates'):
                    st.caption("暂无")
            with col_u3:
                st.markdown("**模型优化**")
                if update_suggestion.get('model_update_flag'):
                    st.warning("🔧 建议重新训练或微调分类模型")
                else:
                    st.success("暂不需要模型更新")

        st.divider()

        # 演化历史
        st.subheader("📜 演化历史")
        if st.session_state.scc and st.session_state.scc.history:
            for h in reversed(st.session_state.scc.history[-10:]):
                st.markdown(f"- **{h['keyword']}** ({h['timestamp'][:16]}) | "
                            f"内容:{h['summary']['contents']} | "
                            f"预警:{h['summary']['alerts']} | "
                            f"行动:{h['summary']['actions']}")
        else:
            st.info("暂无历史记录")

# ---- 未运行时的欢迎页 ----
if not st.session_state.pipeline_running and not st.session_state.pipeline_done:
    st.title("🛡️ 微博舆情管理平台")
    st.subheader("多Agent架构 · 4层MAS系统")

    st.markdown("""
    ---
    ### 🏗️ 系统架构

    ```
    ┌─────────────────────────────────────────────────┐
    │           SystemControlCenter                    │
    │  任务编排 · 接口治理 · 冲突协调 · 演化控制      │
    ├─────────────────────────────────────────────────┤
    │  MAS-1 数据接入与结构化                          │
    │  ├─ SourceAgent (平台接入/抓取/更新)             │
    │  ├─ StructuringAgent (去重/清洗/标准化)          │
    │  └─ MediaParsingAgent (文本/图像/音视频解析)     │
    ├─────────────────────────────────────────────────┤
    │  MAS-2 内容理解与风险识别                        │
    │  ├─ MultimodalAgent (多模态语义理解)             │
    │  ├─ YouthCultureAgent (圈层黑话/隐喻识别)        │
    │  ├─ RiskClassifierAgent (风险类型与等级初判)     │
    │  └─ RuleReviewAgent (规则审议与边界复核)         │
    ├─────────────────────────────────────────────────┤
    │  MAS-3 传播研判与风险升级                        │
    │  ├─ DiffusionAgent (传播路径/关键节点识别)       │
    │  ├─ ForecastAgent (扩散趋势/峰值/窗口预测)      │
    │  └─ RiskExplorerAgent (新型风险/异常模式发现)    │
    ├─────────────────────────────────────────────────┤
    │  MAS-4 治理执行与反馈                           │
    │  ├─ GovernanceAgent (治理策略生成)               │
    │  ├─ AuditAgent (处置审计/证据链)                │
    │  ├─ FeedbackAgent (执行反馈/复议)               │
    │  └─ UpdateAgent (规则库/语料库/模型更新)         │
    ├─────────────────────────────────────────────────┤
    │  🧑 Human-in-the-Loop 人工介入治理层             │
    │  复核 · 裁决 · 标注 · 反馈                      │
    └─────────────────────────────────────────────────┘
    ```

    ### 🚀 使用方式
    1. 在左侧栏输入监测关键词
    2. 调整采集数量
    3. 点击 **启动全流程分析**

    ### 🔧 技术栈
    - **语义理解**: SiliconFlow BAAI/bge-large-zh-v1.5 Embeddings
    - **智能分析**: 豆包 doubao-seed-2.0-pro 大模型
    - **可视化**: Plotly (雷达图/趋势图/堆叠面积图)
    """)
