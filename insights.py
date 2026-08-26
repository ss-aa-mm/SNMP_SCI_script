from typing import List

import pandas as pd
from pandas import DataFrame

from nodes import availableNodes

MODEL: str = "MVC3"
TS: str = "2026-08-26_10:05:23"
LOG_PATHS: List[str] = []
ref_unit: str
for ref_unit in ["devices", "interactions"]:
    LOG_PATHS.append(f"logs/log_{ref_unit}_{MODEL}_{TS}.csv")

if __name__ == "__main__":
    df_devices: DataFrame = pd.read_csv(LOG_PATHS[0])
    duration: float = df_devices["Relative_Time_S"].iloc[-1]
    total_sci_dev: float = 0
    for dev in availableNodes:
        operational: float = df_devices["Interval_Operational_Carbon_" + dev.name].sum()
        embodied: float = df_devices["Interval_Embodied_Carbon_" + dev.name].sum()
        sci: float = operational + embodied
        print(f"{dev.name}: Total SCI: {round(sci, 3)} gCO2eq ({round((sci*3600) / duration, 3)} gCO2eq per hour)")
        total_sci_dev += sci
    print(f"SYSTEM OVERALL: Total SCI: {round(total_sci_dev, 3)} gCO2eq "
          f"({round((total_sci_dev*3600) / duration, 3)} gCO2eq per hour)")

    df_interactions: DataFrame = pd.read_csv(LOG_PATHS[1])
    total_calls: int = len(df_interactions)
    tier_counts: int = df_interactions.groupby('Tier')['Interaction'].transform('count')
    interaction_counts: int = df_interactions.groupby('Interaction')['Tier'].transform('count')

    df_temp: DataFrame = df_interactions.copy()
    df_temp['key'] = df_temp['Interaction'] + '|' + df_temp['Tier']
    df_temp['pct_all'] = 100 / total_calls
    df_temp['pct_tier'] = 100 / tier_counts
    df_temp['pct_inter'] = 100 / interaction_counts

    res: DataFrame = df_temp.groupby('key', as_index=False).agg(
        total_sci=('Total_SCI', 'sum'),
        avg_sci_per_req=('Total_SCI', 'mean'),
        avg_response_ms=('Response_Time', 'mean'),
        call_count=('Total_SCI', 'count'),
        pct_of_all_interactions=('pct_all', 'sum'),
        pct_of_tier=('pct_tier', 'sum'),
        pct_of_interaction=('pct_inter', 'sum')
    )

    for col in ['pct_of_all_interactions', 'pct_of_tier', 'pct_of_interaction']:
        res[col] = res[col].map('{:.1f}%'.format)

    total_sci_int: float = df_interactions['Total_SCI'].sum()

    df_summary: DataFrame = pd.DataFrame([{
        'total_sci': total_sci_int,
        'total_sci_per_hour': round((total_sci_int*3600) / duration, 3)
    }])

    print("Interactions")
    print(res.to_string(index=False))

    print("\nInteractions Summary")
    print(df_summary.to_string(index=False))
