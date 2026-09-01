import json
from typing import List

import pandas as pd
import numpy as np
from pandas import DataFrame


def process_experiment_logs(
        df_interactions: pd.DataFrame,
        df_devices: pd.DataFrame,
        output: str
):
    # ---------------------------------------------------------
    # 1. TOTAL SCI & ATTRIBUTION OVERHEAD
    # ---------------------------------------------------------
    duration_s = df_devices["Relative_Time_S"].iloc[-1] - df_devices["Relative_Time_S"].iloc[0]
    dev_names = [
        c.replace("Interval_Operational_Carbon_", "")
        for c in df_devices.columns if c.startswith("Interval_Operational_Carbon_")
    ]

    total_device_sci = sum(
        df_devices[f"Interval_Operational_Carbon_{dev}"].sum() +
        df_devices[f"Interval_Embodied_Carbon_{dev}"].sum()
        for dev in dev_names
    )

    total_attributed_sci = df_interactions['Total_SCI'].sum()
    unattributed_sci = total_device_sci - total_attributed_sci
    attribution_efficiency_pct = (total_attributed_sci / total_device_sci * 100) if total_device_sci > 0 else 0.0

    global_summary = {
        "duration_seconds": float(duration_s),
        "total_device_sci": float(total_device_sci),
        "total_attributed_sci": float(total_attributed_sci),
        "unattributed_leakage_sci": float(unattributed_sci),
        "attribution_efficiency_pct": float(attribution_efficiency_pct),
        "total_interactions": int(len(df_interactions))
    }

    # ---------------------------------------------------------
    # 2. TIER COMPARISON & SLA METRICS
    # ---------------------------------------------------------
    tier_summary = df_interactions.groupby('Tier', as_index=False).agg(
        call_count=('Total_SCI', 'count'),
        total_sci=('Total_SCI', 'sum'),
        mean_resp_s=('Response_Time', 'mean'),
        p95_resp_s=('Response_Time', lambda x: x.quantile(0.95)),
        mean_sci_per_req=('Total_SCI', 'mean'),
        p95_sci_per_req=('Total_SCI', lambda x: x.quantile(0.95))
    )

    tier_summary['pct_attributed_sci'] = (
                tier_summary['total_sci'] / total_attributed_sci * 100) if total_attributed_sci > 0 else 0.0
    tier_summary['sci_rate_gco2_per_s'] = np.where(
        tier_summary['mean_resp_s'] > 0,
        tier_summary['mean_sci_per_req'] / tier_summary['mean_resp_s'],
        0.0
    )
    tier_summary['tail_latency_ratio'] = np.where(
        tier_summary['mean_resp_s'] > 0,
        tier_summary['p95_resp_s'] / tier_summary['mean_resp_s'],
        0.0
    )

    # ---------------------------------------------------------
    # 3. INTERACTION LEVEL BREAKDOWN
    # ---------------------------------------------------------
    df_int = df_interactions.copy()
    df_int['key'] = df_int['Interaction'] + '|' + df_int['Tier']
    total_calls = len(df_int)

    int_summary = df_int.groupby(['key', 'Interaction', 'Tier'], as_index=False).agg(
        call_count=('Total_SCI', 'count'),
        total_sci=('Total_SCI', 'sum'),
        mean_sci=('Total_SCI', 'mean'),
        p95_sci=('Total_SCI', lambda x: x.quantile(0.95)),
        mean_resp_s=('Response_Time', 'mean'),
        p95_resp_s=('Response_Time', lambda x: x.quantile(0.95)),
        total_resp_s=('Response_Time', 'sum')
    )

    int_summary['pct_all_calls'] = (int_summary['call_count'] / total_calls) * 100
    int_summary['sci_rate_gco2_per_s'] = np.where(
        int_summary['total_resp_s'] > 0,
        int_summary['total_sci'] / int_summary['total_resp_s'],
        0.0
    )

    # ---------------------------------------------------------
    # 4. DEVICE LEVEL METRICS
    # ---------------------------------------------------------
    dev_rows = []
    for dev in dev_names:
        op = df_devices[f"Interval_Operational_Carbon_{dev}"].sum()
        emb = df_devices[f"Interval_Embodied_Carbon_{dev}"].sum()
        sci = op + emb
        power = df_devices[f"Power_mW_{dev}"]

        dev_rows.append({
            "device": dev,
            "total_sci": sci,
            "pct_global_sci": (sci / total_device_sci * 100) if total_device_sci > 0 else 0.0,
            "oe_ratio": (op / emb) if emb > 0 else np.nan,
            "mean_power_mw": power.mean(),
            "power_delta_mw": power.max() - power.min(),
            "std_interval_sci": (
                    df_devices[f"Interval_Operational_Carbon_{dev}"] +
                    df_devices[f"Interval_Embodied_Carbon_{dev}"]
            ).std()
        })
    df_dev = pd.DataFrame(dev_rows)

    # ---------------------------------------------------------
    # 5. SAVE ARTIFACT FOR FUTURE PLOTTING
    # ---------------------------------------------------------
    export_payload = {
        "global": global_summary,
        "devices": df_dev.to_dict(orient="records"),
        "tiers": tier_summary.to_dict(orient="records"),
        "interactions": int_summary.drop(columns=["total_resp_s"]).to_dict(orient="records")
    }

    with open(output, "w", encoding="utf-8") as f:
        json.dump(export_payload, f, indent=2)

    # ---------------------------------------------------------
    # 6. CONSOLE OUTPUT
    # ---------------------------------------------------------
    print(f"=== EXPERIMENT OVERVIEW [Duration: {duration_s:.1f}s] ===")
    print(f"Total Device SCI       : {total_device_sci:.6f} gCO2eq")
    print(f"Attributed Request SCI : {total_attributed_sci:.6f} gCO2eq")
    print(f"Unattributed Leakage   : {unattributed_sci:.6f} gCO2eq")
    print(f"Attribution Efficiency : {attribution_efficiency_pct:.2f}%\n")

    print("### Tier SLA & Impact Comparison")
    print(tier_summary[[
        "Tier", "call_count", "mean_resp_s", "p95_resp_s",
        "mean_sci_per_req", "p95_sci_per_req", "sci_rate_gco2_per_s", "pct_attributed_sci"
    ]].to_markdown(index=False, floatfmt=".6f"))

    print("\n### Device Performance Breakdown")
    print(df_dev.to_markdown(index=False, floatfmt=".4f"))

    print("\n### Interactions Performance Breakdown")
    all_int = int_summary.sort_values(by="total_sci", ascending=False)
    print(all_int[[
        "key", "call_count", "total_sci", "pct_all_calls", "mean_resp_s",
        "p95_resp_s", "mean_sci", "p95_sci", "sci_rate_gco2_per_s"
    ]].to_markdown(index=False, floatfmt=".6f"))

    print(f"\n[Artifact Exported] JSON payload written to {output}")


def produce_insights(model_name: str, exp_time: str):
    log_paths: List[str] = []
    out_file: str = f"summaries/{model_name}_{exp_time}.json"
    ref_unit: str
    for ref_unit in ["devices", "interactions"]:
        log_paths.append(f"logs/log_{ref_unit}_{model_name}_{exp_time}.csv")
    df_devs: DataFrame = pd.read_csv(log_paths[0])
    df_ints: DataFrame = pd.read_csv(log_paths[1])
    process_experiment_logs(df_ints, df_devs, out_file)


if __name__ == "__main__":
    MODEL: str = "MVC3"
    TS: str = "2026-08-23_09:05:05"
    produce_insights(MODEL, TS)

