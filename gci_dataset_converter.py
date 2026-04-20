import os.path
from typing import List

import pandas as pd
from pandas import DataFrame


def convert_dataset(zone: str, region: str) -> None:
    df: DataFrame = pd.read_csv(f'/Users/gisaaa/Downloads/snapshots_2026-02-10_{zone}-2025-hourly.csv')

    df['Datetime (UTC)'] = pd.to_datetime(df['Datetime (UTC)'])

    df['Quartile'] = df['Datetime (UTC)'].dt.month.apply(get_quartile)
    df['Hour'] = df['Datetime (UTC)'].dt.hour
    df['GCI'] = df['Carbon intensity gCO₂eq/kWh (Life cycle)']

    quartile_median: DataFrame = df.groupby(['Quartile', 'Hour'])['GCI'].median().reset_index()
    wide_data_frame: DataFrame = quartile_median.pivot(index='Quartile', columns='Hour', values='GCI')
    wide_data_frame.columns = [f'utc{int(hour):02d}:00' for hour in wide_data_frame.columns]
    wide_data_frame.loc['Yearly'] = wide_data_frame.median()
    wide_data_frame = wide_data_frame.round(2)
    wide_data_frame = wide_data_frame.reset_index()
    wide_data_frame.insert(0, 'region', region)

    gci_dataset: str = 'gci.csv'
    final_df: DataFrame
    if os.path.exists(gci_dataset):
        gci_df: DataFrame = pd.read_csv(gci_dataset)
        gci_df = gci_df[gci_df['region'] != region]
        final_df = pd.concat([gci_df, wide_data_frame], ignore_index=True)
    else:
        final_df = wide_data_frame

    final_df.to_csv(gci_dataset, index=False)


def get_quartile(month: int) -> str:
    return f'Q{(int((month - 1) / 3)) + 1}'


if __name__ == "__main__":
    zones: List[List[str]] = [
        ['CA-ON', 'ca_central_1'],
        ['BR-CS', 'sa_east_1'],
        ['US-CAL-CISO', 'us_west_1'],
        ['AU-NSW', 'ap_southeast_2'],
        ['DE', 'eu_central_1'],
        ['US-MIDA-PJM', 'us_east_2'],
        ['JP-TK', 'ap_northeast_1'],
        ['US-NW-PACW', 'us_west_2'],
        ['US-MIDA-PJM', 'us_east_1'],
        ['IE', 'eu_west_1']
    ]
    for z in zones:
        convert_dataset(*z)
