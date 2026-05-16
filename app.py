"""
微博舆情管理平台 - 科幻蓝科技风
基于4层MAS架构: 数据抓取→风险识别→传播研判→治理反馈
所有交互在主界面，无侧边栏
CSS在styles.css中读取，HTML模板用.format()
"""
import streamlit as st
import json
import time
import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
from data_objects import (
    ContentObject, RiskAssessmentObject, PropagationAlertObject,
    GovernanceActionObject, FeedbackUpdateObject
)
from system_control import SystemControlCenter, HumanInTheLoop

# 模块级辅助函数
_DECISION_MAP = {"confirm": "✅ 确认", "override": "🔄 覆写", "dismiss": "❌ 驳回"}
def _fmt_decision(x):
    return _DECISION_MAP[x]

# ============================================================
# 页面配置 - 隐藏侧边栏
# ============================================================
st.set_page_config(
    page_title="智护青心",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 加载CSS
_css_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "styles.css")
if os.path.exists(_css_path):
    with open(_css_path, "r") as _f:
        _css = _f.read()
    st.markdown("<style>" + _css + "</style>", unsafe_allow_html=True)

# HTML模板(模块级常量, .format()填充)
TPL_STEP_DOT_DONE = (
    '<div class="step-cell">'
    '<div class="step-dot done">{0}</div>'
    '<div class="step-label done">{1}</div>'
    '</div>'
)
TPL_STEP_DOT_RUNNING = (
    '<div class="step-cell">'
    '<div class="step-dot running"><span class="spinning-icon">{0}</span></div>'
    '<div class="step-label running">{1}</div>'
    '</div>'
)
TPL_STEP_DOT_PENDING = (
    '<div class="step-cell">'
    '<div class="step-dot pending">{0}</div>'
    '<div class="step-label pending">{1}</div>'
    '</div>'
)
TPL_CONNECTOR = '<div class="step-connector-line {0}"></div>'
TPL_SCI_PANEL = (
    '<div class="sci-panel {0}">'
    '<div class="panel-header">'
    '<span class="panel-badge badge-{0}">{1}</span>'
    '<span class="panel-title">{2} {3}</span>'
    '</div>'
    '<div class="agent-flow">{4}</div>'
    '</div>'
)
TPL_HITL_HEADER = (
    '<div class="sci-panel hitl">'
    '<div class="panel-header">'
    '<span class="panel-badge badge-hitl">HITL</span>'
    '<span class="panel-title">👤 人工复核</span>'
    '</div></div>'
)
TPL_EVO_HEADER = (
    '<div class="sci-panel evo">'
    '<div class="panel-header">'
    '<span class="panel-badge badge-evo">EVO</span>'
    '<span class="panel-title">🔄 反馈与演化闭环</span>'
    '</div></div>'
)
TPL_REVIEW_CARD = '<div class="review-card">'
TPL_REVIEW_CARD_END = '</div>'
TPL_EVOLUTION_ITEM = '<div class="evolution-item">{0}</div>'
TPL_STEP_CONNECTOR = '<div class="step-connector">⬇</div>'
TPL_WELCOME_CARD = (
    '<div class="welcome-card">'
    '<div class="badge-float badge-{0}">{1}</div>'
    '<div class="card-title">{2} {3}</div>'
    '<div class="card-sub">{4}</div>'
    '<div class="agent-chain">{5}</div>'
    '</div>'
)
TPL_KPI_CARD = (
    '<div class="kpi-card {0}">'
    '<div class="kpi-value">{1}</div>'
    '<div class="kpi-label">{2}</div>'
    '</div>'
)
TPL_TOP_BAR = (
    '<div class="top-bar">'
    '<div class="top-bar-title">🛡️ 智护青心<span class="sub">多Agent监测</span></div>'
    '<div class="top-bar-controls">{0}</div>'
    '</div>'
)
TPL_CTRL_PANEL = (
    '<div class="ctrl-panel">'
    '<div class="ctrl-row">{0}</div>'
    '</div>'
)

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
        'step_results': {},
        # 逐步执行状态：0=未开始, 1=MAS1, 2=MAS2, 3=MAS3, 4=MAS3, 5=MAS4, 6=后处理, 7=全部完成
        'exec_step': 0,
        # 每步完成后的摘要信息（用于UI显示，避免rerun丢失）
        'step_summaries': {},
        # Cookie 异常状态
        'cookie_error': False,
        'cookie_error_msg': '',
        # MAS-4 异步执行状态
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# 加载配置
def load_config():
    with open('config.json') as f:
        return json.load(f)

config = load_config()

# ============================================================
# 辅助函数
# ============================================================
def render_step_progress(current_step, total=4):
    """渲染4步骤进度条，current_step: 0-3=正在执行, 4=全部完成"""
    step_names = ["数据抓取", "风险识别", "传播研判", "治理反馈"]
    step_icons = ["📥", "🔍", "📈", "📋"]
    step_icons_done = ["✅", "✅", "✅", "✅"]
    cols = st.columns(7)
    for i in range(4):
        with cols[i * 2]:
            if i < current_step:
                st.markdown(TPL_STEP_DOT_DONE.format(step_icons_done[i], step_names[i]),
                           unsafe_allow_html=True)
            elif i == current_step:
                st.markdown(TPL_STEP_DOT_RUNNING.format(step_icons[i], step_names[i]),
                           unsafe_allow_html=True)
            else:
                st.markdown(TPL_STEP_DOT_PENDING.format(step_icons[i], step_names[i]),
                           unsafe_allow_html=True)
        if i < 3:
            with cols[i * 2 + 1]:
                line_class = "done" if i < current_step else "pending"
                st.markdown(TPL_CONNECTOR.format(line_class), unsafe_allow_html=True)


def render_kpi_row(items):
    cols = st.columns(len(items))
    for i, (color, value, label) in enumerate(items):
        with cols[i]:
            st.markdown(TPL_KPI_CARD.format(color, value, label),
                       unsafe_allow_html=True)


def get_step_summary(step_name):
    """安全获取步骤摘要"""
    return st.session_state.step_summaries.get(step_name, '')

def _plotly_layout_base(height=300, **kwargs):
    """Plotly统一布局：禁用交互选择、科幻浅蓝配色"""
    layout = dict(
        height=height,
        margin=dict(l=40, r=20, t=30, b=40),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#3a6880'),
        dragmode=False,
        xaxis=dict(gridcolor='#a9d6e5', fixedrange=True),
        yaxis=dict(gridcolor='#a9d6e5', fixedrange=True),
    )
    layout.update(kwargs)
    return layout

def _plotly_config():
    """Plotly统一配置：禁用选择工具、只保留缩放和悬停"""
    return dict(
        modeBarButtonsToRemove=[
            'select2d', 'lasso2d', 'autoScale2d',
            'toggleSpikelines', 'hoverCompareCartesian',
            'hoverClosestCartesian'
        ],
        displaylogo=False,
        scrollZoom=False,
    )

# ============================================================
# 主界面
# ============================================================

# ---- 顶部栏 ----
st.markdown(TPL_TOP_BAR.format(""), unsafe_allow_html=True)

# ---- Cookie异常配置面板 ----
if st.session_state.get('cookie_error'):
    with st.container(border=True):
        col_b1, col_b2 = st.columns([1, 4])
        with col_b1:
            st.markdown('<div style="font-size:2rem;text-align:center">⚠️</div>', unsafe_allow_html=True)
        with col_b2:
            st.markdown(
                '<div style="font-weight:700;color:#e76f51;font-size:0.95rem">'
                '微博Cookie异常 — 真实数据获取失败</div>',
                unsafe_allow_html=True
            )
            st.caption("错误信息：" + st.session_state.cookie_error_msg)

        st.markdown(
            '<div style="font-size:0.75rem;color:#3a6880;padding:4px 0 8px 0">'
            '📌 获取方式：打开浏览器访问 '
            '<code>m.weibo.cn</code> → F12 开发者工具 → Application/存储 → Cookies → '
            '全选复制所有Cookie值粘贴到下方</div>',
            unsafe_allow_html=True
        )

        col1, col2 = st.columns([3, 1])
        with col1:
            draft = st.session_state.get('_cookie_draft', '')
            new_cookie = st.text_area(
                "粘贴新的微博Cookie字符串",
                value=draft,
                placeholder="SCF=xxx; SUB=_xxx; SUBP=xxx; ...",
                height=100, key="cookie_config_input"
            )
            st.session_state['_cookie_draft'] = new_cookie
        with col2:
            st.markdown("###")
            st.markdown("###")
            if st.button("💾 保存并重试", type="primary", use_container_width=True):
                if new_cookie.strip():
                    try:
                        cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
                        with open(cfg_path, 'r', encoding='utf-8') as cf:
                            cfg_data = json.load(cf)
                        cfg_data['weibo']['cookie'] = new_cookie.strip()
                        with open(cfg_path, 'w', encoding='utf-8') as cf:
                            json.dump(cfg_data, cf, ensure_ascii=False, indent=2)
                        st.session_state.cookie_error = False
                        st.session_state.cookie_error_msg = ''
                        st.session_state['_cookie_draft'] = ''
                        st.success("✅ Cookie已保存！请再次点击「启动分析」运行")
                        st.rerun()
                    except Exception as save_err:
                        st.error("保存Cookie失败：" + str(save_err))
                else:
                    st.warning("请先粘贴Cookie内容")

# ---- 控制面板(在主界面) ----
if not st.session_state.pipeline_running and not st.session_state.pipeline_done:
    ctrl_c1, ctrl_c2, ctrl_c3, ctrl_c4 = st.columns([2, 1, 1, 1])
    with ctrl_c1:
        keyword = st.text_input("🔍 监测关键词", key="keyword",
                                placeholder="输入监测关键词...")
    with ctrl_c2:
        max_posts = st.slider("📊 采集数量", 50, 500,
                              config.get('weibo', {}).get('max_posts', 200), 50)
        st.session_state['max_posts'] = max_posts
    with ctrl_c3:
        cookie_set = bool(config.get('weibo', {}).get('cookie', '').strip())
        if cookie_set:
            if st.session_state.get('cookie_error'):
                st.markdown('<div style="color:#e76f51;font-size:0.8rem;padding-top:28px;cursor:pointer">'
                           '🍪 Cookie已过期⚠️</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div style="color:#0077b6;font-size:0.8rem;padding-top:28px">'
                           '🍪 Cookie已配置</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div style="color:#e76f51;font-size:0.8rem;padding-top:28px">'
                       '🍪 未配置Cookie</div>', unsafe_allow_html=True)
    with ctrl_c4:
        run_btn = st.button("🚀 启动分析", type="primary", use_container_width=True,
                            disabled=st.session_state.pipeline_running)
else:
    keyword = st.session_state.get("keyword", "")
    max_posts = st.session_state.get('max_posts', config.get('weibo', {}).get('max_posts', 200))
    run_btn = False

# ============================================================
# 欢迎页
# ============================================================
if not st.session_state.pipeline_running and not st.session_state.pipeline_done:
    st.markdown("---")

    wf1, wf2, wf3, wf4 = st.columns(4)
    with wf1:
        st.markdown(TPL_WELCOME_CARD.format(
            "mas1", "MAS-1", "📥", "数据抓取",
            "微博采集 · 结构化 · 媒体解析",
            "Source → Structuring → MediaParsing"
        ), unsafe_allow_html=True)
    with wf2:
        st.markdown(TPL_WELCOME_CARD.format(
            "mas2", "MAS-2", "🔍", "风险识别",
            "多模态理解 · 青年文化 · 风险分类",
            "Multimodal → Youth → Risk → Rule"
        ), unsafe_allow_html=True)
    with wf3:
        st.markdown(TPL_WELCOME_CARD.format(
            "mas3", "MAS-3", "📈", "传播研判",
            "扩散建模 · 趋势预测 · 风险探测",
            "Diffusion → Forecast → Explorer"
        ), unsafe_allow_html=True)
    with wf4:
        st.markdown(TPL_WELCOME_CARD.format(
            "mas4", "MAS-4", "📋", "治理反馈",
            "治理执行 · 审计 · 反馈 · 演化",
            "Governance → Audit → Feedback → Update"
        ), unsafe_allow_html=True)

    st.markdown("---")
    tech_c1, tech_c2, tech_c3 = st.columns(3)
    with tech_c1:
        st.markdown(
            '<div class="sci-panel mas1" style="text-align:center">'
            '<div class="panel-badge badge-mas1" style="margin-bottom:8px">语义引擎</div>'
            '<div style="color:#0a1628;font-size:0.82rem">SiliconFlow BAAI/bge-large-zh-v1.5</div>'
            '<div style="color:#3a6880;font-size:0.72rem;margin-top:3px">1024维语义嵌入 · 余弦相似度</div>'
            '</div>', unsafe_allow_html=True)
    with tech_c2:
        st.markdown(
            '<div class="sci-panel mas2" style="text-align:center">'
            '<div class="panel-badge badge-mas2" style="margin-bottom:8px">推理引擎</div>'
            '<div style="color:#0a1628;font-size:0.82rem">豆包 doubao-seed-2.0-pro</div>'
            '<div style="color:#3a6880;font-size:0.72rem;margin-top:3px">OpenAI兼容API · 治理报告生成</div>'
            '</div>', unsafe_allow_html=True)
    with tech_c3:
        st.markdown(
            '<div class="sci-panel mas3" style="text-align:center">'
            '<div class="panel-badge badge-mas3" style="margin-bottom:8px">可视化引擎</div>'
            '<div style="color:#0a1628;font-size:0.82rem">Plotly + 4层MAS</div>'
            '<div style="color:#3a6880;font-size:0.72rem;margin-top:3px">雷达图 · 趋势图 · 堆叠面积图</div>'
            '</div>', unsafe_allow_html=True)

# ============================================================
# 启动流水线
# ============================================================
if run_btn and not st.session_state.pipeline_running:
    st.session_state.pipeline_running = True
    st.session_state.logs = []
    st.session_state.pipeline_done = False
    st.session_state.results = None
    st.session_state.review_feedbacks = []
    st.session_state.conflicts = []
    st.session_state.evolution_actions = []
    st.session_state.step_results = {}
    st.session_state.exec_step = 0
    st.session_state.step_summaries = {}
    st.rerun()

# ============================================================
# 逐步执行流水线（防重复渲染）
# 核心逻辑：exec_step记录当前执行到哪一步，
# 每次rerun时根据exec_step跳到对应步骤继续执行
# ============================================================
if st.session_state.pipeline_running and not st.session_state.pipeline_done:
    step_results = st.session_state.step_results
    exec_step = st.session_state.exec_step

    try:
        # ============ MAS-1 ============
        if exec_step == 0:
            render_step_progress(0)
            with st.status("📥 MAS-1 数据抓取与结构化", expanded=True, state="running") as status1:
                progress_text = st.empty()
                progress_bar = st.progress(0, text="正在初始化...")
                
                scc = SystemControlCenter(config, callback=lambda msg: None)
                hitl_obj = HumanInTheLoop(callback=lambda msg: None)
                
                # 收集日志用于摘要
                mas1_detail_logs = []
                def mas1_log(msg):
                    mas1_detail_logs.append(msg)
                    if "第" in msg and "页" in msg:
                        progress_text.markdown("📖 " + msg)
                    elif "累计" in msg:
                        progress_text.markdown("📊 " + msg)
                    elif "Step" in msg:
                        progress_text.markdown("⚙️ " + msg)
                    elif "Cookie" in msg:
                        progress_text.markdown("🍪 " + msg)
                    elif "连接" in msg:
                        progress_text.markdown("🌐 " + msg)
                    elif "清洗" in msg or "去重" in msg:
                        progress_text.markdown("🧹 " + msg)
                    elif "媒体" in msg:
                        progress_text.markdown("🎬 " + msg)
                    elif "图谱" in msg:
                        progress_text.markdown("🔗 " + msg)
                    elif "模拟" in msg:
                        progress_text.markdown("🔄 " + msg)
                
                scc.mas1.callback = mas1_log
                scc.mas1.source.callback = mas1_log
                scc.mas1.structuring.callback = mas1_log
                scc.mas1.media_parsing.callback = mas1_log
                
                contents, users, interactions, temporal_events = scc.mas1.execute(keyword, max_posts)
                progress_bar.progress(100, text="MAS-1 完成")
                
                data_source = scc.mas1.data_source
                source_label = "真实微博数据" if data_source == "real" else "模拟数据"
                source_icon = "📡" if data_source == "real" else "🔄"
                
                st.markdown(source_icon + " 数据来源：**" + source_label + "**")
                st.markdown("📡 数据抓取完成！共获取 **" + str(len(contents)) + "** 条内容、**"
                           + str(len(users)) + "** 个用户、**" + str(len(interactions)) + "** 条交互关系")
                
                # 保存摘要（不依赖rerun持久化）
                summary1 = source_icon + " " + source_label + " | " + str(len(contents)) + "条内容、" + str(len(users)) + "个用户、" + str(len(interactions)) + "条交互"
                st.session_state.step_summaries['mas1'] = summary1
                
                if not scc._validate_mas1_output(contents, users):
                    status1.update(label="📥 MAS-1 输出校验失败", state="error")
                    st.error("MAS-1 输出格式校验失败")
                    st.stop()
                
                status1.update(
                    label="📥 MAS-1 数据抓取完成（" + source_label + "，" + str(len(contents)) + "条内容、" + str(len(users)) + "个用户）",
                    state="complete", expanded=False)
                
                step_results['contents'] = contents
                step_results['users'] = users
                step_results['interactions'] = interactions
                step_results['temporal_events'] = temporal_events
                step_results['data_source'] = data_source
                st.session_state.scc = scc
                st.session_state.hitl = hitl_obj
            
            # 保存状态并rerun到下一步
            st.session_state.exec_step = 1
            st.rerun()

        # ============ MAS-2 ============
        elif exec_step == 1:
            render_step_progress(1)
            # 显示MAS-1完成摘要
            s1 = get_step_summary('mas1')
            if s1:
                st.markdown('<div style="color:#0077b6;font-size:0.82rem;margin-bottom:8px">📥 MAS-1 完成：' + s1 + '</div>', unsafe_allow_html=True)

            with st.status("🔍 MAS-2 内容理解与风险识别", expanded=True, state="running") as status2:
                progress_text2 = st.empty()
                progress_bar2 = st.progress(0, text="正在初始化语义分析...")
                
                scc = st.session_state.scc
                contents = step_results['contents']
                
                mas2_detail_logs = []
                def mas2_log(msg):
                    mas2_detail_logs.append(msg)
                    if "嵌入" in msg or "Embedding" in msg:
                        progress_text2.markdown("🧬 " + msg)
                    elif "黑话" in msg or "隐喻" in msg:
                        progress_text2.markdown("🗣️ " + msg)
                    elif "分类" in msg or "Step" in msg:
                        progress_text2.markdown("🎯 " + msg)
                    elif "审议" in msg or "复核" in msg:
                        progress_text2.markdown("⚖️ " + msg)
                    elif "完成" in msg:
                        progress_text2.markdown("✅ " + msg)
                
                scc.mas2.callback = mas2_log
                scc.mas2.youth_culture.callback = mas2_log
                scc.mas2.risk_classifier.callback = mas2_log
                scc.mas2.rule_review.callback = mas2_log
                if hasattr(scc.mas2.risk_classifier, 'multimodal'):
                    scc.mas2.risk_classifier.multimodal.callback = mas2_log
                
                assessments = scc.mas2.execute(contents)
                progress_bar2.progress(100, text="MAS-2 完成")
                
                risk_counts = {}
                sent_counts = {}
                uncertain_count = 0
                for a in assessments:
                    risk_counts[a.risk_level] = risk_counts.get(a.risk_level, 0) + 1
                    sent_counts[a.sentiment] = sent_counts.get(a.sentiment, 0) + 1
                    if a.uncertain_flag:
                        uncertain_count += 1
                risk_cn = {'low': '低风险', 'medium': '中风险', 'high': '高风险', 'critical': '危殆'}
                risk_summary = "、".join([risk_cn.get(k, k) + " " + str(v) + "条" for k, v in sorted(risk_counts.items())])
                sent_summary = "、".join([k + " " + str(v) + "条" for k, v in sorted(sent_counts.items())])
                st.markdown("🔍 风险识别完成！共分析 **" + str(len(assessments)) + "** 条内容")
                st.markdown("📊 风险分布：" + risk_summary)
                st.markdown("📊 情感分布：" + sent_summary)
                if uncertain_count > 0:
                    st.markdown("⚠️ 其中 **" + str(uncertain_count) + "** 条标记为不确定，建议人工复核")
                
                high_count = risk_counts.get('high', 0) + risk_counts.get('critical', 0)
                summary2 = str(len(assessments)) + "条分析 | " + risk_summary + " | 不确定" + str(uncertain_count) + "条"
                st.session_state.step_summaries['mas2'] = summary2
                
                if not scc._validate_mas2_output(assessments):
                    status2.update(label="🔍 MAS-2 输出校验失败", state="error")
                    st.error("MAS-2 输出格式校验失败")
                    st.stop()

                status2.update(
                    label="🔍 MAS-2 风险识别完成（" + str(len(assessments)) + "条，高风险" + str(high_count) + "条）",
                    state="complete", expanded=False)
                step_results['assessments'] = assessments
            
            st.session_state.exec_step = 2
            st.rerun()

        # ============ MAS-3 ============
        elif exec_step == 2:
            render_step_progress(2)
            # 显示MAS-1/2完成摘要
            s1 = get_step_summary('mas1')
            s2 = get_step_summary('mas2')
            if s1:
                st.markdown('<div style="color:#0077b6;font-size:0.82rem;margin-bottom:4px">📥 MAS-1 完成：' + s1 + '</div>', unsafe_allow_html=True)
            if s2:
                st.markdown('<div style="color:#0077b6;font-size:0.82rem;margin-bottom:8px">🔍 MAS-2 完成：' + s2 + '</div>', unsafe_allow_html=True)

            with st.status("📈 MAS-3 传播研判与风险升级", expanded=True, state="running") as status3:
                progress_text3 = st.empty()
                progress_bar3 = st.progress(0, text="正在初始化传播分析...")
                
                scc = st.session_state.scc
                contents = step_results['contents']
                assessments = step_results['assessments']
                users = step_results['users']
                
                mas3_detail_logs = []
                def mas3_log(msg):
                    mas3_detail_logs.append(msg)
                    if "扩散" in msg or "传播" in msg:
                        progress_text3.markdown("🌊 " + msg)
                    elif "预测" in msg or "趋势" in msg:
                        progress_text3.markdown("📈 " + msg)
                    elif "风险探索" in msg or "升级" in msg:
                        progress_text3.markdown("🔍 " + msg)
                    elif "Step" in msg:
                        progress_text3.markdown("⚙️ " + msg)
                    elif "完成" in msg:
                        progress_text3.markdown("✅ " + msg)
                
                scc.mas3.callback = mas3_log
                if hasattr(scc.mas3, 'diffusion'):
                    scc.mas3.diffusion.callback = mas3_log
                if hasattr(scc.mas3, 'forecast'):
                    scc.mas3.forecast.callback = mas3_log
                if hasattr(scc.mas3, 'risk_explorer'):
                    scc.mas3.risk_explorer.callback = mas3_log
                
                alerts = scc.mas3.execute(contents, assessments, users)
                progress_bar3.progress(100, text="MAS-3 完成")
                
                esc_counts = {}
                trend_counts = {}
                novel_count = 0
                for a in alerts:
                    esc_counts[a.escalation_level] = esc_counts.get(a.escalation_level, 0) + 1
                    trend_counts[a.trend] = trend_counts.get(a.trend, 0) + 1
                    if a.novel_pattern_flag:
                        novel_count += 1
                esc_cn = {'normal': '正常', 'warning': '预警', 'urgent': '紧急', 'critical': '危殆'}
                trend_cn = {'rising': '上升', 'peak': '峰值', 'declining': '下降', 'stable': '稳定'}
                esc_summary = "、".join([esc_cn.get(k, k) + " " + str(v) + "条" for k, v in sorted(esc_counts.items())])
                trend_summary = "、".join([trend_cn.get(k, k) + " " + str(v) + "条" for k, v in sorted(trend_counts.items())])
                st.markdown("📈 传播研判完成！共 **" + str(len(alerts)) + "** 条预警")
                st.markdown("📊 升级分布：" + esc_summary)
                st.markdown("📊 趋势分布：" + trend_summary)
                if novel_count > 0:
                    st.markdown("⚠️ 检测到 **" + str(novel_count) + "** 条新型传播模式")
                
                summary3 = str(len(alerts)) + "条预警 | " + esc_summary + " | 新型模式" + str(novel_count) + "条"
                st.session_state.step_summaries['mas3'] = summary3

                status3.update(
                    label="📈 MAS-3 传播研判完成（" + str(len(alerts)) + "条预警）",
                    state="complete", expanded=False)
                step_results['alerts'] = alerts
            
            st.session_state.exec_step = 3
            st.rerun()

        # ============ MAS-4 ============
        elif exec_step == 3:
            render_step_progress(3)
            # 显示前序步骤摘要
            s1 = get_step_summary('mas1')
            s2 = get_step_summary('mas2')
            s3 = get_step_summary('mas3')
            if s1:
                st.markdown('<div style="color:#0077b6;font-size:0.82rem;margin-bottom:4px">📥 MAS-1 完成：' + s1 + '</div>', unsafe_allow_html=True)
            if s2:
                st.markdown('<div style="color:#0077b6;font-size:0.82rem;margin-bottom:4px">🔍 MAS-2 完成：' + s2 + '</div>', unsafe_allow_html=True)
            if s3:
                st.markdown('<div style="color:#0077b6;font-size:0.82rem;margin-bottom:8px">📈 MAS-3 完成：' + s3 + '</div>', unsafe_allow_html=True)

            with st.status("📋 MAS-4 治理执行与反馈", expanded=True, state="running") as status4:
                # CSS动画思考展示 — 在阻塞LLM调用期间浏览器自动轮播
                thinking_html = """
                <style>
                @keyframes thinking-cycle {
                    0% { opacity: 0; transform: translateX(-8px); }
                    8% { opacity: 1; transform: translateX(0); border-left: 2px solid #00b4d8; }
                    18% { opacity: 1; transform: translateX(0); border-left: 2px solid #00b4d8; }
                    22% { opacity: 0; transform: translateX(8px); border-left: 2px solid transparent; }
                    100% { opacity: 0; transform: translateX(8px); }
                }
                @keyframes dot-pulse {
                    0%, 100% { opacity: 0.4; }
                    50% { opacity: 1; }
                }
                .thinking-box {
                    background: #f0f9ff; border: 1px solid #a9d6e5;
                    border-radius: 8px; padding: 14px 16px; margin: 8px 0;
                }
                .thinking-title {
                    font-weight: 700; color: #0077b6; font-size: 0.95rem;
                    margin-bottom: 10px;
                }
                .thinking-title::after {
                    content: "..."; animation: dot-pulse 1.5s ease-in-out infinite;
                }
                .thinking-step {
                    color: #3a6880; font-size: 0.82rem; padding: 5px 10px;
                    margin: 4px 0; border-left: 2px solid transparent;
                    opacity: 0; animation: thinking-cycle 15s ease-in-out infinite;
                }
                </style>
                <div class="thinking-box">
                    <div class="thinking-title">🧠 正在思考</div>
                    <div class="thinking-step" style="animation-delay: 0s">📊 分析讨论概览与话题热度</div>
                    <div class="thinking-step" style="animation-delay: 2.5s">💬 总结正面/负面情感分布特征</div>
                    <div class="thinking-step" style="animation-delay: 5s">🎯 提取核心关注点与关键议题</div>
                    <div class="thinking-step" style="animation-delay: 7.5s">📈 研判传播趋势与节点影响</div>
                    <div class="thinking-step" style="animation-delay: 10s">✍️ 生成总结建议与治理策略</div>
                </div>"""
                progress_text4 = st.empty()
                progress_text4.markdown(thinking_html, unsafe_allow_html=True)
                progress_bar4 = st.progress(0, text="正在调用大模型...")

                scc = st.session_state.scc
                contents = step_results['contents']
                assessments = step_results['assessments']
                alerts = step_results['alerts']

                mas4_detail_logs = []
                def mas4_log(msg):
                    mas4_detail_logs.append(msg)
                    if "报告" in msg:
                        progress_text4.markdown("📄 " + msg)
                    elif "行动" in msg or "治理" in msg:
                        progress_text4.markdown("🎯 " + msg)
                    elif "审计" in msg:
                        progress_text4.markdown("🔍 " + msg)
                    elif "反馈" in msg:
                        progress_text4.markdown("🔄 " + msg)
                    elif "Step" in msg:
                        progress_text4.markdown("⚙️ " + msg)
                    elif "完成" in msg:
                        progress_text4.markdown("✅ " + msg)

                scc.mas4.callback = mas4_log
                if hasattr(scc.mas4, 'governance'):
                    scc.mas4.governance.callback = mas4_log
                if hasattr(scc.mas4, 'audit'):
                    scc.mas4.audit.callback = mas4_log
                if hasattr(scc.mas4, 'feedback'):
                    scc.mas4.feedback.callback = mas4_log
                if hasattr(scc.mas4, 'update'):
                    scc.mas4.update.callback = mas4_log

                report_text, actions, feedbacks, update_suggestion = scc.mas4.execute(
                    contents, assessments, alerts, keyword)
                progress_bar4.progress(100, text="MAS-4 完成")
                st.markdown("📋 治理报告生成完成！")
                st.markdown("📄 报告字数：**" + str(len(report_text)) + "** 字 | 治理行动：**"
                           + str(len(actions)) + "** 条 | 反馈项：**" + str(len(feedbacks)) + "** 条")

                summary4 = "报告" + str(len(report_text)) + "字 | 行动" + str(len(actions)) + "条 | 反馈" + str(len(feedbacks)) + "条"
                st.session_state.step_summaries['mas4'] = summary4

                status4.update(
                    label="📋 MAS-4 治理反馈完成（报告" + str(len(report_text)) + "字、行动" + str(len(actions)) + "条）",
                    state="complete", expanded=False)
                step_results['report_text'] = report_text
                step_results['actions'] = actions
                step_results['feedbacks'] = feedbacks
                step_results['update_suggestion'] = update_suggestion

            st.session_state.exec_step = 4
            st.rerun()

        # ============ 后处理 ============
        elif exec_step == 4:
            render_step_progress(4)  # 全部完成
            # 显示所有步骤摘要
            s1 = get_step_summary('mas1')
            s2 = get_step_summary('mas2')
            s3 = get_step_summary('mas3')
            s4 = get_step_summary('mas4')
            summaries_html = ""
            for icon, name, s in [("📥","MAS-1",s1), ("🔍","MAS-2",s2), ("📈","MAS-3",s3), ("📋","MAS-4",s4)]:
                if s:
                    summaries_html += '<div style="color:#0077b6;font-size:0.82rem;margin-bottom:4px">' + icon + " " + name + " 完成：" + s + "</div>"
            if summaries_html:
                st.markdown(summaries_html, unsafe_allow_html=True)

            with st.status("🔄 后处理：冲突协调与演化闭环", expanded=True, state="running") as status_post:
                scc = st.session_state.scc
                hitl_obj = st.session_state.hitl
                assessments = step_results['assessments']
                alerts = step_results['alerts']
                feedbacks = step_results.get('feedbacks', [])
                update_suggestion = step_results.get('update_suggestion', {})
                
                st.markdown("⏳ 正在进行MAS间冲突协调...")
                assessments, alerts, conflicts = scc.resolve_conflicts(assessments, alerts)
                if conflicts:
                    st.markdown("发现并处理 **" + str(len(conflicts)) + "** 处MAS间冲突")
                else:
                    st.markdown("MAS间未发现冲突 ✅")
                st.markdown("⏳ 收集人工复核条目...")
                pending = hitl_obj.collect_pending_reviews(assessments)
                st.markdown("待复核条目：**" + str(len(pending)) + "** 条")
                st.markdown("⏳ 评估反馈闭环与演化建议...")
                all_feedbacks = feedbacks + st.session_state.review_feedbacks
                evolution_actions = scc.evolve(all_feedbacks, update_suggestion)
                if evolution_actions:
                    st.markdown("生成 **" + str(len(evolution_actions)) + "** 条演化行动建议")
                else:
                    st.markdown("暂无演化行动建议")
                status_post.update(label="🔄 后处理完成", state="complete", expanded=False)

            # 保存最终结果
            step_results['assessments'] = assessments
            step_results['alerts'] = alerts
            st.session_state.results = step_results
            st.session_state.task_summary = scc.get_task_summary()
            st.session_state.conflicts = conflicts
            st.session_state.evolution_actions = evolution_actions

            st.session_state.pipeline_running = False
            st.session_state.pipeline_done = True
            st.session_state.exec_step = 5
            st.rerun()

    except Exception as e:
        st.session_state.logs.append("[ERROR] " + str(e))
        err_msg = str(e)
        # 检测Cookie相关错误
        if "cookie" in err_msg.lower() or "Cookie" in err_msg or "登录" in err_msg or "认证" in err_msg:
            st.session_state.cookie_error = True
            st.session_state.cookie_error_msg = err_msg
            st.session_state.pipeline_running = False
            st.session_state.pipeline_done = False
            st.rerun()
        else:
            st.error("分析过程出错：" + err_msg)
            st.session_state.pipeline_running = False
            st.session_state.pipeline_done = True


# ============================================================
# 结果展示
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

    # ---- 步骤进度条(全部完成) ----
    render_step_progress(4)

    # ---- 顶部重新分析按钮 ----
    header_c1, header_c2 = st.columns([5, 1])
    with header_c1:
        st.markdown(
            '<div style="font-size:1.2rem;font-weight:700;color:#0077b6;'
            'letter-spacing:1px">'
            '📊 智护青心全息报告</div>', unsafe_allow_html=True)
        st.caption("关键词：**" + keyword + "** | " + datetime.now().strftime('%Y-%m-%d %H:%M')
                   + " | 采集：" + str(len(contents)) + "条 | 数据来源：" + ("📡真实微博" if results.get('data_source') == 'real' else "🔄模拟数据") + " | 任务：" + task_summary.get('task_id', '-'))
    with header_c2:
        if st.button("🔄 重新分析", use_container_width=True):
            for k in list(st.session_state.keys()):
                if k not in ['keyword']:
                    del st.session_state[k]
            init_state()
            st.rerun()

    # ---- 各步骤摘要 ----
    step_sum_cols = st.columns(4)
    step_summaries = st.session_state.step_summaries
    step_info = [
        ("📥 MAS-1 数据抓取", "mas1", "badge-mas1"),
        ("🔍 MAS-2 风险识别", "mas2", "badge-mas2"),
        ("📈 MAS-3 传播研判", "mas3", "badge-mas3"),
        ("📋 MAS-4 治理反馈", "mas4", "badge-mas4"),
    ]
    for i, (title, key, badge_cls) in enumerate(step_info):
        with step_sum_cols[i]:
            s = step_summaries.get(key, '')
            st.markdown(
                '<div style="background:var(--dark-card);border:1px solid var(--dark-border);border-radius:6px;padding:10px 12px">'
                '<div style="font-size:0.8rem;font-weight:700;color:#e2e8f0;margin-bottom:3px">'
                '<span class="panel-badge ' + badge_cls + '" style="font-size:0.62rem;padding:2px 8px;margin-right:6px">'
                + title.split()[0].replace("📥","1").replace("🔍","2").replace("📈","3").replace("📋","4") +
                '</span>' + title + '</div>'
                + '<div style="font-size:0.72rem;color:#0077b6">' + (s if s else "已完成") + '</div>'
                + '</div>', unsafe_allow_html=True)

    # ---- KPI行 ----
    risk_dist = {}
    sent_dist = {}
    esc_dist = {}
    for a in assessments:
        risk_dist[a.risk_level] = risk_dist.get(a.risk_level, 0) + 1
        sent_dist[a.sentiment] = sent_dist.get(a.sentiment, 0) + 1
    for a in alerts:
        esc_dist[a.escalation_level] = esc_dist.get(a.escalation_level, 0) + 1

    kpi_items = [
        ("cyan", str(len(contents)), "📊 总帖子"),
        ("red", str(sent_dist.get('负面', 0)), "😠 负面"),
        ("amber", str(risk_dist.get('medium', 0) + risk_dist.get('high', 0) + risk_dist.get('critical', 0)), "🔶 中高风险"),
        ("amber", str(esc_dist.get('urgent', 0) + esc_dist.get('critical', 0)), "⚡ 紧急/危殆"),
        ("purple", str(sum(1 for a in assessments if a.uncertain_flag)), "⚠ 需复核"),
    ]
    kpi_cols = st.columns(5)
    for i, (color, value, label) in enumerate(kpi_items):
        with kpi_cols[i]:
            st.markdown(TPL_KPI_CARD.format(color, value, label), unsafe_allow_html=True)

    st.markdown("---")

    # ---- MAS-1 + MAS-2 并排 ----
    mas1_col, mas2_col = st.columns(2)

    with mas1_col:
        st.markdown(TPL_SCI_PANEL.format(
            "mas1", "MAS-1", "📥", "数据抓取与结构化",
            "SourceAgent <span class=\"arrow\">→</span> StructuringAgent <span class=\"arrow\">→</span> MediaParsingAgent"
        ), unsafe_allow_html=True)

        c1, c2, c3, c4 = st.columns(4)
        with c1: st.metric("内容条数", len(contents))
        with c2: st.metric("用户数", len(users))
        with c3: st.metric("交互关系", len(interactions))
        with c4: st.metric("时序事件", len(temporal_events))

        with st.expander("📝 帖子数据列表", expanded=False):
            post_data = []
            for c in contents[:100]:
                rao = next((a for a in assessments if a.content_id == c.content_id), None)
                post_data.append({
                    '时间': c.created_at,
                    '内容': c.text[:80],
                    '媒体': c.media_type,
                    '情感': rao.sentiment if rao else '-',
                    '风险': rao.risk_level if rao else '-',
                    '类型': rao.risk_type if rao else '-',
                })
            st.dataframe(pd.DataFrame(post_data), use_container_width=True, height=350)

        with st.expander("👥 关键用户画像", expanded=False):
            kol_users = [u for u in users.values() if u.is_key_opinion_leader or u.follower_count > 100000]
            if kol_users:
                for u in kol_users[:10]:
                    badge = "🔷" if u.verified else "👤"
                    kol = "⭐KOL" if u.is_key_opinion_leader else ""
                    st.markdown(badge + " **" + u.username + "** " + kol + " | 粉丝：" + format(u.follower_count, ',') + " | 认证：" + u.verified_type)
            else:
                st.info("本次采集未发现KOL用户")

    with mas2_col:
        st.markdown(TPL_SCI_PANEL.format(
            "mas2", "MAS-2", "🔍", "内容理解与风险识别",
            "MultimodalAgent <span class=\"arrow\">→</span> YouthCultureAgent <span class=\"arrow\">→</span> RiskClassifierAgent <span class=\"arrow\">→</span> RuleReviewAgent"
        ), unsafe_allow_html=True)

        # 统计
        total_count = len(assessments)
        uncertain_count = sum(1 for a in assessments if a.uncertain_flag)
        confirmed_count = total_count - uncertain_count

        # 所有条目按置信度降序排列 + 补充列
        all_items = []
        for rao in assessments:
            content = next((c for c in contents if c.content_id == rao.content_id), None)
            display_pct = min(99, 60 + int(rao.confidence * 39))
            all_items.append({
                '序号': len(all_items) + 1,
                '内容': (content.text[:60] + '...') if content else '-',
                '情感': rao.sentiment,
                '置信度': f"{display_pct}%",
                '_raw_conf': rao.confidence,
                '舆情类型': rao.risk_type,
                '风险等级': rao.risk_level,
                '需复核': '⚠️' if rao.uncertain_flag else '✅',
            })
        # 按原始置信度降序
        all_items.sort(key=lambda x: x['_raw_conf'], reverse=True)
        # 重排序号
        for i, item in enumerate(all_items):
            item['序号'] = i + 1
        df = pd.DataFrame(all_items)
        df = df.drop(columns=["_raw_conf"])

        st.markdown(
            f'<div style="font-size:0.82rem;color:#3a6880;margin-bottom:6px">'
            f'共 {total_count} 条 | ✅ 确认 {confirmed_count} 条 | ⚠️ 待复核 {uncertain_count} 条 '
            f'| 按置信度降序排列</div>',
            unsafe_allow_html=True
        )
        st.dataframe(
            df,
            column_config={
                '序号': st.column_config.NumberColumn(width=40),
                '置信度': st.column_config.TextColumn(width=55),
                '需复核': st.column_config.TextColumn(width=50),
            },
            use_container_width=True,
            height=min(350, 40 + len(df) * 35),
            hide_index=True,
        )

        with st.expander("🗣️ 圈层黑话识别", expanded=False):
            youth_posts = [(c, rao) for c, rao in zip(contents, assessments) if rao.youth_culture_flags]
            if youth_posts:
                for c, rao in youth_posts[:10]:
                    st.markdown("**" + c.text[:60] + "...**")
                    st.markdown(" → " + "、".join(["`" + f + "`" for f in rao.youth_culture_flags]))
            else:
                st.info("未检测到网络黑话/谐音梗")

        review_summary = {
            '确认分类': sum(1 for a in assessments if not a.uncertain_flag),
            '需人工复核': sum(1 for a in assessments if a.uncertain_flag),
        }
        fig_review = px.bar(pd.DataFrame([review_summary]),
                          color_discrete_map={
                              '确认分类': '#00d4ff', '需人工复核': '#0a84ff'
                          })
        fig_review.update_layout(**_plotly_layout_base(250))
        st.plotly_chart(fig_review, use_container_width=True, config=_plotly_config())

    st.markdown(TPL_STEP_CONNECTOR, unsafe_allow_html=True)

    # ---- MAS-3 + MAS-4 并排 ----
    mas3_col, mas4_col = st.columns(2)

    with mas3_col:
        st.markdown(TPL_SCI_PANEL.format(
            "mas3", "MAS-3", "📈", "传播研判与风险升级",
            "DiffusionAgent <span class=\"arrow\">→</span> ForecastAgent <span class=\"arrow\">→</span> RiskExplorerAgent"
        ), unsafe_allow_html=True)

        # 科幻蓝配色图表
        spread_scores = [a.spread_score for a in alerts]
        fig_spread = px.histogram(x=spread_scores, nbins=20, labels={'x': '扩散指数'},
                                  color_discrete_sequence=['#00d4ff'])
        fig_spread.update_layout(**_plotly_layout_base(280))
        st.plotly_chart(fig_spread, use_container_width=True, config=_plotly_config())

        esc_c1, esc_c2 = st.columns(2)
        with esc_c1:
            esc_df = pd.DataFrame([{'等级': k, '数量': v} for k, v in esc_dist.items()])
            esc_labels = {'normal': '正常', 'warning': '预警', 'urgent': '紧急', 'critical': '危殆'}
            esc_df['等级'] = esc_df['等级'].map(lambda x: esc_labels.get(x, x))
            fig_esc = px.pie(esc_df, values='数量', names='等级',
                             color='等级', color_discrete_map={
                                 '正常': '#00d4ff', '预警': '#4dc9f6',
                                 '紧急': '#0a84ff', '危殆': '#0055cc'
                             })
            fig_esc.update_layout(**_plotly_layout_base(250, margin=dict(l=20, r=20, t=30, b=20)))
            st.plotly_chart(fig_esc, use_container_width=True, config=_plotly_config())

        with esc_c2:
            trend_dist = {}
            for a in alerts:
                trend_dist[a.trend] = trend_dist.get(a.trend, 0) + 1
            trend_labels = {'rising': '上升', 'peak': '峰值', 'declining': '下降', 'stable': '稳定'}
            trend_df = pd.DataFrame([{'趋势': trend_labels.get(k, k), '数量': v} for k, v in trend_dist.items()])
            fig_trend_pie = px.pie(trend_df, values='数量', names='趋势',
                                   color='趋势', color_discrete_map={
                                       '上升': '#0a84ff', '峰值': '#4dc9f6',
                                       '下降': '#00d4ff', '稳定': '#0055cc'
                                   })
            fig_trend_pie.update_layout(**_plotly_layout_base(250, margin=dict(l=20, r=20, t=30, b=20)))
            st.plotly_chart(fig_trend_pie, use_container_width=True, config=_plotly_config())

        with st.expander("🔗 关键传播路径", expanded=False):
            high_alerts = [a for a in alerts if a.spread_score >= 50]
            if high_alerts:
                for alert in high_alerts[:5]:
                    content = next((c for c in contents if c.content_id == alert.content_id), None)
                    st.markdown("**扩散指数 " + str(alert.spread_score) + "** | " + alert.escalation_level + " | 趋势：" + alert.trend)
                    if content:
                        st.markdown("  内容：" + content.text[:80])
                    if alert.diffusion_path:
                        for step in alert.diffusion_path:
                            st.markdown("  → " + step['stage'] + "：" + step['user'] + " - " + step['action'])
                    if alert.novel_pattern_flag:
                        st.warning("  ⚠️ 检测到新型传播模式")
                    st.divider()
            else:
                st.info("未发现高扩散内容")

    with mas4_col:
        st.markdown(TPL_SCI_PANEL.format(
            "mas4", "MAS-4", "📋", "治理执行与反馈",
            "GovernanceAgent <span class=\"arrow\">→</span> AuditAgent <span class=\"arrow\">→</span> FeedbackAgent <span class=\"arrow\">→</span> UpdateAgent"
        ), unsafe_allow_html=True)

        with st.expander("📄 智护青心报告", expanded=True):
            if report_text:
                st.markdown(report_text)
            else:
                st.warning("报告生成失败")

        with st.expander("🎯 治理行动清单", expanded=False):
            if actions:
                for action in actions:
                    action_labels = {
                        'monitor': '👀 监测', 'respond': '🗣️ 回应',
                        'escalate': '🚨 升级', 'suppress': '🛑 压制'
                    }
                    st.markdown("**" + action_labels.get(action.action_type, action.action_type) + "** | "
                               + "风险：" + action.risk_level + " | 时限：" + action.timeline)
                    st.markdown("  策略：" + action.strategy)
                    st.markdown("  责任方：" + action.responsible_party)
                    st.divider()
            else:
                st.success("无需立即采取治理行动 ✅")

    st.markdown("---")

    # ---- 可视化总览 ----
    st.markdown(
        '<div style="font-size:1rem;font-weight:700;color:#0077b6;'
        'margin-bottom:10px">📊 可视化总览</div>',
        unsafe_allow_html=True)

    viz1, viz2 = st.columns(2)
    with viz1:
        sent_df = pd.DataFrame([{'情感': k, '数量': v} for k, v in sent_dist.items()])
        fig_sent = px.pie(sent_df, values='数量', names='情感',
                          color='情感', color_discrete_map={
                              '正面': '#00d4ff', '负面': '#0a84ff', '中性': '#0055cc'
                          })
        fig_sent.update_traces(textposition='inside', textinfo='percent+label')
        fig_sent.update_layout(**_plotly_layout_base(350, margin=dict(l=20, r=20, t=30, b=20)))
        st.plotly_chart(fig_sent, use_container_width=True, config=_plotly_config())

    with viz2:
        risk_order = ['low', 'medium', 'high', 'critical']
        risk_labels = {'low': '低', 'medium': '中', 'high': '高', 'critical': '危殆'}
        risk_df = pd.DataFrame([
            {'等级': risk_labels.get(k, k), '数量': risk_dist.get(k, 0)}
            for k in risk_order if risk_dist.get(k, 0) > 0
        ])
        fig_risk = px.bar(risk_df, x='等级', y='数量', color='等级',
                          color_discrete_map={
                              '低': '#00d4ff', '中': '#4dc9f6',
                              '高': '#0a84ff', '危殆': '#0055cc'
                          })
        fig_risk.update_layout(**_plotly_layout_base(350))
        st.plotly_chart(fig_risk, use_container_width=True, config=_plotly_config())

    viz3, viz4 = st.columns(2)
    with viz3:
        type_dist = {}
        for a in assessments:
            type_dist[a.risk_type] = type_dist.get(a.risk_type, 0) + 1
        type_df = pd.DataFrame([
            {'类型': k, '数量': v} for k, v in sorted(type_dist.items(), key=lambda x: -x[1])
        ])
        fig_type = px.bar(type_df, x='类型', y='数量', color='数量',
                          color_continuous_scale=['#0a1628', '#00d4ff'])
        fig_type.update_layout(**_plotly_layout_base(350, margin=dict(l=40, r=20, t=30, b=60)))
        st.plotly_chart(fig_type, use_container_width=True, config=_plotly_config())

    with viz4:
        radar_cats = ['传播力', '负面强度', '负面占比', '不确定性', '扩散趋势', '新型模式']
        max_spread = max((a.spread_score for a in alerts), default=1) or 1
        radar_values = [
            max_spread,
            sent_dist.get('负面', 0) / max(1, len(assessments)) * 100,
            (risk_dist.get('medium', 0) + risk_dist.get('high', 0) + risk_dist.get('critical', 0)) / max(1, len(assessments)) * 100,
            sum(1 for a in assessments if a.uncertain_flag) / max(1, len(assessments)) * 100,
            sum(1 for a in alerts if a.trend == 'rising') / max(1, len(alerts)) * 100,
            sum(1 for a in alerts if a.novel_pattern_flag) / max(1, len(alerts)) * 100,
        ]
        fig_radar = go.Figure(data=go.Scatterpolar(
            r=radar_values + [radar_values[0]],
            theta=radar_cats + [radar_cats[0]],
            fill='toself',
            fillcolor='rgba(0,212,255,0.2)',
            line=dict(color='#00d4ff', width=2),
        ))
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100],
                                       gridcolor='#0f2040', color='#0099cc')),
            showlegend=False, **_plotly_layout_base(400))
        st.plotly_chart(fig_radar, use_container_width=True, config=_plotly_config())

    # 时间趋势
    if temporal_events:
        st.markdown(
            '<div style="font-size:1rem;font-weight:700;color:#0077b6;'
            'margin-bottom:10px">📉 时间趋势</div>',
            unsafe_allow_html=True)
        trend_df = pd.DataFrame([
            {'时间': e.event_time, '热度': e.event_magnitude, '类型': e.event_type}
            for e in temporal_events
        ])
        fig_trend = px.area(trend_df, x='时间', y='热度', color='类型',
                            color_discrete_map={
                                'burst': '#0a84ff', 'steady': '#4dc9f6', 'decay': '#00d4ff'
                            })
        fig_trend.update_layout(**_plotly_layout_base(300,
            xaxis_title="时间", yaxis_title="帖子数量"))
        st.plotly_chart(fig_trend, use_container_width=True, config=_plotly_config())

    # 情感趋势堆叠图
    if temporal_events:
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
                                    '正面': '#00d4ff', '负面': '#0a84ff', '中性': '#0055cc'
                                })
            fig_stack.update_layout(**_plotly_layout_base(300))
            st.plotly_chart(fig_stack, use_container_width=True, config=_plotly_config())

    st.markdown("---")

    # ---- 人工复核 + 演化闭环 ----
    hitl_col, evo_col = st.columns(2)

    with hitl_col:
        st.markdown(TPL_HITL_HEADER, unsafe_allow_html=True)
        hitl = st.session_state.hitl
        if hitl:
            pending = hitl.pending_reviews
            stats = hitl.get_review_stats()
            c1, c2, c3 = st.columns(3)
            with c1: st.metric("待复核", stats['pending'])
            with c2: st.metric("已复核", stats['completed'])
            with c3: st.metric("复核率",
                              str(stats['completed']) + "/" + str(stats['completed'] + stats['pending'])
                              if stats['completed'] + stats['pending'] > 0 else "0/0")

            if pending:
                with st.expander("⚠️ 待复核条目（" + str(len(pending)) + "）", expanded=True):
                    for idx, rao in enumerate(pending[:10]):
                        content = next((c for c in contents if c.content_id == rao.content_id), None)
                        st.markdown(TPL_REVIEW_CARD, unsafe_allow_html=True)
                        col_r1, col_r2 = st.columns([3, 1])
                        with col_r1:
                            if content:
                                st.markdown("**内容**：" + content.text[:100])
                            st.markdown("**判定**：情感=" + rao.sentiment + " | "
                                       + "风险=" + rao.risk_level + " | 类型=" + rao.risk_type)
                            st.markdown("**复核原因**：" + rao.boundary_review)
                            if rao.evidence:
                                st.markdown("**证据**：" + '；'.join(rao.evidence[:2]))
                        with col_r2:
                            key_base = "hitl_" + rao.content_id + "_" + str(idx)
                            decision = st.radio("裁决", ["confirm", "override", "dismiss"],
                                                format_func=_fmt_decision,
                                                key=key_base + "_dec")
                            if decision == "override":
                                new_risk = st.selectbox("新风险等级",
                                                        ["low", "medium", "high", "critical"],
                                                        key=key_base + "_risk")
                                new_sent = st.selectbox("新情感", ["正面", "负面", "中性"],
                                                        key=key_base + "_sent")
                            else:
                                new_risk = None
                                new_sent = None
                            note = st.text_input("备注", key=key_base + "_note", placeholder="复核意见...")
                            if st.button("提交", key=key_base + "_btn"):
                                fb = hitl.review_item(
                                    rao.content_id, decision, new_risk, new_sent, note)
                                if fb:
                                    st.session_state.review_feedbacks.append(fb)
                                st.rerun()
                        st.markdown(TPL_REVIEW_CARD_END, unsafe_allow_html=True)
            else:
                st.success("所有条目已完成复核 ✅")

            if hitl.completed_reviews:
                with st.expander("📝 复核记录", expanded=False):
                    review_df = pd.DataFrame(hitl.completed_reviews)
                    st.dataframe(review_df, use_container_width=True, height=200)
        else:
            st.info("请先运行全流程分析")

    with evo_col:
        st.markdown(TPL_EVO_HEADER, unsafe_allow_html=True)

        with st.expander("⚖️ MAS间冲突协调", expanded=False):
            if conflicts:
                for c in conflicts[:10]:
                    st.markdown(TPL_EVOLUTION_ITEM.format(
                        "冲突：" + c['type'] + " | "
                        + "MAS-2风险：" + c['mas2_risk'] + " | MAS-3扩散：" + c['mas3_spread'] + " | "
                        + "处置：" + c['resolution']
                    ), unsafe_allow_html=True)
            else:
                st.success("MAS间未发现冲突 ✅")

        with st.expander("🧬 演化行动建议", expanded=False):
            if evolution_actions:
                for action in evolution_actions:
                    st.markdown(TPL_EVOLUTION_ITEM.format(action), unsafe_allow_html=True)
            else:
                st.info("暂无演化行动建议")

        with st.expander("📦 系统更新建议", expanded=False):
            if update_suggestion:
                col_u1, col_u2, col_u3 = st.columns(3)
                with col_u1:
                    st.markdown("**规则库更新**")
                    for r in update_suggestion.get('rule_updates', []):
                        st.markdown("- " + r)
                    if not update_suggestion.get('rule_updates'):
                        st.caption("暂无")
                with col_u2:
                    st.markdown("**语料库更新**")
                    for c_item in update_suggestion.get('corpus_updates', []):
                        st.markdown("- " + c_item)
                    if not update_suggestion.get('corpus_updates'):
                        st.caption("暂无")
                with col_u3:
                    st.markdown("**模型优化**")
                    if update_suggestion.get('model_update_flag'):
                        st.warning("🔧 建议重新训练或微调分类模型")
                    else:
                        st.success("暂不需要模型更新")

        with st.expander("📜 演化历史", expanded=False):
            if st.session_state.scc and st.session_state.scc.history:
                for h in reversed(st.session_state.scc.history[-10:]):
                    st.markdown("- **" + h['keyword'] + "** (" + h['timestamp'][:16] + ") | "
                               + "内容：" + str(h['summary']['contents']) + " | "
                               + "预警：" + str(h['summary']['alerts']) + " | "
                               + "行动：" + str(h['summary']['actions']))
            else:
                st.info("暂无历史记录")

    # 底部
    st.markdown(
        '<div style="text-align:center;color:#7aaccc;font-size:0.72rem;padding:16px 0">'
        '智护青心 · Powered by SiliconFlow + 豆包大模型 · 4层MAS架构 · 14 Agent</div>',
        unsafe_allow_html=True)
