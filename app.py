from datetime import date, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

from wearlog.analysis import activity_neighbors, goal_feedback, summarize
from wearlog.charts import COLORS, trend
from wearlog.ingest import demo, read_csv
from wearlog.window_import import health_stream, read_window
from wearlog.guidance_ui import show_guidance
from wearlog.model import METRICS
from wearlog.quality import daily_values, sources

st.set_page_config(page_title="Wearlog 1.1 · 循迹健康手记", page_icon="◒", layout="wide")
st.html("""
<style>
.block-container{max-width:1220px;padding-top:3.8rem;padding-bottom:3rem}
header[data-testid="stHeader"]{background:transparent;height:2.5rem}
h1,h2,h3{letter-spacing:-.045em}
.mast{display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #d5dce9;padding-bottom:15px;color:#31488e}
.brand{font-weight:750;font-size:21px;letter-spacing:.05em}
.logo{background:#344f9d;color:#fff;padding:3px 9px;border-radius:9px;margin-right:9px}
.privacy{font-size:14px;color:#586a83}
.kpi{background:#fbfbfc;border:1px solid #dbe0e8;border-radius:16px;padding:20px 20px 16px;min-height:156px}
.klabel{font-weight:650;font-size:16px}.swatch{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}
.kvalue{font-size:clamp(24px,3vw,40px);font-weight:650;letter-spacing:-.055em;line-height:1.6}
.unit,.coverage{font-size:14px;color:#566780;font-weight:400;letter-spacing:0}
.strip{display:flex;align-items:flex-end;height:25px;gap:3px;margin:3px 0 9px}
.strip i{flex:1;border-radius:2px}
[data-testid="stVerticalBlockBorderWrapper"]{background:#fafbfc}
[data-testid="stFileUploaderDropzoneInstructions"]{display:none}
</style>
""")
st.html('<div class="mast"><span class="brand"><span class="logo">◒</span>循迹 · 健康手记</span><span class="privacy">Wearlog 1.1</span></div>')

with st.sidebar:
    st.header("数据设置")
    mode = st.radio("数据模式", ["模拟数据", "导入数据"], horizontal=True,key="mode")
    upload = None
    if mode == "导入数据":
        limit = st.get_option("server.maxUploadSize")
        upload = st.file_uploader(f"选择健康文件（每份上限 {limit} MB）", type=["xml", "zip", "csv"])
        st.caption("支持 Apple 健康原始 ZIP、导出 XML 或每日 CSV。")
        st.download_button("下载 CSV 格式示例", "date,source,steps,sleep_hours,resting_hr,exercise_min\n2025-01-01,手表,6320,7.5,62,30\n".encode("utf-8-sig"), "示例.csv")
    tz = st.selectbox("XML 归集时区", ["Asia/Shanghai","Asia/Tokyo","Europe/London","America/New_York","America/Los_Angeles","UTC"])
    st.caption("CSV 使用表内日期。上传文件仅在当前本地会话中处理。")

is_health = upload is not None and upload.name.lower().endswith((".xml", ".zip"))
identity = ("file", upload.file_id) if upload is not None else (mode,)
if st.session_state.get("identity") != identity:
    for k in list(st.session_state):
        if k.startswith(("source_", "goal_", "end_date", "advice_")) or k in ("batch", "options", "daily_result", "daily_key", "window", "window_spec", "xml_end"):
            del st.session_state[k]
    st.session_state.identity = identity
if mode == "导入数据" and upload is None:
    st.title("导入健康数据")
    st.info("点击侧栏的文件选择按钮，选择健康导出 ZIP、XML 或每日汇总 CSV。")
    st.stop()
if is_health:
    with st.sidebar.form("xml_filter"):
        st.subheader("筛选分析时段")
        length = st.radio("观察周期", [7, 15, 30], index=1, horizontal=True,
                          format_func=lambda n: f"{n} 天", key="xml_length")
        picked_end = st.date_input("结束日期（留空取最新记录日）", value=None,
                                   min_value=date(1900, 1, 1), max_value=date(2100, 12, 31),
                                   key="xml_end")
        st.caption("自动保留同样长的上一周期，用于比较。")
        submitted = st.form_submit_button("筛选并分析", type="primary")
    spec = (length, picked_end, tz)
    if spec != st.session_state.get("window_spec"):
        if not submitted:
            st.info("请在侧栏确认时区与分析时段，然后点击「筛选并分析」。")
            st.stop()
        # Discard the previous window before allocating samples for the new one.
        for key in ("window", "window_spec", "batch", "options", "daily_key", "daily_result"):
            st.session_state.pop(key, None)
        status = st.empty()
        try:
            with st.spinner("正在筛选四项指标并匹配时间范围…"):
                with health_stream(upload) as stream:
                    window = read_window(stream, length, ZoneInfo(tz), picked_end,
                                         lambda n: status.caption(f"已扫描 {n:,} 条记录…"))
        except (OSError, ValueError) as exc:
            st.error(str(exc))
            st.stop()
        finally:
            status.empty()
        st.session_state.window = window
        st.session_state.window_spec = spec
        st.session_state.batch = window.batch
        st.session_state.options = sources(window.batch)
    window = st.session_state.window
    st.sidebar.caption(f"扫描 {window.scanned:,} 条记录，筛入 {len(window.batch.samples):,} 条候选样本。")
    if window.end is not None:
        st.sidebar.caption(f"筛选范围（含上期）　{window.first} 至 {window.end}")
elif "batch" not in st.session_state:
    try:
        if upload is None:
            st.session_state.batch = demo()
        else:
            upload.seek(0)
            st.session_state.batch = read_csv(upload)
        st.session_state.options = sources(st.session_state.batch)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
batch = st.session_state.batch
chosen = {}
with st.sidebar.expander("各指标的数据来源"):
    for key, options in st.session_state.options.items():
        chosen[key] = st.selectbox(METRICS[key][0], options, key="source_"+key)
    st.caption("默认选择有效候选样本最多的来源，可手动切换。")

daily_key = (tz, tuple(chosen.items()))
if st.session_state.get("daily_key") != daily_key:
    daily, audit = daily_values(batch, chosen, ZoneInfo(tz))
    if is_health:
        daily = {(d, k): v for (d, k), v in daily.items() if window.first <= d <= window.end}
    st.session_state.daily_result = daily, audit
    st.session_state.daily_key = daily_key
days, audit = st.session_state.daily_result
if not days:
    st.warning("没有可分析的指标日。可调整结束日期、观察周期或来源，并检查文件中的指标与单位。")
    st.write(dict(audit))
    st.stop()
latest = max(d for d, k in days)
first = min(d for d, k in days)
title, controls = st.columns([1.55,1])
with title:
    st.title("健康概览")
    st.markdown(f"**{'模拟数据 · 离线演示' if upload is None else '导入数据 · 本地文件'}**　 /　 {tz}")
if is_health:
    span, end = length, window.end
    controls.metric("当前观察周期", f"{span} 天")
else:
    with controls:
        span = st.radio("观察周期", [7, 15, 30], index=1, format_func=lambda n: f"{n} 天", horizontal=True, key="span")
    with st.sidebar:
        saved = st.session_state.get("end_date", latest)
        if not first <= saved <= latest:
            st.session_state.end_date = latest
        end = st.date_input("周期结束日期", latest, min_value=first,max_value=latest,key="end_date")
st.caption(f"本期　{end-timedelta(days=span-1):%Y.%m.%d} — {end:%Y.%m.%d}　　 上期　{end-timedelta(days=2*span-1):%Y.%m.%d} — {end-timedelta(days=span):%Y.%m.%d}")

periods = {k:summarize(days,k,end,span) for k in METRICS}
for column, (key, (name, unit)) in zip(st.columns(4), METRICS.items()):
    p = periods[key]
    value = "—" if p.average is None else f"{p.average:,.{0 if key == 'steps' else 1}f}"
    color = COLORS[key]
    peak = max((v for v in p.values if v is not None),default=1) or 1
    bars = "".join(f'<i style="height:{max(2, round(25*v/peak)) if v is not None else 0}px;background:{color};opacity:.65"></i>' for v in p.values)
    with column:
        st.html(f'<div class="kpi"><span class="klabel"><b class="swatch" style="background:{color}"></b>{name}</span><div class="kvalue">{value} <span class="unit">{unit}</span></div><div class="strip" aria-hidden="true">{bars}</div><span class="coverage">日均值 · 有记录 {p.count}/{span} 天</span></div>')

overview, advice, goals, quality = st.tabs(["指标趋势", "分析与建议", "个人目标", "数据质量与口径"])
with overview:
    with st.container(border=True):
        left, right = st.columns([2,1])
        left.subheader("每日变化")
        metric = right.selectbox("趋势指标", list(METRICS),format_func=lambda k:METRICS[k][0],label_visibility="collapsed")
        period = periods[metric]
        target = st.session_state.get("goal_saved_"+metric)
        st.plotly_chart(trend(period, metric, target), use_container_width=True, theme=None, config={"displayModeBar":False})
        unit = METRICS[metric][1]
        st.markdown(f"<u>上一周期比较</u>　 本期 {period.count}/{span} 天 · 上期 {period.prior_count}/{span} 天 · 可配对 {period.pairs} 天", unsafe_allow_html=True)
        comparison = "配对覆盖不足，暂不计算差值" if period.difference is None else f"配对日均差 {period.difference:+,.2f} {unit}"
        slope = "记录不足，暂不估计趋势" if period.slope is None else f"Theil–Sen 趋势 {period.slope:+,.2f} {unit}/天"
        st.write(comparison + "　｜　" + slope)
    with st.expander("查看本期每日数值"):
        st.table([{"日期": str(d), **{f"{n}（{u}）": "—" if (d,k) not in days else f"{days[d,k]:,.2f}" for k,(n,u) in METRICS.items()}} for d in period.dates])
with advice:
    show_guidance(days, end, span, tz, demo=upload is None)
with goals:
    st.subheader("个人目标与反馈")
    st.write("设置一项每日下限，按有记录的日期查看达标情况。目标只对当前会话有效。")
    g = st.selectbox("目标指标", ["steps","exercise_min","sleep_hours"],format_func=lambda k:METRICS[k][0])
    with st.form("target_form"):
        target = st.number_input(f"我的每日目标（{METRICS[g][1]}）",min_value=0.1,
                                 max_value={"steps":200000., "exercise_min":1500., "sleep_hours":25.}[g],
                                 value=None,placeholder="输入个人目标",key="goal_value_"+g)
        if st.form_submit_button("保存目标") and target is not None:
            st.session_state["goal_saved_"+g] = target
            st.rerun()
    saved = st.session_state.get("goal_saved_"+g)
    if saved is not None:
        st.markdown(f"**每日目标　{saved:g} {METRICS[g][1]}**")
        st.info(goal_feedback(periods[g],saved))
    st.caption("反馈来自本地规则引擎，使用覆盖天数与达标天数生成。静息心率仅作观察。")
    st.divider()
    st.subheader("活动相似日")
    st.write(f"以 {end:%m 月 %d 日} 为参照，用最近邻方法回看上期步数和运动时间最接近的三天。")
    neighbors, note = activity_neighbors(days, end, span)
    st.caption(note)
    if neighbors:
        rows = []
        for day, distance in [(end, 0.0), *neighbors]:
            rows.append({"日期": str(day), "记录": "参照日" if day == end else "相似日",
                         "步数": f"{days[day,'steps']:,.0f}",
                         "运动分钟": f"{days[day,'exercise_min']:.1f}", "标准化距离": f"{distance:.2f}"})
        st.table(rows)
        st.caption("两项差值按各自上期标准差缩放，欧氏距离越小，活动记录越接近。")
with quality:
    st.subheader("覆盖与清洗记录")
    st.table([{"指标": METRICS[k][0],"来源":chosen.get(k,"—"),"本期覆盖":f"{p.count}/{span} 天","上期覆盖":f"{p.prior_count}/{span} 天","配对天数":p.pairs} for k,p in periods.items()])
    st.caption("有记录只说明当天存在样本，不能证明全天佩戴。导入计数覆盖整份文件，来源与去重计数仅针对筛入的候选样本。")
    if audit:
        st.table([{"处理事项":k,"数量":v} for k,v in sorted(audit.items())])
    else:
        st.write("本次没有记录到清洗排除项。")
    st.markdown("""**指标口径**

- 步数与运动分钟每项只取一个来源。完全重复先去重，同源重叠优先起始较早、同起点较长的记录，舍弃重叠样本可能低估总量。跨日按实际经过时间分摊。
- 睡眠合并所选来源的有效睡眠区间，按当地午夜拆分，包括午睡。在床和清醒标签不计时。静息心率取设备标记样本的日算术平均。
- 周期均值只使用有记录的日值。两期按相对日序配对，配对覆盖至少 70% 才显示日均差。本期覆盖至少 70% 且至少 3 天才显示两两斜率中位数。展示门槛属于项目规则。
- 换设备、短时佩戴、旅行或当天尚未结束均会影响解读。趋势只描述所选时段。""")
st.divider()
st.caption("教学与个人健康促进原型，未经临床验证。不能用于疾病诊断、治疗决策或药物调整。")
