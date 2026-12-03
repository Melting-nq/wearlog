import plotly.graph_objects as go

from .model import METRICS

COLORS = {"steps": "#4962ac", "sleep_hours": "#8978ad",
          "resting_hr": "#b37579", "exercise_min": "#4c8a84"}


def trend(period, key, target=None):
    label, unit = METRICS[key]
    color = COLORS[key]
    graph = go.Figure()
    common = dict(x=period.dates, y=period.values, name=label,
                  hovertemplate="%{x|%m月%d日}<br>%{y:,.1f} " + unit + "<extra></extra>")
    if key in ("steps", "exercise_min"):
        graph.add_bar(**common, marker_color=color, marker_cornerradius=4)
    else:
        graph.add_scatter(**common, mode="lines+markers", connectgaps=False,
                          line=dict(color=color, width=3), marker_size=6)
    if period.average is not None:
        graph.add_hline(y=period.average, line_dash="dot", line_color="#78849c",
                        annotation_text="本期均值", annotation_position="top left")
    if target is not None:
        graph.add_hline(y=target, line_dash="dash", line_color="#387667",
                        annotation_text="个人目标", annotation_position="bottom right")
    graph.update_layout(height=305, margin=dict(l=4,r=16,t=25,b=6), bargap=.42,
                        font=dict(color="#42516f"), plot_bgcolor="rgba(0,0,0,0)",
                        paper_bgcolor="rgba(0,0,0,0)", showlegend=False,
                        xaxis=dict(type="date",tickformat="%m/%d",nticks=min(8,len(period.dates)),
                                   showgrid=False),
                        yaxis=dict(title=unit, gridcolor="#e1e5ec",rangemode="tozero"))
    return graph
