"""Local, descriptive references for generally healthy ambulatory adults aged 18–60."""
from dataclasses import dataclass
from datetime import timedelta
from math import ceil
from statistics import mean


SLEEP_SOURCE = "[CDC 成人睡眠建议与作息习惯](https://www.cdc.gov/sleep/about/index.html) · [CDC 24 小时平均时长口径](https://www.cdc.gov/cdi/indicator-definitions/sleep.html)"
STEPS_SOURCE = "[Tudor-Locke 与 Bassett，2004，健康成人计步分层](https://pubmed.ncbi.nlm.nih.gov/14715035/)"
ACTIVITY_SOURCE = "[WHO 身体活动指南，2020](https://www.who.int/publications/i/item/9789240015128) · [CDC 成人活动量示例](https://www.cdc.gov/physical-activity-basics/guidelines/adults.html)"


@dataclass(frozen=True)
class Finding:
    title: str
    detail: str
    action: str


def daily_finding(days, metric, dates):
    """Only compare sufficient, observed, completed calendar days."""
    if metric not in ("sleep_hours", "steps"):
        raise ValueError("仅支持睡眠或步数对照。")
    observed = [(d, days[d, metric]) for d in dates if (d, metric) in days]
    n = len(observed)
    required = max(5, ceil(.7 * len(dates)))
    coverage = f"{len(dates)} 个已结束的自然日中有 {n} 天记录"
    if n < required:
        return Finding("先补足记录", f"{coverage}。本窗口的展示门槛为 {required} 天。",
                       "先核对所选来源和佩戴情况。保留缺失日，等有足够记录再作对照。")

    average = mean(value for _, value in observed)
    low_day, low = min(observed, key=lambda item: item[1])
    if metric == "sleep_hours":
        short = sum(value < 7 for _, value in observed)
        detail = (f"{coverage}，记录日平均 {average:.2f} 小时。按未四舍五入的日值，"
                  f"{short}/{n} 天少于 7 小时，含午睡。")
        if average < 7:
            action = (f"先核对 {low_day:%m 月 %d 日} 的睡眠记录（{low:.2f} 小时）是否漏戴。"
                      "若记录与实际作息相符，下周可先固定起床时间，用睡眠日记核对入睡、起床与午睡。")
            return Finding("记录日均睡眠低于 7 小时参考线", detail, action)
        if short:
            return Finding("均值达到参考线，部分日期较短", detail,
                           f"可从 {low_day:%m 月 %d 日} 回看作息和漏记情况，同时记下醒来是否精神。")
        return Finding("有记录日的睡眠时长均达到参考线", detail,
                       "可沿用当前作息，并记录次日精神感受。睡眠质量还需要其他信息。")

    if average < 5000:
        band = "低于 5,000"
    elif average < 7500:
        band = "5,000 至不足 7,500"
    elif average < 10000:
        band = "7,500 至不足 10,000"
    else:
        band = "至少 10,000"
    detail = (f"{coverage}，日均 {average:,.1f} 步，落在「{band} 步/日」区间。"
              "这是健康成人计步器研究提出的描述性分层。")
    if average < 7500:
        action = (f"回看 {low_day:%m 月 %d 日}（{low:,.0f} 步）是否换了设备、骑车或游泳。"
                  "若确实步行较少且希望增加活动，可选一段方便的日常路程步行，下周用同一来源复看。")
    else:
        action = "可回顾哪些出行习惯帮助维持步行量。若关心有氧运动是否充足，可继续填写下方的周活动记录。"
    return Finding("本期步行量所在区间", detail, action)


def aerobic_finding(moderate, vigorous):
    if moderate is None or vigorous is None:
        return Finding("需要活动强度信息", "设备运动分钟没有区分有氧项目和强度。",
                       "可按下方日期回看训练日记，分别填入两类有氧活动的全周总分钟。确认为零才填 0。")
    if moderate < 0 or vigorous < 0 or moderate + vigorous > 7 * 24 * 60:
        return Finding("请核对周时长", "两类时长需非负，合计不能超过一周总分钟数。",
                       "检查是否误填秒数，或重复计入同一段活动。")
    equivalent = moderate + 2 * vigorous
    detail = f"自报 {moderate} 分钟中等强度 + 2 × {vigorous} 分钟高强度 = {equivalent} 分钟中等强度等效量。"
    if equivalent < 150:
        return Finding("自报有氧量低于每周参考下限", detail + f" 与 150 分钟相差 {150-equivalent} 分钟。",
                       "若希望增加活动，可从适合自己的一段快走开始，分散到一周，并按实际强度记录。")
    return Finding("自报有氧量达到每周参考下限", detail,
                   "可回顾这个安排是否容易持续。肌肉强化活动需另外记录，当前判断仅覆盖有氧部分。")


def review_dates(end, length, today):
    start = end - timedelta(days=length-1)
    last = min(today - timedelta(days=1), end)
    return [start + timedelta(days=i) for i in range((last-start).days + 1)]
