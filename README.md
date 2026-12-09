# Advanced Bluetooth Audio for Omarchy

Advanced Bluetooth Audio extends Omarchy's Bluetooth panel with codec and
headset mode selection, per-device connect policies, and device management.
Inspect the active codec, switch between high-fidelity playback and
headset-microphone modes, and choose what each audio device does on connect:
keep your current defaults, become the output, or become both output and
microphone.

Failed pairings and connections explain why they failed and offer one-click
retry. Device details let you rename, trust, block, permit wake, or forget a
device with confirmation. The plugin works standalone; pairing it with
[Advanced Audio Control](https://github.com/luoshuu/omarchy-audio-control)
adds per-application routing, shared device aliases, and synced route cleanup.

## What it adds to Omarchy

Compared with the [stock Bluetooth panel in Omarchy 4.0.4](https://github.com/omacom/omarchy/blob/c668141e9c42b13c80c9ca4ea108e11708c5e8a5/shell/plugins/panels/bluetooth/Panel.qml):

| Stock panel | Advanced Bluetooth Audio |
| --- | --- |
| Device list, pairing, connection, and battery | Active codec display and searchable mode picker for playback and headset profiles |
| Automatic output switch only when connecting from the panel | Per-device **Audio on connect** policies (**Manual**, **Output**, or **Output + Mic**) on every reconnect |
| Connect, disconnect, and immediate removal | Failure reasons with retry, in-flight cancel, device details, and confirmed forgetting |

Keep headphones in a high-fidelity codec for music, then switch to a
headset-and-microphone mode for calls. Set **Output** on headphones that should
play audio on reconnect while your desk microphone stays the default. Set
**Output + Mic** when a headset should handle both playback and voice;
output-only devices skip microphone switching.

## Screenshots

<table>
  <tr><th>Supported audio modes</th><th>Device details &amp; Audio on connect</th></tr>
  <tr>
    <td valign="top"><a href="screenshot-mode-selector.png"><img src="screenshot-mode-selector.png" width="380" alt="Bluetooth panel with connected Sony WH-1000XM5 headphones and open audio mode selector showing high-fidelity and headset microphone codecs"></a></td>
    <td valign="top"><a href="screenshot-audio-on-connect.png"><img src="screenshot-audio-on-connect.png" width="380" alt="Device details page for Sony WH-1000XM5 showing rename, Audio on connect policy choices, trust, block, wake, MAC address, and forget controls"></a></td>
  </tr>
</table>

## Controls

- Right-click the bar icon, or use the switch in the panel, to turn Bluetooth
  on or off. The icon stays in the bar while Bluetooth is off, including on
  laptops where powering off removes the adapter.
- Click a device row to connect or disconnect it. Click the audio button on a
  connected device to make it the default output; if its active mode exposes a
  microphone, that becomes the default input too.
- Click the arrow on a connected audio device to pick a supported mode. Each
  entry explains the trade-off, such as **High fidelity · AAC** or
  **Headset + microphone · mSBC**. When a device exposes more than eight modes,
  type a codec or mode name to filter the list. The panel remembers your chosen
  mode per device.
- Click the gear button or right-click a device row to open device details.
  Under **Audio on connect**, choose **Manual** (the default), **Output**, or
  **Output + Mic** for future connections.
- Retry a failed pairing or connection directly from its row. Click a
  connecting device again, or click its cancel button, to stop the attempt.
  Clicking a different device replaces the pending connection, and the latest
  click always wins. Forgetting a device requires confirmation.

Navigate with the keyboard: `j`/`k` or Up/Down moves between devices, `h`/`l`
or Left/Right reaches row actions, Enter activates the focused item, `b`
toggles Bluetooth, `x` opens Forget, and Escape closes. Inside device details,
Tab or Up/Down moves between controls, Left/Right steps through **Audio on
connect** options, and Enter edits or toggles the focused control.

## Install

```bash
omarchy plugin add https://github.com/luoshuu/omarchy-bluetooth-audio.git --enable
```

Enabling the plugin replaces the built-in `omarchy.bluetooth` widget in its
current bar position. Disabling or removing it restores the built-in widget:

```bash
omarchy plugin remove ssupt.bluetooth-audio
```

Requires `bluetoothctl`, `busctl`, `pactl`, `jq`, `timeout`, `flock`,
`setsid`, `rfkill`, `stdbuf`, and `python3`, all included in a standard Omarchy
installation. The plugin ships with a prebuilt x86_64 Linux service binary.

## Service architecture

Quickshell/QML renders the panel, while a shared Rust service owns device
actions, results, and saved choices across multi-monitor bar widgets.
Operations keep running after the popup closes; the service retains each
outcome and surfaces confirmed success or the failure reason when you reopen
the panel. Audio mode switches preserve volume and mute state and roll back on
failure, and a supervised helper keeps manual mode switching working even if
the service is unavailable.

Omarchy's shell reports whether Advanced Audio Control is enabled. When it is,
the Bluetooth plugin delegates confirmed default-device switches and
saved-route cleanup to the companion's local service socket.

## Saved preferences

Under `~/.config/omarchy`, `audio-preferences.json` stores preferred devices
and profiles shared with Advanced Audio Control. Per-device connection policies
live in `bluetooth-audio-policies.json`; older shared-file policies migrate
automatically. The plugin leaves unsupported future schemas untouched.

**Output + Mic** selects and remembers a supported microphone mode when needed.
A manual mode change lasts for the current connection; the policy applies again
on the next connection. With Advanced Audio Control enabled, renaming a device
updates its companion aliases, and forgetting a device clears its saved audio
routes.

## Contributing

Top-level QML files own presentation and shared operation state,
`backend/src/` owns command execution, and `scripts/` holds system helpers.
Tests and QML fixtures live under `test/` and run against temporary directories
and mock devices. Render all external labels with `Text.PlainText` because
device names and saved text can contain markup. Development requires
Rust/Cargo **1.85+**, Python 3, Node.js, `jq`, and Qt/Quickshell test tools.

```bash
cargo build --locked --release --manifest-path backend/Cargo.toml
python3 packaging/release.py --prepare . --binary backend/target/release/omarchy-bluetooth-service
./test/all
omarchy-plugin-validate .
```

Build in a checkout outside your live plugin directory. Whenever you change
runtime sources, commit the matching bundled binary and `backend-release.json`.
The release check rejects source/binary mismatches, while docs and test
fixtures do not affect the runtime fingerprint.

The audio companion's `default.compat` request validates live node IDs and
names. Wait for its reply before finishing a default switch, and coordinate
releases when changing the shared preference or command contract.

More plugins by `luoshuu`: [omarchy-plugins](https://github.com/luoshuu/omarchy-plugins).
