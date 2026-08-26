import json
from typing import TextIO, Dict, List

import plotly.graph_objects as bg
from plotly.graph_objs import Figure

WIDTH = 650
HEIGHT = 500

LABEL_SIZE = 11
TICK_SIZE = 10
LEGEND_SIZE = 10


def common_layout(fig: Figure) -> None:
    fig.update_layout(
        template="plotly_white",

        width=WIDTH,
        height=HEIGHT,

        margin=dict(l=70, r=30, t=70, b=60),

        font=dict(size=LABEL_SIZE),

        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.25,
            xanchor="center",
            x=0.5,
            font=dict(size=LEGEND_SIZE)
        )
    )

    tick_values: List[int] = list(range(0, 24, 4))
    fig.update_xaxes(
        title="UTC Time",
        title_font=dict(size=LABEL_SIZE),
        tickfont=dict(size=TICK_SIZE),
        tickmode='array',
        tickvals=tick_values,
        ticktext=[f"{h:02d}:00" for h in tick_values],
        dtick=2,
        ticks="outside",
        showline=True,
        linewidth=1,
        mirror=True
    )

    fig.update_yaxes(
        title="Carbon Intensity (gCO2/kWh)",
        ticks="outside",
        title_font=dict(size=LABEL_SIZE),
        tickfont=dict(size=TICK_SIZE),
        showline=True,
        linewidth=1,
        mirror=True
    )


def solar_dip_figure(data: dict) -> None:
    hours: List[int] = list(range(24))

    sd1: str = 'ap_southeast_2'
    sd2: str = 'us_east_1'

    fig: Figure = bg.Figure()

    fig.add_trace(
        bg.Scatter(
            x=hours,
            y=data[sd1]['Yearly'],
            name=f"{sd1}",
            line=dict(color='#2ca02c', width=2)
        )
    )

    fig.add_trace(
        bg.Scatter(
            x=hours,
            y=data[sd2]['Yearly'],
            name=f"{sd2}",
            line=dict(color='#d62728', width=2)
        )
    )

    common_layout(fig)

    fig.write_image("solar_dip.pdf")
    fig.show()


def seasonal_variance_figure(data: dict) -> None:
    hours: List[int] = list(range(24))

    sv1: str = 'ap_northeast_1'
    sv2: str = 'ap_southeast_2'

    fig: Figure = bg.Figure()

    fig.add_trace(
        bg.Scatter(
            x=hours,
            y=data[sv1]['Q2'],
            name=f"{sv1} (Q2)",
            line=dict(color='#1f77b4', width=2)
        )
    )

    fig.add_trace(
        bg.Scatter(
            x=hours,
            y=data[sv1]['Q4'],
            name=f"{sv1} (Q4)",
            line=dict(color='#1f77b4', width=2, dash='dash')
        )
    )

    fig.add_trace(
        bg.Scatter(
            x=hours,
            y=data[sv2]['Q2'],
            name=f"{sv2} (Q2)",
            line=dict(color='#ff7f0e', width=2)
        )
    )

    fig.add_trace(
        bg.Scatter(
            x=hours,
            y=data[sv2]['Q4'],
            name=f"{sv2} (Q4)",
            line=dict(color='#ff7f0e', width=2, dash='dash')
        )
    )

    common_layout(fig)

    fig.write_image("seasonal_variance.pdf")
    fig.show()


def bg_plot() -> None:
    f: TextIO
    with open('gci.json', 'r') as f:
        data: Dict = json.load(f)

    solar_dip_figure(data)
    seasonal_variance_figure(data)


if __name__ == "__main__":
    bg_plot()
