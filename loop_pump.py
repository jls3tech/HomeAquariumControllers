"""
loop_pump.py: control Current USA LOOP DC flow pumps (eFlux 6009/6010/6011)
from a PC over Bluetooth LE.

UNOFFICIAL. Not affiliated with or endorsed by Current USA. Use at your own risk.
Tested only on an eFlux Loop 6010 behind a LOOP controller. See docs/PROTOCOL.md.

Setup (once):  pip install bleak
Find your controller:  python loop_pump.py scan
Tell the tools its address (any one of these):
  --address XX:XX:XX:XX:XX:XX
  environment variable LOOP_ADDRESS
  a file named loop_config.json next to this script:  {"address": "XX:XX:XX:XX:XX:XX"}

Usage (close the phone app first, and turn the phone's Bluetooth off):
  python loop_pump.py flow 1 60          pump 1 to 60 percent (turns it on)
  python loop_pump.py off 1
  python loop_pump.py on 1
  python loop_pump.py feed 1 on          feed flag (inferred, unconfirmed, see docs/PROTOCOL.md)
  python loop_pump.py shell              type commands, e.g. "1 flow 60"
  python loop_pump.py listen 60          print what the hub sends for 60 seconds
Add --dry-run to print the bytes WITHOUT connecting.
By default the controller is released after every command. Add --stay-connected to keep the link open.
"""
import argparse
import asyncio
import json
import os
import sys

SVC = "00001000-0000-1000-8000-00805f9b34fb"
WRITE_CHAR = "00001001-0000-1000-8000-00805f9b34fb"   # write without response
NOTIFY_CHAR = "00001002-0000-1000-8000-00805f9b34fb"  # notifications from hub

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "loop_state.json")
CONFIG_FILE = os.path.join(HERE, "loop_config.json")


def resolve_address(cli_value=None, dry_run: bool = False) -> str:
    """Controller address: --address, then LOOP_ADDRESS, then loop_config.json."""
    if cli_value:
        return cli_value
    if os.environ.get("LOOP_ADDRESS"):
        return os.environ["LOOP_ADDRESS"]
    try:
        with open(CONFIG_FILE) as fh:
            value = json.load(fh).get("address")
        if value:
            return value
    except (OSError, ValueError):
        pass
    if dry_run:
        return "00:00:00:00:00:00"
    raise SystemExit(
        "No controller address set. Run 'python loop_pump.py scan' to find the device named LOOP, "
        "then pass --address, set LOOP_ADDRESS, or create loop_config.json containing "
        '{"address": "XX:XX:XX:XX:XX:XX"}.'
    )
DEFAULT_PUMP_STATE = {"on": True, "flow": 60, "feed": False}  # 60 percent is the app's own default


def build_pump_packet(pump: int, on: bool, flow_pct: int, feed: bool) -> bytes:
    """8-byte live command the app sends for a DC flow pump.

    S F <pump '1'|'2'> <'O' on | 'F' off> <'F' feed flag on | 'N' off> <flow/10> E N
    """
    if pump not in (1, 2):
        raise ValueError("pump must be 1 or 2")
    level = round(flow_pct / 10)
    if not 3 <= level <= 10:
        raise ValueError("flow must be 30 to 100 percent (steps of 10)")
    return bytes([
        0x53, 0x46,
        0x30 + pump,
        0x4F if on else 0x46,
        0x46 if feed else 0x4E,
        level,
        0x45, 0x4E,
    ])


def load_state() -> dict:
    try:
        with open(STATE_FILE) as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    return {str(p): {**DEFAULT_PUMP_STATE, **data.get(str(p), {})} for p in (1, 2)}


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w") as fh:
        json.dump(state, fh, indent=2)


def describe_notify(data: bytes) -> str:
    text = data.hex(" ")
    if data[:2] == b"RO" and len(data) > 2:
        kind = chr(data[2])
        note = {"D": "hub asks the app for DC pump config",
                "A": "hub asks for light config (A)",
                "B": "hub asks for light config (B)",
                "C": "hub asks for pump config (C)"}.get(kind, "request " + kind)
        return f"{text}   <- {note}"
    if data[:2] == b"RF" and len(data) > 3:
        return f"{text}   <- temperature {data[2] + data[3] * 0.1:.1f}"
    return text


class LoopHub:
    def __init__(self, address: str, dry_run: bool = False, on_message=None, on_status=None,
                 auto_disconnect=None):
        self.address = address
        self.dry_run = dry_run
        self.auto_disconnect = auto_disconnect  # seconds to wait after each command, then drop the link
        self.on_message = on_message  # callable(data: bytes, text: str)
        self.on_status = on_status    # callable(text: str)
        self.client = None
        self.state = load_state()

    @property
    def connected(self) -> bool:
        return self.dry_run or (self.client is not None and self.client.is_connected)

    def _status(self, text: str) -> None:
        if self.on_status:
            self.on_status(text)
        else:
            print(text)

    async def connect(self) -> None:
        if self.dry_run or self.connected:
            return
        from bleak import BleakClient, BleakScanner
        last = None
        for attempt in range(1, 4):
            try:
                self._status(f"Connecting to {self.address} (attempt {attempt} of 3) ...")
                dev = await BleakScanner.find_device_by_address(self.address, timeout=10.0)
                target = dev if dev is not None else self.address  # fall back to direct connect
                client = BleakClient(target, timeout=20.0, disconnected_callback=self._on_disconnect)
                await client.connect()
                await client.start_notify(NOTIFY_CHAR, self._on_notify)
                self.client = client
                self._status("Connected.")
                return
            except Exception as exc:
                last = exc
                self._status(f"Attempt {attempt} failed: {type(exc).__name__}: {exc}")
                await asyncio.sleep(2.0)
        raise ConnectionError(
            f"Could not connect after 3 attempts ({type(last).__name__}: {last}). "
            "Close the phone app, turn phone Bluetooth off, wait 15 seconds, then try again."
        )

    async def close(self) -> None:
        client, self.client = self.client, None
        if client is not None and client.is_connected:
            try:
                await client.stop_notify(NOTIFY_CHAR)
            except Exception:
                pass
            try:
                await client.disconnect()
            except Exception as exc:
                self._status(f"Disconnect problem: {type(exc).__name__}: {exc}")
            await asyncio.sleep(1.0)  # give the controller time to start advertising again

    async def __aenter__(self):
        try:
            await self.connect()
        except ConnectionError as exc:
            print("ERROR:", exc)
            raise SystemExit(1)
        return self

    async def __aexit__(self, *exc):
        await self.close()

    def _on_disconnect(self, _client) -> None:
        self._status("Disconnected.")

    def _on_notify(self, _char, data: bytearray) -> None:
        raw = bytes(data)
        text = describe_notify(raw)
        if self.on_message:
            self.on_message(raw, text)
        else:
            print("hub:", text)

    async def send(self, packet: bytes) -> None:
        print("send:", packet.hex(" "))
        if not self.dry_run:
            await self.connect()
            await self.client.write_gatt_char(WRITE_CHAR, packet, response=False)

    async def apply(self, pump: int, **changes) -> None:
        cur = self.state[str(pump)]
        cur.update(changes)
        await self.send(build_pump_packet(pump, cur["on"], cur["flow"], cur["feed"]))
        if not self.dry_run:
            save_state(self.state)
            if self.auto_disconnect is not None:
                await asyncio.sleep(self.auto_disconnect)  # let the write finish and replies arrive
                await self.close()
                self._status("Command sent. Controller released.")


async def run_command(hub: LoopHub, words: list) -> bool:
    """Run one command. Returns False when the user asked to quit."""
    cmd = words[0].lower()
    if cmd in ("quit", "exit", "q"):
        return False
    if cmd == "show":
        print(json.dumps(hub.state, indent=2))
        return True
    pump = int(words[1])
    if cmd == "on":
        await hub.apply(pump, on=True)
    elif cmd == "off":
        await hub.apply(pump, on=False)
    elif cmd == "flow":
        await hub.apply(pump, on=True, flow=int(words[2]))
    elif cmd == "feed":
        await hub.apply(pump, feed=words[2].lower() in ("on", "1", "true", "yes"))
    else:
        print("Unknown command:", cmd)
    return True


async def shell(hub: LoopHub) -> None:
    print("Commands:  1 on | 1 off | 1 flow 60 | 1 feed on | 1 feed off | show | quit")
    print("(pump number first in this mode, e.g. '1 flow 60')")
    while True:
        line = (await asyncio.to_thread(input, "loop> ")).split()
        if not line:
            continue
        if line[0].isdigit() and len(line) > 1:
            line = [line[1], line[0]] + line[2:]
        try:
            if not await run_command(hub, line):
                return
        except (ValueError, IndexError) as exc:
            print("Error:", exc)


async def scan() -> None:
    from bleak import BleakScanner
    print("Scanning 12s ...")
    found = await BleakScanner.discover(timeout=12.0, return_adv=True)
    for dev, adv in sorted(found.values(), key=lambda p: p[1].rssi, reverse=True):
        name = adv.local_name or dev.name or "(no name)"
        mark = "  <== LOOP?" if "LOOP" in name.upper() else ""
        print(f"{dev.address}  rssi={adv.rssi:>4}  {name}{mark}")
    print("\nUse the address of the device named LOOP (see the docstring for how to save it).")


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--address", default=None, help="controller Bluetooth address")
    ap.add_argument("--dry-run", action="store_true", help="print packets without connecting")
    ap.add_argument("--stay-connected", action="store_true",
                    help="shell mode: keep the link open between commands (default: release after each)")
    ap.add_argument("command", help="scan | on | off | flow | feed | shell | listen | show")
    ap.add_argument("args", nargs="*")
    ns = ap.parse_args()

    if ns.command == "scan":
        await scan()
        return
    release = None if ns.stay_connected else 1.5
    async with LoopHub(resolve_address(ns.address, ns.dry_run), ns.dry_run, auto_disconnect=release) as hub:
        if ns.command == "shell":
            await shell(hub)
        elif ns.command == "listen":
            secs = float(ns.args[0]) if ns.args else 30.0
            print(f"Listening {secs:.0f}s ...")
            await asyncio.sleep(secs)
        else:
            await run_command(hub, [ns.command] + ns.args)
            if not ns.dry_run and hub.connected:
                await asyncio.sleep(1.0)  # let the write finish before disconnecting


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        print("ERROR (full details below):")
        traceback.print_exc(file=sys.stdout)
        raise SystemExit(1)
