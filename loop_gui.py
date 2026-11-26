"""
loop_gui.py: small control window for Current USA LOOP DC flow pumps.
UNOFFICIAL. Not affiliated with Current USA. Use at your own risk.
Address setup is the same as loop_pump.py (--address, LOOP_ADDRESS, or loop_config.json).

Run:   python loop_gui.py            (one pump)
       python loop_gui.py --pumps 2  (two pumps)
       python loop_gui.py --dry-run  (no Bluetooth, just shows the window)
       python loop_gui.py --stay-connected  (default is to release the controller after each action)
Close the phone app and turn the phone's Bluetooth off first.
Needs: pip install bleak   (tkinter ships with the standard Windows Python)
"""
import argparse
import asyncio
import queue
import threading
import tkinter as tk
from tkinter import ttk

import loop_pump as lp


class App:
    def __init__(self, root: tk.Tk, address: str, pumps: int, dry_run: bool, stay_connected: bool = False):
        self.root = root
        self.q: "queue.Queue" = queue.Queue()
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.lock = asyncio.Lock()
        self.hub = lp.LoopHub(
            address, dry_run,
            on_message=lambda data, text: self.q.put(("msg", data, text)),
            on_status=lambda text: self.q.put(("status", text)),
            auto_disconnect=None if stay_connected else 1.5,
        )
        self.vars = {}

        root.title("LOOP Pump Control")
        root.resizable(False, False)
        outer = ttk.Frame(root, padding=14)
        outer.grid()

        self.status = tk.StringVar(value="Starting ...")
        self.temp = tk.StringVar(value="Temp: waiting for reading")
        ttk.Label(outer, textvariable=self.status).grid(row=0, column=0, columnspan=pumps, sticky="w")
        ttk.Label(outer, textvariable=self.temp).grid(row=1, column=0, columnspan=pumps, sticky="w", pady=(0, 8))

        for i in range(pumps):
            self._build_pump(outer, i + 1, column=i)

        ttk.Button(outer, text="Refresh temp / reconnect", command=self.reconnect).grid(
            row=3, column=0, columnspan=pumps, pady=(10, 0))
        ttk.Label(outer, text="Shows the last values sent from this PC.\n"
                              "Changes made in the phone app are not detected.",
                  foreground="#666").grid(row=4, column=0, columnspan=pumps, pady=(8, 0))

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(200, self.poll)
        self.reconnect()

    def _build_pump(self, parent, pump: int, column: int) -> None:
        st = self.hub.state[str(pump)]
        v = {
            "on": tk.BooleanVar(value=st["on"]),
            "feed": tk.BooleanVar(value=st["feed"]),
        }
        self.vars[pump] = v
        box = ttk.LabelFrame(parent, text=f"DC Pump {pump}", padding=10)
        box.grid(row=2, column=column, padx=6, sticky="n")

        power = ttk.Checkbutton(box, text="Power", variable=v["on"],
                                command=lambda: self.submit(pump, on=v["on"].get()))
        power.grid(row=0, column=0, sticky="w")

        ttk.Label(box, text="Flow %").grid(row=1, column=0, sticky="w", pady=(8, 0))
        scale = tk.Scale(box, from_=30, to=100, resolution=10, orient="horizontal", length=220)
        scale.set(st["flow"])
        scale.grid(row=2, column=0)
        send_flow = lambda _e=None: self.submit(pump, flow=int(scale.get()))
        scale.bind("<ButtonRelease-1>", send_flow)
        scale.bind("<KeyRelease>", send_flow)

        ttk.Checkbutton(box, text="Feed mode (unconfirmed)", variable=v["feed"],
                        command=lambda: self.submit(pump, feed=v["feed"].get())).grid(
            row=3, column=0, sticky="w", pady=(8, 0))

    # ---- worker loop plumbing -------------------------------------------------
    def reconnect(self) -> None:
        asyncio.run_coroutine_threadsafe(self._connect(), self.loop)

    async def _connect(self) -> None:
        async with self.lock:
            try:
                await self.hub.connect()
                if self.hub.auto_disconnect is not None:
                    await asyncio.sleep(3.0)  # collect the temperature reading, then release
                    await self.hub.close()
                    self.q.put(("status", "Idle. Connects when you change something."))
            except Exception as exc:
                self.q.put(("status", f"Not connected: {exc}"))

    def submit(self, pump: int, **changes) -> None:
        asyncio.run_coroutine_threadsafe(self._apply(pump, changes), self.loop)

    async def _apply(self, pump: int, changes: dict) -> None:
        async with self.lock:
            try:
                await self.hub.apply(pump, **changes)
                self.q.put(("status", f"Sent pump {pump}: {changes}"))
            except Exception as exc:
                self.q.put(("status", f"Send failed: {exc}"))

    # ---- UI thread ------------------------------------------------------------
    def poll(self) -> None:
        try:
            while True:
                item = self.q.get_nowait()
                if item[0] == "status":
                    self.status.set(item[1])
                elif item[0] == "msg":
                    data = item[1]
                    if data[:2] == b"RF" and len(data) > 3:
                        self.temp.set(f"Controller temp reading: {data[2] + data[3] * 0.1:.1f}")
        except queue.Empty:
            pass
        self.root.after(200, self.poll)

    def on_close(self) -> None:
        fut = asyncio.run_coroutine_threadsafe(self.hub.close(), self.loop)
        try:
            fut.result(timeout=3)
        except Exception:
            pass
        self.root.destroy()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--address", default=None, help="controller Bluetooth address")
    ap.add_argument("--pumps", type=int, choices=(1, 2), default=1)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--stay-connected", action="store_true",
                    help="keep the Bluetooth link open (default: release after each action)")
    ns = ap.parse_args()
    root = tk.Tk()
    App(root, lp.resolve_address(ns.address, ns.dry_run), ns.pumps, ns.dry_run, ns.stay_connected)
    root.mainloop()


if __name__ == "__main__":
    main()
