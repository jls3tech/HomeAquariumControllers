# Current USA LOOP: Bluetooth protocol notes (unofficial)

These notes describe how a PC can talk to a Current USA LOOP controller over Bluetooth LE
to drive eFlux DC flow pumps. They were worked out for interoperability, so owners can
control their own equipment from software of their choosing. This repository contains no
code, images or other material from the official app.

Not affiliated with or endorsed by Current USA. LOOP, eFlux and Current USA are trademarks
of their owners, used here only to say which hardware these notes describe.

## Verification status
- Confirmed on one eFlux Loop 6010 behind one LOOP controller: connecting, starting the pump,
  and changing flow with the 8-byte command below.
- Everything else follows the behavior of the official app but has NOT been independently verified.
- Other pump models, the wave pumps and the lights are not covered by this project's tests.

## Connection
- The controller advertises under the name `LOOP`.
- Service `0x1000` (full UUID `00001000-0000-1000-8000-00805f9b34fb`)
  - `0x1001`: write without response. Commands go here.
  - `0x1002`: notify. Enable notifications after connecting.
- No pairing, encryption or login was involved. See [SECURITY.md](../SECURITY.md).
- The controller accepts one connection at a time, so close the phone app first.

## Frame format
- Short commands start with `S` (0x53) and end with `E N` (0x45 0x4E).
- Longer 20-byte configuration frames end with a checksum byte (XOR of bytes 0 to 16) and then `E N`.

## DC flow pump command (8 bytes)
| byte | meaning |
|------|---------|
| 0, 1 | `S` `F` |
| 2    | pump number as ASCII: `1` (0x31) or `2` (0x32) |
| 3    | `O` (0x4F) = on, `F` (0x46) = off |
| 4    | `F` (0x46) or `N` (0x4E): a second switch the app exposes for the pump. Believed to be feed mode, UNCONFIRMED |
| 5    | flow level = percent / 10 (valid range 3 to 10, meaning 30 to 100 percent) |
| 6, 7 | `E` `N` |

Example, pump 1 on at 40 percent, second switch `N`: `53 46 31 4f 4e 04 45 4e`

Every command carries the full state (on/off, second switch, flow).

## Messages from the controller (0x1002)
- `R F <whole> <tenths> E N`: temperature reading from the controller's probe.
- `R O <letter> ...`: the controller asks the phone app to send its stored configuration.
  Settings such as schedules live in the phone app, not in the controller. This project
  deliberately does not answer these requests, so it never overwrites the app's settings.

## Not verified here
The app also sends commands for light scenes, custom colors, the controller clock and audio volume,
all in the same `S ... E N` style.
