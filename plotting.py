import matplotlib
import pandas as pd
import matplotlib.pyplot as plt
from pandas import DataFrame


def plot() -> None:
    matplotlib.use('MacOSX')
    df: DataFrame = pd.read_csv('logs/log_2026-04-13_12:12:32.csv')
    df = df.sort_values('Relative_Time_S')

    # Compute time deltas (in seconds)
    df['dt'] = df['Relative_Time_S'].diff().fillna(0)

    # Convert power (mW) * time (s) → energy (kWh)
    # Formula: (mW / 1000) * (dt / 3600) / 1000
    df['E_p4_kWh'] = (df['Power_mW_p4'] * df['dt']) / (1000 * 3600 * 1000)
    df['E_p5_kWh'] = (df['Power_mW_p5'] * df['dt']) / (1000 * 3600 * 1000)

    # Carbon intensity (gCO2e per kWh)
    carbon_intensity_p4: int = 567  # Tokyo, ap_northeast_1
    carbon_intensity_p5: int = 158  # Dublin, eu_west_1

    # Lifecycle information
    lifespan_p4: int = 126144000  # 4 years in s
    lifespan_p5: int = 189216000  # 6 years in s
    embodied_p4: int = 1000000  # 1 tonC02eq
    embodied_p5: int = 1800000  # 1,8 tonC02eq

    # Compute operational emissions per interval
    df['CO2_p4'] = df['E_p4_kWh'] * carbon_intensity_p4
    df['CO2_p5'] = df['E_p5_kWh'] * carbon_intensity_p5

    # Cumulative operational emissions over time
    df['CO2_p4_cum'] = df['CO2_p4'].cumsum()
    df['CO2_p5_cum'] = df['CO2_p5'].cumsum()

    # Compute embodied emissions per interval
    df['emb_CO2_p4'] = (df['dt'] / lifespan_p4) * embodied_p4
    df['emb_CO2_p5'] = (df['dt'] / lifespan_p5) * embodied_p5

    # Cumulative embodied emissions over time
    df['emb_CO2_p4_cum'] = df['emb_CO2_p4'].cumsum()
    df['emb_CO2_p5_cum'] = df['emb_CO2_p5'].cumsum()

    # Plot cumulative emissions
    plt.figure()

    #  plt.plot(df['Relative_Time_S'], df['CO2_p4_cum'] + df['emb_CO2_p4_cum'], label='p4')
    #  plt.plot(df['Relative_Time_S'], df['CO2_p5_cum'] + df['emb_CO2_p5_cum'], label='p5')

    plt.stackplot(
        df['Relative_Time_S'],
        df['CO2_p4_cum'] + df['emb_CO2_p4_cum'],  # p4 total
        df['CO2_p5_cum'] + df['emb_CO2_p5_cum'],  # p5 total
        labels=['p4', 'p5'],
        alpha=0.7
    )

    plt.xlabel('relative_time_s')
    plt.ylabel('cumulative gCO2eq')
    plt.legend()

    plt.show()

    # Print totals
    print("Total operational CO2 p4 (g):", df['CO2_p4'].sum())
    print("Total embodied CO2 p4 (g):", df['emb_CO2_p4'].sum())
    print("Total operational CO2 p5 (g):", df['CO2_p5'].sum())
    print("Total embodied CO2 p5 (g):", df['emb_CO2_p5'].sum())


if __name__ == "__main__":
    plot()
