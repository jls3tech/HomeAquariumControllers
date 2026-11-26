# HomeAquariumControllers

Control Bluetooth aquarium equipment from a PC instead of a phone app.

The first supported device is the **Current USA eFlux Loop DC flow pump** (tested on the 6010)
behind a **LOOP controller**. There is a command-line tool and a small desktop window with a
power switch, a flow slider and a feed checkbox.

> **Unofficial project.** Not affiliated with or endorsed by Current USA. LOOP, eFlux and
> Current USA are trademarks of their owners, used only to identify compatible hardware.
> Provided as is, with no warranty. **You are responsible for your livestock.** Read
> [SECURITY.md](SECURITY.md) before relying on this.

## Status
| Item | State |
|------|-------|
| Start pump, change flow | Confirmed on an eFlux Loop 6010 |
| Power off, GUI | Works in the author's testing |
| Feed flag | Inferred from the official app, **unconfirmed** |
| Other pumps, wave pumps, lights | Not supported yet |

Only one pump and one controller have been tested, and support is best effort. Reports with
notes from other LOOP hardware are welcome. The protocol is written up in
[docs/PROTOCOL.md](docs/PROTOCOL.md).

## Requirements
- Python 3.9 or newer (the desktop window uses `tkinter`, included with the standard Windows installer)
- A Bluetooth LE adapter on the PC
- `pip install -r requirements.txt`

## Quick start
1. Close the LOOP phone app and turn the phone's Bluetooth off. The controller accepts one connection at a time.
2. Find the controller: `python loop_pump.py scan` and look for the device named `LOOP`.
3. Save its address in a file named `loop_config.json` next to the scripts (it is git-ignored):
   ```json
   { "address": "XX:XX:XX:XX:XX:XX" }
   ```
   or pass `--address`, or set the `LOOP_ADDRESS` environment variable.
   (On macOS the address looks like a long UUID instead.)
4. Try it on a pump you can watch: `python loop_pump.py flow 1 40`
5. Or open the window: `python loop_gui.py` (add `--pumps 2` for a second pump)

## Command line
```
python loop_pump.py flow 1 60        pump 1 on at 60 percent (30 to 100, steps of 10)
python loop_pump.py off 1
python loop_pump.py on 1
python loop_pump.py feed 1 on        feed flag (unconfirmed)
python loop_pump.py shell            interactive: "1 flow 60", "1 off", "quit"
python loop_pump.py listen 60        print what the controller sends
python loop_pump.py --dry-run flow 1 40    show the bytes without connecting
```
By default the tool disconnects after every command so the controller is free for your phone.
Use `--stay-connected` to keep the link open.

## Things to know
- The tool cannot read the pump's current state. It remembers what it last sent (in
  `loop_state.json`), so changes made in the phone app are not reflected.
- It does not answer the controller's requests for stored app settings, so it never overwrites
  schedules or settings saved in the phone app.
- `off` stops the pump immediately. If it is your only return pump, circulation stops.
- `ble_explore.py` is a general Bluetooth LE scanner and inspector, useful for investigating
  other devices.

## Contributing and maintenance
This is a hobby project maintained when time allows. Pull requests that add other devices
are welcome, especially with the Bluetooth service and characteristic list from
`python ble_explore.py inspect <address>`. Please do not submit code, images or files copied
from vendor apps.

## License
MIT. See [LICENSE](LICENSE).
