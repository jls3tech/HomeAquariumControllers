# Security notes

## What was observed
The LOOP controller accepts Bluetooth LE connections and commands without pairing, encryption
or authentication. Anyone within radio range (typically tens of feet, more with a good antenna)
who knows the command format can change pump settings, including switching a pump off.

This is a property of the hardware and the official app. This project does not create it, and the
format is easy to discover, but publishing a working client does lower the effort required.

## What that means for you
- Treat the aquarium like any equipment that anyone nearby could switch off. Do not rely on this
  controller alone for life-support functions. Consider a separate alarm or float switch, and
  keep a backup circulation pump or battery air pump where livestock depend on flow.
- Only use this software on equipment you own.
- If the manufacturer adds authentication in a firmware update, this tool may stop working. It
  does not try to defeat any access control.

## Reporting
If you find a problem in this project's code, open an issue or a private security advisory on
GitHub. Problems in the controller itself should go to the manufacturer.
