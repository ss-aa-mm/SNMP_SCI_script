import subprocess
import time
import csv
import asyncio
from asyncio import Task

import aiohttp

from datetime import datetime
from typing import List, TextIO, Coroutine, Optional, Dict, Tuple

from aiohttp import ClientResponse, ClientSession

from translation_table import ip_map, endpoint_map, Endpoint, resolve, HttpMethod

# --- CONFIGURATION ---
SWITCH_IP: str = "192.168.1.254"
COMMUNITY: str = "public"
OID_PREFIX: str = "1.3.6.1.4.1.9.6.1.101.108.1.1."
SUFFIXES: List[str] = ["5.1.", "4.1.", "3.1."]  # POWER, CURRENT, VOLTAGE
PORTS: List[str] = ["4", "5"]
O_IDS: List[str] = [OID_PREFIX + s + p for p in PORTS for s in SUFFIXES]
INTERVAL: float = 1.0
OUTPUT_FILE: str = f"logs/log_{datetime.now().strftime('%Y-%m-%d_%H:%M:%S')}.csv"
INPUT_FILE: str = "trace_replay.csv"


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


async def start_logging() -> None:
    start_time: float = time.time()
    print(f"Logging started. Saving to {OUTPUT_FILE}...")

    f: TextIO
    with open(OUTPUT_FILE, mode='w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Wall_Clock", "Relative_Time_S"] +
                        [f"{m}_p{p}" for p in PORTS for m in ["Power_mW", "Current_mA", "Voltage_dV"]])

        try:
            while True:
                current_wall_clock: str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                relative_time: float = time.time() - start_time
                measurements: List[int] = get_snmp_values()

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

                writer.writerow([current_wall_clock, round(relative_time, 3)] + measurements)
                f.flush()
                await asyncio.sleep(INTERVAL)

        except (asyncio.CancelledError, KeyboardInterrupt):
            print("\nLogging stopped.")


async def prepare_request(trace_line: Tuple[float, str, str], session: ClientSession) -> Optional[Coroutine]:
    device: str
    interaction: str
    delay: float
    delay, device, interaction = trace_line
    await asyncio.sleep(delay)
    base_url: str = ip_map.get(device)
    endpoint: Endpoint = endpoint_map.get(interaction)
    if not base_url or not endpoint:
        return
    path: str = resolve(endpoint.location)
    full_url: str = f"http://{base_url}/{path}"
    data: Optional[Dict[str, str]] = resolve(endpoint.form_data)
    print(f"t {delay}: {endpoint.method} invocation at {full_url}")
    resp: ClientResponse
    try:
        if endpoint.method == HttpMethod.POST:
            async with session.post(full_url, data=data) as resp:
                await resp.release()
        else:
            async with session.get(full_url) as resp:
                await resp.release()
    except Exception as ex:
        print(ex)


async def run_trace(sim_trace: List[Tuple[float, str, str]]) -> None:
    async with aiohttp.ClientSession() as session:
        log_task: Task = asyncio.create_task(start_logging())
        await asyncio.sleep(0.01)
        tasks: List[Coroutine] = []
        line: Tuple[float, str, str]
        for line in sim_trace:
            tasks.append(prepare_request(line, session))
        await asyncio.gather(*tasks)
        log_task.cancel()
        print("--- Experiment Completed! ---")
        await log_task


if __name__ == "__main__":
    trace: List[Tuple[float, str, str]] = []
    trace_replay: TextIO
    with open(INPUT_FILE, mode='r', encoding='utf-8') as trace_replay:
        reader = csv.reader(trace_replay)
        next(reader, None)  # Header skip
        for row in reader:
            if not row:
                continue
            timestamp: float = float(row[0]) / 1000
            trace_device: str = row[1].strip()
            trace_interaction: str = row[2].strip()
            trace.append((timestamp, trace_device, trace_interaction))
    asyncio.run(run_trace(trace))
