"""
ble_explore.py: discover and inspect Bluetooth LE devices (Windows/Mac/Linux).

Setup (once):   pip install bleak
Scan:           python ble_explore.py scan
Inspect device: python ble_explore.py inspect <ADDRESS>
Listen:         python ble_explore.py listen <ADDRESS> [seconds]

Run these with the phone app CLOSED (and phone Bluetooth off) so the
device is free to accept a connection from the PC.
"""
import asyncio
import sys

from bleak import BleakClient, BleakScanner


async def scan(seconds: float = 12.0) -> None:
    print(f"Scanning for {seconds:.0f}s ...\n")
    found = await BleakScanner.discover(timeout=seconds, return_adv=True)
    rows = sorted(found.values(), key=lambda p: p[1].rssi, reverse=True)
    for dev, adv in rows:
        name = adv.local_name or dev.name or "(no name)"
        print(f"{dev.address}  rssi={adv.rssi:>4}  {name}")
        if adv.service_uuids:
            print(f"    services: {adv.service_uuids}")
        for cid, data in adv.manufacturer_data.items():
            print(f"    manufacturer 0x{cid:04x}: {data.hex()}")
    print("\nLook for names containing LOOP, CURRENT, HUB, or eFlux.")


async def inspect(address: str) -> None:
    print(f"Connecting to {address} ...")
    async with BleakClient(address, timeout=20.0) as client:
        print(f"Connected: {client.is_connected}\n")
        for svc in client.services:
            print(f"SERVICE {svc.uuid}  ({svc.description})")
            for ch in svc.characteristics:
                props = ",".join(ch.properties)
                line = f"  CHAR {ch.uuid}  [{props}]  handle={ch.handle}"
                if "read" in ch.properties:
                    try:
                        val = await client.read_gatt_char(ch)
                        line += f"  value={val.hex()}"
                    except Exception as exc:
                        line += f"  (read failed: {exc})"
                print(line)


async def listen(address: str, seconds: float = 30.0) -> None:
    def handler(char, data: bytearray) -> None:
        print(f"NOTIFY {char.uuid}: {data.hex()}")

    async with BleakClient(address, timeout=20.0) as client:
        for svc in client.services:
            for ch in svc.characteristics:
                if "notify" in ch.properties or "indicate" in ch.properties:
                    try:
                        await client.start_notify(ch, handler)
                        print(f"Subscribed to {ch.uuid}")
                    except Exception as exc:
                        print(f"Could not subscribe to {ch.uuid}: {exc}")
        print(f"Listening for {seconds:.0f}s ...")
        await asyncio.sleep(seconds)


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "scan":
        asyncio.run(scan())
    elif cmd == "inspect" and len(sys.argv) > 2:
        asyncio.run(inspect(sys.argv[2]))
    elif cmd == "listen" and len(sys.argv) > 2:
        secs = float(sys.argv[3]) if len(sys.argv) > 3 else 30.0
        asyncio.run(listen(sys.argv[2], secs))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
