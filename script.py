import subprocess
import csv
import asyncio
import time
from asyncio import Task, Event, Lock

import aiohttp

from datetime import datetime
from pathlib import Path
from typing import List, TextIO, Coroutine, Optional, Dict, Tuple, Any

from aiohttp import ClientResponse, ClientSession

from insights_new import produce_insights
from nodes import availableNodes, GCILookup, Node, calculate_sci_static
from translation_table import endpoint_map, Endpoint, resolve, HttpMethod, Architecture

# --- CONFIGURATION ---
enabledNodes: List[Node] = [n for n in availableNodes if n.enabled]
SWITCH_IP: str = "192.168.1.254"
COMMUNITY: str = "public"
OID_PREFIX: str = "1.3.6.1.4.1.9.6.1.101.108.1.1."
POWER_SUFFIX: str = "5.1."
# SUFFIXES: List[str] = ["5.1.", "4.1.", "3.1."]  # POWER, CURRENT, VOLTAGE
O_IDS: List[str] = [OID_PREFIX + POWER_SUFFIX + p for p in [dev.port for dev in enabledNodes]]
INTERVAL: float = 1.0
INPUT_FILE: str = "traces/MS_MOCK2.csv"
MODEL_NAME: str = Path(INPUT_FILE).stem
ARCHITECTURE: Architecture = Architecture.MS if MODEL_NAME.startswith("MS") else Architecture.MVC
EXP_START_TIME: str = datetime.now().strftime('%Y-%m-%d_%H:%M:%S')
OUTPUT_FILE: str = f"logs/log_devices_{MODEL_NAME}_{EXP_START_TIME}.csv"
OUTPUT_INTERACTIONS_FILE: str = f"logs/log_interactions_{MODEL_NAME}_{EXP_START_TIME}.csv"
GCI: GCILookup = GCILookup("gci.csv")
MAX_DURATION: Optional[int] = 120
latest_power: Dict[str, int] = {}
interactions_lock: Lock = Lock()


def get_snmp_values() -> List[int]:
    try:
        cmd: List[str] = ["snmp" + "get", "-v", "2c", "-c", COMMUNITY, SWITCH_IP] + O_IDS
        result: str = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=2.0).decode("utf-8")
        out: List[str] = []

        line: str
        for line in result.strip().split('\n'):
            out.append(line.strip().split()[-1])
        return [int(v) for v in out]
    except Exception as e:
        print(f"Error fetching SNMP: {e}")
        return [-1 for _ in range(len(O_IDS))]


async def start_logging(started: Event) -> None:
    started.set()
    start_time: datetime = datetime.now()
    print(f"Logging started. Saving to {OUTPUT_FILE}...")

    f: TextIO
    with open(OUTPUT_FILE, mode='w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Wall_Clock", "Relative_Time_S"] +
                        [f"{m}_{d}"
                         for m in ["Power_mW", "Interval_Operational_Carbon", "Interval_Embodied_Carbon"]
                         for d in [dev.name for dev in enabledNodes]
                         ])

        try:
            last_time: datetime = start_time

            while True:
                measurements: List[int] = await asyncio.to_thread(get_snmp_values)
                current_wall_clock: datetime = datetime.now()
                relative_time: float = (current_wall_clock - start_time).total_seconds()
                interval: float = (current_wall_clock - last_time).total_seconds()

                sci_list: List[Tuple[float, float]] = []
                for ix, dev in enumerate(enabledNodes):
                    sci_list.append(dev.calculate_sci(measurements[ix], interval, current_wall_clock, GCI))
                    latest_power[dev.name] = measurements[ix]

                sci_values: List[float] = [sci[0] for sci in sci_list] + [sci[1] for sci in sci_list]

                '''
                if -1 not in measurements:
                    for i in range(0, len(measurements), 3):
                        p_data: List[int] = measurements[i:i + 3]
                        port_id: str = PORTS[i // 3]
                        print(f"| Time {relative_time:>4.2f} s | Port {port_id} | Power: {p_data[0]:>4} mW |"
                              f" Current: {p_data[1]:>3} mA | Volts: {p_data[2] / 1000:>4} V |")
                else:
                    print("Warning: SNMP Timeout - Skipping row.")
                '''

                writer.writerow([current_wall_clock.strftime("%Y-%m-%d %H:%M:%S"), round(relative_time, 3)] +
                                measurements + sci_values)
                f.flush()
                last_time = current_wall_clock
                await asyncio.sleep(INTERVAL)

        except (asyncio.CancelledError, KeyboardInterrupt):
            print("\nLogging stopped.")


async def prepare_request(trace_line: Tuple[float, str, str, str], session: ClientSession,
                          csv_writer: csv.writer, file_obj: TextIO) -> Tuple[str, str, float, float]:
    device: str
    interaction: str
    tier: str
    delay: float
    delay, device, interaction, tier = trace_line
    await asyncio.sleep(delay)
    execution_node: Node = next(d for d in enabledNodes if d.name == device)
    base_url: str = execution_node.address
    endpoint: Endpoint = endpoint_map.get(ARCHITECTURE).get(interaction)
    if not base_url or not endpoint:
        print("WARNING: Unknown url or endpoint!!")
        return "", "", 0, 0
    path: str = resolve(endpoint.location, ARCHITECTURE)
    full_url: str = f"http://{base_url}:{endpoint.port}/{path}"
    data: Optional[Dict[str, str]] = resolve(endpoint.form_data, ARCHITECTURE)
    print(f"t {delay}: {endpoint.method} invocation at {full_url}")
    resp: ClientResponse
    try:
        req_start: float = time.time()
        start_wall_clock: str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if endpoint.method == HttpMethod.POST:
            if ARCHITECTURE == Architecture.MVC:
                async with session.post(full_url, data=data) as resp:
                    await resp.release()
            else:
                async with session.post(full_url, json=data) as resp:
                    await resp.release()
        else:
            async with session.get(full_url) as resp:
                await resp.release()
        elapsed: float = time.time() - req_start
        sci: Tuple[float, float] = calculate_sci_static(
            execution_node,
            1 / execution_node.max_threads,
            latest_power.get(execution_node.name),
            elapsed,
            datetime.now(),
            GCI
        )
        total_sci: float = sci[0] + sci[1]

        async with interactions_lock:
            csv_writer.writerow([
                start_wall_clock,
                interaction,
                tier,
                execution_node.name,
                f"{elapsed:.4f}",
                f"{sci[0]:.6f}",
                f"{sci[1]:.6f}",
                f"{total_sci:.6f}",
            ])
            file_obj.flush()

        return interaction, tier, elapsed, total_sci

    except Exception as ex:
        print(ex)
        return "", "", 0, 0


async def run_trace(sim_trace: List[Tuple[float, str, str, str]]) -> None:
    async with aiohttp.ClientSession() as session:
        started: Event = asyncio.Event()

        log_task: Task = asyncio.create_task(start_logging(started))
        await started.wait()

        with open(OUTPUT_INTERACTIONS_FILE, mode="w", newline="", encoding="utf-8") as f_int:
            int_writer: csv.writer = csv.writer(f_int)
            int_writer.writerow([
                "Wall_Clock",
                "Interaction",
                "Tier",
                "Node",
                "Response_Time",
                "Operational_Carbon",
                "Embodied_Carbon",
                "Total_SCI"
            ])
            f_int.flush()
            tasks: List[Coroutine[Any, Any, Tuple[str, str, float, float]]] = []
            line: Tuple[float, str, str, str]
            for line in sim_trace:
                tasks.append(prepare_request(line, session, int_writer, f_int))
            await asyncio.gather(*tasks)

        log_task.cancel()

        print("--- Experiment Completed! ---")
        produce_insights(MODEL_NAME, EXP_START_TIME)

        try:
            await log_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    initial_measurements: List[int] = get_snmp_values()  # To populate the power values and warm-up SNMP
    for i, dev in enumerate(enabledNodes):
        latest_power[dev.name] = initial_measurements[i]
    trace: List[Tuple[float, str, str, str]] = []
    trace_replay: TextIO
    with open(INPUT_FILE, mode='r', encoding='utf-8') as trace_replay:
        reader = csv.reader(trace_replay)
        next(reader, None)  # Header skip
        for row in reader:
            if not row:
                continue
            timestamp: float = float(row[0])
            if MAX_DURATION and timestamp >= MAX_DURATION:
                break
            trace_device: str = row[1].strip()
            trace_interaction: str = row[2].strip()
            trace_tier: str = row[3].strip()
            trace.append((timestamp, trace_device, trace_interaction, trace_tier))
    asyncio.run(run_trace(trace))
