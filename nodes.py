from datetime import datetime
from typing import NamedTuple, List, Dict, Tuple

import pandas as pd
from pandas import DataFrame
from strenum import StrEnum


class Region(StrEnum):
    EU_WEST_1 = "eu_west_1"
    AP_NORTHEAST_1 = "ap_northeast_1"
    US_WEST_1 = "us_west_1"


class GCILookup:
    _gci: Dict[Tuple[str, int], float]

    def __init__(self, csv_path: str) -> None:
        df: DataFrame = pd.read_csv(csv_path)
        df = df[df["Quartile"] == "Yearly"]

        self._gci = {}

        for _, row in df.iterrows():
            region: str = row["region"]

            for hour in range(24):
                self._gci[(region, hour)] = row[f"utc{hour:02d}:00"]

    def get(self, region: Region, utc_time: datetime) -> float:
        key: Tuple[str, int] = (region.value, utc_time.hour)

        try:
            return self._gci[key]
        except KeyError:
            raise ValueError("Missing GCI")


class Node(NamedTuple):
    name: str
    address: str
    port: str
    expected_lifespan: float
    lca_carbon: float
    region: Region
    max_threads: int
    enabled: bool

    def calculate_sci(self, power_mw: float, delta_time_s: float, utc_time: datetime, gci: GCILookup) -> (float, float):
        return calculate_sci_static(self, 1.0, power_mw, delta_time_s, utc_time, gci)


def calculate_sci_static(node: Node, resource_share: float, power_mw: float, delta_time_s: float, utc_time: datetime, gci: GCILookup) -> (float, float):
    grid_carbon_intensity: float = gci.get(node.region, utc_time)
    energy_kwh: float = power_mw * delta_time_s * resource_share / 3_600_000_000

    operational_carbon: float = energy_kwh * grid_carbon_intensity
    embodied_carbon: float = node.lca_carbon * resource_share * delta_time_s / node.expected_lifespan

    return operational_carbon, embodied_carbon


availableNodes: List[Node] = [
    Node("LowEndEdgeNode", "192.168.1.52:8080", "5", 2.208e+8, 11200, Region.US_WEST_1, 3, True),
    Node("BaselineEdgeNode", "192.168.1.50:8080", "4", 1.893e+8, 11200, Region.AP_NORTHEAST_1, 4, True),
    Node("PerformanceEdgeNode", "192.168.1.51:8080", "3", 1.577e+8, 11200, Region.EU_WEST_1, 4, True)
]