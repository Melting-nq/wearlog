from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

from .guidance import (ACTIVITY_SOURCE, SLEEP_SOURCE, STEPS_SOURCE, aerobic_finding,
                       daily_finding, review_dates)


def show_finding(result):
    st.markdown(f"**{result.title}**")
    st.write(result.detail)
    st.info(result.action)


def show_guidance(days, end, length, tz, demo):
    st.subheader("这段记录能支持哪些建议？")
    label = "演示对象为 18–60 岁、一般健康且可自主步行的成人" if demo else "记录对象为 18–60 岁、一般健康且可自主步行的成人"
    applicable = st.checkbox(label, value=demo, key="advice_scope")
    if not applicable:
        st.caption("确认适用范围后可查看成人参考值。其他人群仍可使用趋势与个人目标。")
        return
    today = datetime.now(ZoneInfo(tz)).date()
    dates = review_dates(end, length, today)
    if not dates or end > today:
        st.info("请选择已结束的观察时段，或将结束日期设为今天。")
        return
    last = dates[-1]
    st.caption(f"对照时段　{dates[0]} 至 {last}。排除尚未结束的今天；缺失日单独计数。")
    for metric, title, source, note in [
        ("sleep_hours", "睡眠时长", SLEEP_SOURCE,
         "7 小时用于参考日均时长。CDC 监测使用自报的 24 小时平均值；设备按自然日估算，跨夜分段、漏戴和夏令时均会影响对照。"),
        ("steps", "日常步行", STEPS_SOURCE,
         "计步分层仅描述步行量。设备、佩戴时间及非步行活动影响解释，1 万步并非个人必须达到的目标。"),
    ]:
        with st.container(border=True):
            st.markdown(f"### {title}")
            show_finding(daily_finding(days, metric, dates))
            st.caption(note)
            st.markdown(source)
    with st.container(border=True):
        st.markdown("### 每周有氧活动")
        week = [last - timedelta(days=i) for i in reversed(range(7))]
        recorded = [days[d, "exercise_min"] for d in week if (d,"exercise_min") in days]
        st.write(f"{week[0]} 至 {last}，共 7 个已结束的自然日。")
        if recorded:
            st.caption(f"设备运动时间合计 {sum(recorded):g} 分钟，覆盖 {len(recorded)}/7 天。此值仅供回忆，以下自报值单独计算。")
        else:
            st.caption("该周没有设备运动分钟，可使用个人训练日记填写。")
        st.write("按这一整周的实际活动填写，两个时长互不重复。只掌握部分记录时请留空。")
        cols = st.columns(2)
        moderate = cols[0].number_input("中等强度有氧活动（分钟）", min_value=0, max_value=10080, value=None,
                                         key=f"advice_mod_{last}_{tz}", placeholder="如快走，按实际强度")
        vigorous = cols[1].number_input("高强度有氧活动（分钟）", min_value=0, max_value=10080, value=None,
                                        key=f"advice_vig_{last}_{tz}", placeholder="如跑步，按实际强度")
        show_finding(aerobic_finding(moderate, vigorous))
        st.caption("WHO 成人每周建议量为中等强度有氧 150–300 分钟、高强度 75–150 分钟或等效组合。此处只比较下限。")
        st.markdown(ACTIVITY_SOURCE)
    st.caption("静息心率请在「指标趋势」查看。现有数据缺少症状、测量条件与临床背景，规则不据此给出疾病或药物建议。")
    with st.expander("数据足够的条件"):
        st.write("睡眠与步数分别要求至少 5 个有效日，且覆盖已结束观察日的 70%（向上取整）。"
                 "这是本项目的显示条件。即使每天都有样本，佩戴是否完整仍需本人核对。")
