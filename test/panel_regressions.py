#!/usr/bin/env python3
"""Targeted QML regression fixtures for panel, service, and policy edge cases."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from panel_source import panel_block, panel_method, stage_policy_sources

ROOT = Path(__file__).resolve().parents[1]


# 1. Multi-adapter identity & confirmation expiration + Retry Pair Again
identity_and_retry_qml = r'''
import QtQuick
import Quickshell
import "Model.js" as Model

ShellRoot {
  id: harness
  function check(ok, msg) {
    if (ok) return true
    console.error(msg)
    Qt.exit(1)
    return false
  }

  QtObject {
    id: devHci0
    property string address: "00:11:22:33:44:55"
    property string dbusPath: "/org/bluez/hci0/dev_00_11_22_33_44_55"
    property string name: "Headset"
    property string deviceName: "Headset"
    property string icon: "audio-headset"
    property bool connected: false
    property int state: 0
    property bool paired: true
    property bool bonded: true
    property bool trusted: true
    property bool blocked: false
    property bool wakeAllowed: false
    property bool batteryAvailable: false
    property real battery: 0
    property bool pairing: false
  }
  QtObject {
    id: devHci1
    property string address: "00:11:22:33:44:55"
    property string dbusPath: "/org/bluez/hci1/dev_00_11_22_33_44_55"
    property string name: "Headset"
    property string deviceName: "Headset"
    property string icon: "audio-headset"
    property bool connected: false
    property int state: 0
    property bool paired: true
    property bool bonded: true
    property bool trusted: true
    property bool blocked: false
    property bool wakeAllowed: false
    property bool batteryAvailable: false
    property real battery: 0
    property bool pairing: false
  }
  QtObject {
    id: unbondedTrusted
    property string address: "AA:BB:CC:DD:EE:FF"
    property string dbusPath: "/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF"
    property string name: "Headset Unbonded"
    property string deviceName: "Headset Unbonded"
    property bool connected: false
    property bool paired: false
    property bool bonded: false
    property bool trusted: true
    property bool blocked: false
  }

  Item {
    id: root
    property var devices: [devHci0, devHci1, unbondedTrusted]
    property string deviceDetailsAddress: ""
    property string deviceDetailsPath: ""
    property int deviceDetailsIndex: 0
    property string focusedDeviceAddress: ""
    property string focusedDevicePath: ""
    property bool forgetConfirmationOpen: false
    property string forgetConfirmationAddress: ""
    property string forgetConfirmationPath: ""
    property var pendingDeviceProperty: null
    property bool audioProfileMenuOpen: false
    property string devicePropertyError: ""
    property bool deviceDetailsControlsBusy: false
    property bool deviceActionBusy: false
    property bool opened: false
    property var forgottenPaths: []
    property var actionCalls: []
    property var failures: ({})
    readonly property var deviceDetailsRow: {
      var dev = deviceByIdentity(deviceDetailsAddress, deviceDetailsPath)
      return dev ? Model.deviceRow(dev) : null
    }
    readonly property bool deviceDetailsOpen: deviceDetailsAddress !== "" || deviceDetailsPath !== ""
    __DETAILS_ROW_HANDLER__
    QtObject {
      id: deviceDetailsView
      function reset() {}
      function clearNameFocus() {}
      function resetConfirmation() {}
    }
    QtObject { id: keyCatcher; function forceActiveFocus() {} }
    function closeAudioProfileMenus() {}
    function deviceDisplayName(d) { return d ? d.name : "" }
    function reselectFocusedDevice() {}
    function pendingAction() { return "" }
    function forgetDevice(device) { forgottenPaths = forgottenPaths.concat([device.dbusPath]) }
    function deviceActionFailure(addr) { return failures[Model.normalizedAddress(addr)] || null }
    function runDeviceAction(device, action, pending) {
      actionCalls = actionCalls.concat([{ action: action, path: device.dbusPath }])
    }
    function disconnectDevice() {}
    __METHODS__
  }

  Component.onCompleted: Qt.callLater(function() {
    // Select hci1 row explicitly when hci0 shares the same MAC.
    var row1 = { dev: Model.deviceRow(devHci1) }
    var resolved = root.deviceFor(row1)
    if (!harness.check(resolved === devHci1, "Row lookup resolved wrong adapter")) return
    root.openDeviceDetails(resolved)
    if (!harness.check(root.deviceDetailsRow && root.deviceDetailsRow.dbusPath === devHci1.dbusPath,
        "Details opened wrong adapter")) return
    root.requestForgetConfirmation()
    if (!harness.check(root.forgetConfirmationOpen
        && root.forgetConfirmationPath === devHci1.dbusPath,
        "Forget confirmation did not capture hci1 path")) return
    root.confirmForgetDevice()
    if (!harness.check(root.forgottenPaths.length === 1
        && root.forgottenPaths[0] === devHci1.dbusPath,
        "Forget passed wrong adapter: " + JSON.stringify(root.forgottenPaths))) return

    // If hci1 disappears while confirmation is open, expire it and never touch hci0.
    root.openDeviceDetails(devHci1)
    root.requestForgetConfirmation()
    if (!harness.check(root.forgetConfirmationOpen, "Second confirmation did not open")) return
    root.devices = [devHci0, unbondedTrusted]
    if (!harness.check(!root.forgetConfirmationOpen && root.deviceDetailsRow === null,
        "Disappeared object did not expire confirmation")) return
    root.confirmForgetDevice()
    if (!harness.check(root.forgottenPaths.length === 1,
        "Expired confirmation still forgot hci0")) return

    // Trusted without bond after auth failure -> Retry chooses pair,
    // and if that pair attempt fails, subsequent Retry still chooses pair.
    root.failures = {
      "aabbccddeeff": {
        action: "connect",
        message: "Pairing failed authentication. Remove the device's old pairing and try again."
      }
    }
    if (!harness.check(Model.shouldPairAgainOnRetry(unbondedTrusted, root.deviceActionFailure(unbondedTrusted.address)),
        "shouldPairAgainOnRetry was false for trusted unbonded auth failure")) return
    root.retryDeviceAction(unbondedTrusted)
    if (!harness.check(root.actionCalls.length === 1 && root.actionCalls[0].action === "pair",
        "Retry did not choose pair: " + JSON.stringify(root.actionCalls))) return
    root.failures = {
      "aabbccddeeff": {
        action: "pair",
        message: "Pairing timed out. Put the device in pairing mode and try again."
      }
    }
    root.retryDeviceAction(unbondedTrusted)
    if (!harness.check(root.actionCalls.length === 2 && root.actionCalls[1].action === "pair",
        "Retry after failed pair reverted to connect: " + JSON.stringify(root.actionCalls))) return

    console.info("PASS: adapter identity and pair-again retry")
    Qt.quit()
  })
  Timer { interval: 5000; running: true; onTriggered: Qt.exit(1) }
}
'''.replace("__DETAILS_ROW_HANDLER__", panel_block(
    r"^  onDeviceDetailsRowChanged: \{\n.*?^  \}", "onDeviceDetailsRowChanged",
)).replace("__METHODS__", "\n".join(panel_method(m) for m in (
    "deviceByPath", "deviceByAddress", "deviceByIdentity", "deviceFor",
    "openDeviceDetails", "closeDeviceDetails", "sameDetailsTarget",
    "requestForgetConfirmation", "cancelForgetConfirmation", "confirmForgetDevice",
    "confirmDevicePropertyIfReached", "restorePanelFocus",
    "connectDevice", "retryDeviceAction",
)))

# 2. Failed cancellation disconnect hides nothing and stops replacement
cancel_failure_qml = r'''
import QtQuick
import Quickshell

ShellRoot {
  id: harness
  property int stage: 0
  readonly property string first: "00:11:22:33:44:55"
  readonly property string second: "22:33:44:55:66:77"
  function check(ok, msg) {
    if (ok) return true
    console.error(msg)
    Qt.exit(1)
    return false
  }
  Service {
    id: service
    onReadyChanged: {
      if (!ready || harness.stage !== 0) return
      harness.stage = 1
      if (!harness.check(chooseDeviceConnection("connect", harness.first,
          "/org/bluez/hci1/dev_00_11_22_33_44_55"), "First connect rejected")) return
      clickTimer.restart()
    }
    onDeviceActionFinished: function(operation, _result, failure) {
      if (harness.stage === 1) {
        if (!harness.check(operation.address === harness.first, "Wrong address finished")) return
        if (!harness.check(!operation.cancelled && operation.cancellationFailed,
            "Failed cleanup disconnect was marked cleanly cancelled")) return
        if (!harness.check(!!failure && failure.outcome === "unknown",
            "Failed cleanup did not propagate unknown outcome")) return
        var stored = service.deviceActionResults["001122334455"]
        if (!harness.check(stored && stored.outcome === "unknown" && stored.message !== "",
            "Stored result lacked unknown outcome or message: " + JSON.stringify(stored))) return
        if (!harness.check(!service.queuedConnection,
            "Replacement connection was not cleared after failed disconnect")) return
        harness.stage = 2
        settleTimer.restart()
      } else {
        harness.check(false, "Replacement device connected despite failed disconnect: " + operation.address)
      }
    }
  }
  Timer {
    id: clickTimer
    interval: 150
    onTriggered: {
      harness.check(service.chooseDeviceConnection("connect", harness.second,
        "/org/bluez/hci1/dev_22_33_44_55_66_77"), "Replacement click rejected")
    }
  }
  Timer {
    id: settleTimer
    interval: 300
    onTriggered: {
      if (!harness.check(Object.keys(service.deviceActions).length === 0,
          "Unexpected active device action after failed cancellation")) return
      console.info("PASS: failed cancellation disconnect stays unknown and blocks replacement")
      Qt.quit()
    }
  }
  Timer { interval: 8000; running: true; onTriggered: Qt.exit(1) }
}
'''

# 3. Policy FileView load failures, malformed JSON, and v2 schema validation
policy_files_qml = r'''
import QtQuick
import Quickshell
import Quickshell.Io
import "Model.js" as Model

ShellRoot {
  id: harness
  property int stage: 0
  readonly property string sharedPath: "__SHARED__"
  readonly property string missingPolicyPath: "__MISSING__"
  readonly property string unreadablePolicyPath: "__UNREADABLE__"
  readonly property string malformedPolicyPath: "__MALFORMED__"
  readonly property string v2PolicyPath: "__V2__"
  readonly property string validManualPolicyPath: "__VALID_MANUAL__"
  readonly property string repairedPolicyPath: "__REPAIRED__"
  readonly property string savedAddress: "11:22:33:44:55:66"
  readonly property string reloadedAddress: "22:33:44:55:66:77"

  function check(ok, msg) {
    if (ok) return true
    console.error(msg)
    Qt.exit(1)
    return false
  }

  Item {
    id: root
    property var sharedAudioPreferences: Model.parseAudioPreferences("")
    property var audioPolicyOverrides: ({})
    property bool hasValidAudioPolicyOverrides: false
    readonly property var audioPreferences: Model.mergeAudioPreferences(
      sharedAudioPreferences, audioPolicyOverrides,
      audioPolicyOverridesReady || hasValidAudioPolicyOverrides)
    property bool sharedAudioPreferencesReady: false
    property bool audioPolicyOverridesReady: false
    readonly property bool audioPreferencesReady: sharedAudioPreferencesReady
      && audioPolicyOverridesReady
    property string sharedAudioPreferencesError: ""
    property string audioPolicyPreferencesError: ""
    property string audioPreferenceWriteError: ""
    __METHODS__
  }

  FileView {
    id: sharedView
    path: harness.sharedPath
    printErrors: false
    onLoaded: root.loadAudioPreferences(text())
    onLoadFailed: function(error) { root.handleAudioPreferencesLoadFailed(error) }
  }

  FileView {
    id: policyView
    path: harness.unreadablePolicyPath
    printErrors: false
    onLoaded: root.loadAudioPolicyOverrides(text())
    onLoadFailed: function(error) { root.handleAudioPolicyOverridesLoadFailed(error) }
  }

  Timer {
    interval: 150
    repeat: true
    running: true
    onTriggered: {
      if (harness.stage === 0 && root.sharedAudioPreferencesReady
          && root.audioPolicyPreferencesError !== "") {
        // Stage 0: unreadable policy file must suspend routing, report error,
        // and not reactivate legacy output-mic from shared preferences.
        if (!harness.check(!root.audioPreferencesReady,
            "Unreadable policy file marked preferences ready")) return
        if (!harness.check(Model.deviceAudioPolicy(root.audioPreferences, "00:11:22:33:44:55") === "manual",
            "Unreadable policy file reactivated legacy output-mic")) return
        harness.stage = 1
        policyView.path = harness.malformedPolicyPath
      } else if (harness.stage === 1
          && root.audioPolicyPreferencesError.indexOf("invalid JSON") !== -1) {
        if (!harness.check(!root.audioPreferencesReady,
            "Malformed policy file marked preferences ready")) return
        if (!harness.check(Model.deviceAudioPolicy(root.audioPreferences, "00:11:22:33:44:55") === "manual",
            "Malformed policy file reactivated legacy output-mic")) return
        harness.stage = 2
        policyView.path = harness.v2PolicyPath
      } else if (harness.stage === 2
          && root.audioPolicyPreferencesError.indexOf("unsupported version") !== -1) {
        if (!harness.check(!root.audioPreferencesReady,
            "Version-2 policy file marked preferences ready")) return
        if (!harness.check(Model.deviceAudioPolicy(root.audioPreferences, "00:11:22:33:44:55") === "manual",
            "Version-2 policy file reactivated legacy output-mic")) return
        harness.stage = 3
        policyView.path = harness.validManualPolicyPath
      } else if (harness.stage === 3 && root.audioPreferencesReady) {
        if (!harness.check(root.audioPolicyPreferencesError === ""
            && Model.deviceAudioPolicy(root.audioPreferences, "00:11:22:33:44:55") === "manual",
            "Valid manual policy did not load cleanly")) return
        // Now corrupt it after a valid load: must retain manual AND suspend routing.
        harness.stage = 4
        policyView.path = harness.malformedPolicyPath
      } else if (harness.stage === 4 && !root.audioPreferencesReady) {
        if (!harness.check(root.audioPolicyPreferencesError !== ""
            && Model.deviceAudioPolicy(root.audioPreferences, "00:11:22:33:44:55") === "manual",
            "Corrupt reload after valid manual load lost manual override")) return
        var readError = root.audioPolicyPreferencesError
        root.applyAudioPolicyOverride(harness.savedAddress, "output")
        if (!harness.check(!root.audioPreferencesReady
            && root.audioPolicyPreferencesError === readError
            && Model.deviceAudioPolicy(root.audioPreferences, harness.savedAddress) === "output",
            "Saving one policy hid a failed reload or failed to update the saved device")) return
        harness.stage = 5
        policyView.path = harness.repairedPolicyPath
      } else if (harness.stage === 5 && root.audioPreferencesReady) {
        if (!harness.check(root.audioPolicyPreferencesError === ""
            && Model.deviceAudioPolicy(root.audioPreferences, harness.savedAddress) === "output"
            && Model.deviceAudioPolicy(root.audioPreferences, harness.reloadedAddress) === "output-mic",
            "A repaired full read did not load the complete policy document")) return
        harness.stage = 6
        policyView.path = harness.missingPolicyPath
      } else if (harness.stage === 6 && root.audioPreferencesReady) {
        if (!harness.check(root.audioPolicyPreferencesError === "",
            "Missing first-run policy file produced an error")) return
        if (!harness.check(Model.deviceAudioPolicy(root.audioPreferences, "00:11:22:33:44:55") === "output-mic",
            "First-run missing policy file did not read legacy shared rule")) return
        console.info("PASS: policy FileView validation and read failures fail safe")
        Qt.quit()
      }
    }
  }
  Timer { interval: 6000; running: true; onTriggered: { console.error("Policy FileView timeout at stage " + harness.stage + " err=" + root.audioPolicyPreferencesError); Qt.exit(1) } }
}
'''.replace("__METHODS__", "\n".join(panel_method(m) for m in (
    "fileViewErrorDetail", "isFileNotFoundError",
    "loadAudioPreferences", "handleAudioPreferencesLoadFailed",
    "loadAudioPolicyOverrides", "handleAudioPolicyOverridesLoadFailed", "cloneMap",
    "applyAudioPolicyOverride",
)))

# 4. Fallback profile switch recovery + Late property reply
prop_timer_block = panel_block(
    r"^  Timer \{\n    id: devicePropertyConfirmTimer\n.*?^  \}",
    "devicePropertyConfirmTimer",
)
active_busy_block = panel_block(
    r"^  readonly property bool activePolicyProfileSwitchBusy: policyEngine\.profileSwitchBusy",
    "activePolicyProfileSwitchBusy",
)

recovery_and_property_qml = r'''
import QtQuick
import Quickshell
import Quickshell.Io
import "runtime" as Runtime
import "Model.js" as Model

ShellRoot {
  id: harness
  property int stage: 0
  property var trustCallback: null
  property var blockCallback: null
  function check(ok, msg) {
    if (ok) return true
    console.error(msg)
    Qt.exit(1)
    return false
  }

  QtObject {
    id: dev
    property string address: "00:11:22:33:44:55"
    property string dbusPath: "/org/bluez/hci0/dev_00_11_22_33_44_55"
    property string name: "Headset"
    property string deviceName: "Headset"
    property bool connected: true
    property bool trusted: false
    property bool blocked: false
    property bool wakeAllowed: false
  }

  QtObject {
    id: fakeService
    property bool ready: false
    function request(method, params, callback) {
      if (method === "device.property") {
        if (params.property === "trusted") harness.trustCallback = callback
        else if (params.property === "blocked") harness.blockCallback = callback
      }
      return "req"
    }
  }

  Item {
    id: root
    property var devices: [dev]
    property var bluetoothService: fakeService
    readonly property var policyEngine: Runtime.BluetoothAudioPolicyRuntime.engine
    __ACTIVE_BUSY__
    property bool audioPreferencesReady: true
    property var audioPreferences: ({
      bluetoothProfiles: {},
      bluetoothAudioPolicies: { "001122334455": "output-mic" }
    })
    property bool audioProfileChangeBusy: false
    property bool deviceActionBusy: false
    property bool devicePropertyBusy: false
    property bool manualAudioBusy: false
    property string audioPreferencesError: ""
    property string audioPreferenceWriteError: ""
    property string deviceDetailsAddress: dev.address
    property string deviceDetailsPath: dev.dbusPath
    readonly property var deviceDetailsRow: Model.deviceRow(dev)
    property bool deviceDetailsControlsBusy: pendingDeviceProperty !== null
    property var pendingDeviceProperty: null
    property int devicePropertySequence: 0
    property string devicePropertyStderr: ""
    property string devicePropertyError: ""
    function refreshAudioProfiles() {}
    function syncAudioControlAliases() {}
    function deviceDisplayName(d) { return d ? d.name : "" }
    QtObject { id: deviceDetailsView; function updateNameIfIdle() {} }
    QtObject {
      id: devicePropertyProc
      property var command: []
      property int operationId: 0
      property bool running: false
      function prepare() {}
    }
    Timer { id: audioProfileRefreshTimer; interval: 100 }
    Component.onDestruction: Runtime.BluetoothAudioPolicyRuntime.unregisterPanel(root)
    __PROP_TIMER__
    __METHODS__
  }

  Component.onCompleted: Qt.callLater(function() {
    Runtime.BluetoothAudioPolicyRuntime.registerPanel(root)
    var engine = root.policyEngine
    // Start fallback policy profile switch while service is NOT ready,
    // then flip bluetoothService.ready = true before the helper exits.
    var started = engine.prepareProfileSwitch(
      "001122334455",
      { address: dev.address },
      { value: "headset-head-unit-msbc" }, { connectionEpoch: 0 })
    if (!harness.check(started && engine.profileSwitchBusy,
        "Fallback profile switch did not start")) return
    engine.profileSwitchRequested(started.key, started.address, started.profile, started.id)
    fakeService.ready = true
    if (!harness.check(root.activePolicyProfileSwitchBusy,
        "Service recovery dropped profile-switch busy guard while fallback helper was running")) return
    harness.stage = 1
  })

  Timer {
    interval: 40
    repeat: true
    running: true
    onTriggered: {
      if (harness.stage === 1 && !root.policyEngine.profileSwitchBusy) {
        // Switching back to fallback must NOT expose a stuck busy flag.
        fakeService.ready = false
        if (!harness.check(!root.activePolicyProfileSwitchBusy,
            "Service recovery left the policy profile busy")) return

        // Early BlueZ update clears Trust edit, Block edit starts,
        // then late Trust reply arrives -> must NOT start Block's confirmation timer!
        fakeService.ready = true
        root.updateDeviceBoolean("trusted", true, "Trust failed")
        if (!harness.check(root.pendingDeviceProperty !== null
            && root.pendingDeviceProperty.propertyName === "trusted"
            && !!harness.trustCallback, "Trust property edit did not start")) return
        // Early BlueZ live update settles Trust before service reply arrives.
        dev.trusted = true
        root.confirmDevicePropertyIfReached()
        if (!harness.check(root.pendingDeviceProperty === null,
            "Early Trust update did not settle")) return

        // Start Block edit next.
        root.updateDeviceBoolean("blocked", true, "Block failed")
        if (!harness.check(root.pendingDeviceProperty !== null
            && root.pendingDeviceProperty.propertyName === "blocked",
            "Block edit did not start")) return
        // Late Trust reply arrives while Block is pending!
        harness.trustCallback({ outcome: "applied" }, null)
        if (!harness.check(!devicePropertyConfirmTimer.running,
            "Late Trust reply started Block's confirmation timer")) return
        // Even a late Trust error must not fail Block!
        harness.trustCallback(null, { message: "Stale trust failure" })
        if (!harness.check(root.pendingDeviceProperty !== null
            && root.pendingDeviceProperty.propertyName === "blocked"
            && root.devicePropertyError === "",
            "Late Trust reply disrupted active Block edit")) return

        // Now Block finishes and confirms cleanly.
        dev.blocked = true
        harness.blockCallback({ outcome: "applied" }, null)
        if (!harness.check(root.pendingDeviceProperty === null && root.devicePropertyError === "",
            "Block edit did not confirm cleanly")) return

        console.info("PASS: fallback profile switch clears busy and late property replies are ignored")
        Qt.quit()
      }
    }
  }
  Timer { interval: 6000; running: true; onTriggered: Qt.exit(1) }
}
'''.replace("__ACTIVE_BUSY__", active_busy_block) \
   .replace("__PROP_TIMER__", prop_timer_block) \
   .replace("__METHODS__", "\n".join(panel_method(m) for m in (
       "deviceByPath", "deviceByAddress", "deviceByIdentity", "devicePropertyCommand",
       "liveDeviceProperty", "updateDeviceProperty", "finishDeviceProperty",
       "sameDetailsTarget", "updateDeviceBoolean", "confirmDeviceProperty",
       "confirmDevicePropertyIfReached",
   )))


# 5. Service callback isolation, dual-adapter sync/replacement, fallback cancel_failed, and policy override safety
audit_hardening_qml = r'''
import QtQuick
import Quickshell
import "Model.js" as Model

ShellRoot {
  id: harness
  function check(ok, msg) {
    if (ok) return true
    console.error(msg)
    Qt.exit(1)
    return false
  }

  QtObject {
    id: devHci0
    property string address: "00:11:22:33:44:55"
    property string dbusPath: "/org/bluez/hci0/dev_00_11_22_33_44_55"
    property bool connected: false
    property bool paired: true
    property bool bonded: true
    property bool trusted: true
    property bool blocked: false
  }
  QtObject {
    id: devHci1
    property string address: "00:11:22:33:44:55"
    property string dbusPath: "/org/bluez/hci1/dev_00_11_22_33_44_55"
    property bool connected: false
    property bool paired: true
    property bool bonded: true
    property bool trusted: true
    property bool blocked: false
  }

  Item {
    id: root
    property var bar: null
    property var bluetoothService: null
    property var devices: [devHci0, devHci1]
    property var pendingActions: ({})
    property var pendingActionKinds: ({})
    property var pendingActionPaths: ({})
    property var pendingActionDeadlines: ({})
    readonly property int pendingActionTimeoutMs: 20000
    property var deviceActionFailures: ({})
    property var activeDeviceAction: null
    property bool deviceActionCancelRequested: false
    property var audioPolicyOverrides: ({})
    property bool hasValidAudioPolicyOverrides: false
    property bool audioPolicyOverridesReady: false
    property string audioPolicyPreferencesError: "Could not read Bluetooth audio policies"
    function cloneMap(v) { return Model.cloneMap(v) }
    __METHODS__
  }

  Service {
    id: service
    Component.onCompleted: {
      // Stop backend launch so we can directly unit-test consume/failPending/chooseDeviceConnection.
    }
  }

  Component.onCompleted: Qt.callLater(function() {
    // 1. Throwing callback in Service.consume must not drop subsequent replies in the same chunk.
    var secondDelivered = false
    service.pending = {
      "req-1": { callback: function() { throw new Error("destroyed panel") }, started: Date.now(), method: "profile.list" },
      "req-2": { callback: function(res) { secondDelivered = !!(res && res.ok) }, started: Date.now(), method: "health" }
    }
    service.consume(
      '{"version":1,"id":"req-1","result":{}}\n'
      + '{"version":1,"id":"req-2","result":{"ok":true}}\n'
    )
    if (!harness.check(secondDelivered && Object.keys(service.pending).length === 0,
        "Throwing callback aborted Service.consume before processing later reply")) return

    // 2. Throwing callback in Service.failPending must not strand later pending callbacks.
    var secondFailed = false
    service.pending = {
      "req-3": { callback: function() { throw new Error("destroyed panel") }, started: Date.now(), method: "policy.set" },
      "req-4": { callback: function(_res, err) { secondFailed = !!(err && err.code === "disconnected") }, started: Date.now(), method: "device.action" }
    }
    service.failPending("disconnected")
    if (!harness.check(secondFailed && Object.keys(service.pending).length === 0,
        "Throwing callback aborted Service.failPending")) return

    // 3. Dual-adapter same-MAC syncPendingActions and row failure isolation.
    root.setPendingAction(devHci1.address, "forgetting", "forget", devHci1.dbusPath)
    if (!harness.check(root.pendingAction(devHci1.address, devHci1.dbusPath) === "forgetting"
        && root.pendingAction(devHci0.address, devHci0.dbusPath) === "",
        "Pending action bled across adapters")) return
    // Remove hci1 while hci0 stays paired: hci1's forget must settle immediately.
    root.devices = [devHci0]
    root.syncPendingActions()
    if (!harness.check(root.pendingAction(devHci1.address, devHci1.dbusPath) === "",
        "Forgetting hci1 stayed pending because hci0 remained paired")) return

    // 4. Fallback cancel_failed error must survive syncPendingActions even when device is disconnected.
    root.setDeviceActionFailure(devHci0.address, "disconnect",
      "Could not confirm that the cancelled Bluetooth connection stopped",
      devHci0.dbusPath, true)
    root.syncPendingActions()
    var retained = root.deviceActionFailure(devHci0.address, devHci0.dbusPath)
    if (!harness.check(retained && retained.cancellationFailed && retained.message !== "",
        "Fallback cancel_failed error was wiped by syncPendingActions")) return
    if (!harness.check(root.deviceActionFailure(devHci1.address, devHci1.dbusPath) === null,
        "hci0 failure bled onto hci1")) return

    // 5. applyAudioPolicyOverride must not mark overrides ready when no valid snapshot was loaded yet.
    root.applyAudioPolicyOverride(devHci0.address, "output")
    if (!harness.check(!root.audioPolicyOverridesReady && !root.hasValidAudioPolicyOverrides,
        "applyAudioPolicyOverride prematurely marked unloaded policy file ready")) return

    // 6. Dual-adapter chooseDeviceConnection must queue hci1 when hci0 is actively connecting.
    service.deviceActions = {
      "001122334455": {
        action: "connect", address: devHci0.address, path: devHci0.dbusPath,
        pending: "connecting", cancelled: false, requestId: "qml-1"
      }
    }
    service.queuedConnection = null
    service.chooseDeviceConnection("connect", devHci1.address, devHci1.dbusPath)
    if (!harness.check(service.queuedConnection
        && service.queuedConnection.path === devHci1.dbusPath,
        "Clicking hci1 did not queue replacement for active hci0 connection")) return

    // 7. expirePendingActions must preserve the BlueZ device path on timeout
    // failures so Retry does not appear on a sibling adapter with the same MAC.
    root.devices = [devHci0, devHci1]
    root.setDeviceActionFailure(devHci0.address, "", "")
    root.setPendingAction(devHci1.address, "connecting", "connect", devHci1.dbusPath)
    var past = Object.assign({}, root.pendingActionDeadlines)
    past["001122334455"] = Date.now() - 1000
    root.pendingActionDeadlines = past
    root.expirePendingActions()
    var hci1Failure = root.deviceActionFailure(devHci1.address, devHci1.dbusPath)
    var hci0Failure = root.deviceActionFailure(devHci0.address, devHci0.dbusPath)
    if (!harness.check(hci1Failure && hci1Failure.path === devHci1.dbusPath
        && hci0Failure === null,
        "Confirmation timeout leaked Retry onto sibling adapter")) return

    // 8. deviceByAddress must prefer a connected adapter over a disconnected one.
    devHci0.connected = false
    devHci1.connected = true
    var resolved = root.deviceByAddress(devHci0.address)
    if (!harness.check(resolved === devHci1,
        "deviceByAddress returned disconnected hci0 instead of connected hci1")) return

    // 9. Late manual profile completion in Service.qml must not suppress the
    // microphone policy for a newer connection epoch.
    service.policyEngine.initializeDevices([devHci0])
    devHci0.connected = true
    service.policyEngine.observeDevices([devHci0])
    var opEpoch = service.policyEngine.connectionEpoch(devHci0.address)
    service.manualProfileOperation = {
      id: 99, address: devHci0.address, profile: "a2dp-sink-aac",
      connectionEpoch: opEpoch
    }
    devHci0.connected = false
    service.policyEngine.observeDevices([devHci0])
    devHci0.connected = true
    service.policyEngine.observeDevices([devHci0])
    service.finishManualAudioProfile(99, { outcome: "applied" }, null)
    if (!harness.check(!service.policyEngine.manualProfileConnections["001122334455"],
        "Late manual profile completion marked override on reconnected session")) return

    console.info("PASS: service callback isolation, dual-adapter actions, and policy safety")
    Qt.quit()
  })
  Timer { interval: 5000; running: true; onTriggered: Qt.exit(1) }
}
'''.replace("__METHODS__", "\n".join(panel_method(m) for m in (
    "deviceByPath", "deviceByAddress", "deviceByIdentity",
    "pendingAction", "adoptPendingAction", "setPendingAction",
    "deviceActionFailure", "adoptDeviceActionFailure", "setDeviceActionFailure",
    "deviceActionOwner", "pendingActionTimeoutMessage", "expirePendingActions",
    "syncPendingActions", "applyAudioPolicyOverride",
)))


def run_quickshell(work, qml_text, expected, env_extra=None):
    probe = work / "Probe.qml"
    probe.write_text(qml_text)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_RUNTIME_DIR=str(work),
               XDG_CONFIG_HOME=str(work / "config"), XDG_STATE_HOME=str(work / "state"),
               XDG_CACHE_HOME=str(work / "cache"),
               DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + str(work / "absent-bus"))
    if env_extra:
        env.update(env_extra)
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORMTHEME"):
        env.pop(key, None)
    result = subprocess.run(["quickshell", "-p", str(probe), "--no-color"],
                            env=env, capture_output=True, text=True, timeout=15)
    output = result.stdout + result.stderr
    assert result.returncode == 0 and expected in output, output
    assert not any(err in output for err in (
        "Cannot call method", "TypeError:", "ReferenceError:", "Unable to assign [undefined]",
    )), output
    print(next(line.strip() for line in output.splitlines() if expected in line))


with tempfile.TemporaryDirectory(prefix="bluetooth-panel-regressions-") as temporary:
    base = Path(temporary)

    dropdown = base / "profile-dropdown"
    dropdown.mkdir()
    shell = Path(os.environ.get("AUDIO_TEST_OMARCHY_SHELL", "/usr/share/omarchy/shell"))
    for name in ("Commons", "Ui"):
        (dropdown / name).symlink_to(shell / name, target_is_directory=True)
    for name in ("AudioDropdown.qml", "BluetoothDeviceRow.qml", "BluetoothDeviceIcon.qml", "Model.js"):
        shutil.copy2(ROOT / name, dropdown / name)
    run_quickshell(dropdown, (ROOT / "test/fixtures/ProfileDropdownHarness.qml").read_text(),
                   "PASS: Bluetooth profile dropdown", env_extra={"QT_QUICK_BACKEND": "software"})

    # Case 1 & 15
    work1 = base / "identity"
    work1.mkdir()
    shutil.copy2(ROOT / "Model.js", work1 / "Model.js")
    run_quickshell(work1, identity_and_retry_qml, "PASS: adapter identity and pair-again retry")

    # Case 5
    work2 = base / "cancel"
    work2.mkdir()
    stage_policy_sources(work2)
    shutil.copy2(ROOT / "Service.qml", work2 / "Service.qml")
    (work2 / "bin").mkdir()
    shutil.copy2(ROOT / "scripts/bluetooth-fallback-operation", work2 / "scripts")
    shutil.copy2(ROOT / "bin/omarchy-bluetooth-service", work2 / "bin/omarchy-bluetooth-service")
    helper = work2 / "scripts/bluetooth-device-action"
    helper.write_text('''#!/bin/bash
child=
trap 'if [[ -n $child ]]; then kill "$child" 2>/dev/null; wait "$child" 2>/dev/null; fi; echo "Could not disconnect the device: org.bluez.Error.Failed" >&2; exit 131' TERM INT
if [[ $1 == connect ]]; then sleep 10 & child=$!; wait "$child"; fi
exit 0
''')
    helper.chmod(0o755)
    run_quickshell(work2, cancel_failure_qml,
                   "PASS: failed cancellation disconnect stays unknown and blocks replacement")

    # Case 7
    work3 = base / "policy-files"
    work3.mkdir()
    shutil.copy2(ROOT / "Model.js", work3 / "Model.js")
    shared = work3 / "shared.json"
    shared.write_text('{"version":1,"bluetoothAudioPolicies":{"001122334455":"output-mic"}}\n')
    # A directory triggers a deterministic FileView read error (NotAFile) even
    # when the test runs as root inside CI containers where chmod 000 is readable.
    unreadable = work3 / "unreadable.json"
    unreadable.mkdir()
    malformed = work3 / "malformed.json"
    malformed.write_text('{broken json')
    v2 = work3 / "v2.json"
    v2.write_text('{"version":2,"bluetoothAudioPolicies":{"001122334455":"manual"}}\n')
    valid_manual = work3 / "valid-manual.json"
    valid_manual.write_text('{"version":1,"bluetoothAudioPolicies":{"001122334455":"manual"}}\n')
    repaired = work3 / "repaired.json"
    repaired.write_text('{"version":1,"bluetoothAudioPolicies":{"001122334455":"manual",'
                        '"112233445566":"output","223344556677":"output-mic"}}\n')
    missing = work3 / "does-not-exist.json"
    qml7 = (policy_files_qml
            .replace("__SHARED__", str(shared))
            .replace("__MISSING__", str(missing))
            .replace("__UNREADABLE__", str(unreadable))
            .replace("__MALFORMED__", str(malformed))
            .replace("__V2__", str(v2))
            .replace("__REPAIRED__", str(repaired))
            .replace("__VALID_MANUAL__", str(valid_manual)))
    run_quickshell(work3, qml7, "PASS: policy FileView validation and read failures fail safe")

    # Case 12 & 13
    work4 = base / "recovery-prop"
    work4.mkdir()
    stage_policy_sources(work4)
    scripts4 = work4 / "scripts"
    shutil.copy2(ROOT / "scripts/bluetooth-fallback-operation", scripts4)
    prof_helper = scripts4 / "bluetooth-audio-profile-set"
    prof_helper.write_text("#!/bin/sh\nsleep .2\nexit 0\n")
    prof_helper.chmod(0o755)
    run_quickshell(work4, recovery_and_property_qml,
                   "PASS: fallback profile switch clears busy and late property replies are ignored")

    # Case 5: Audit hardening regressions
    work5 = base / "audit-hardening"
    work5.mkdir()
    stage_policy_sources(work5)
    shutil.copy2(ROOT / "Service.qml", work5 / "Service.qml")
    run_quickshell(work5, audit_hardening_qml,
                   "PASS: service callback isolation, dual-adapter actions, and policy safety")

    # Case 6: Destroying Service.qml mid-connect must stop the helper even if
    # Quickshell abruptly kills the backend Process on teardown.
    work6 = base / "service-teardown"
    work6.mkdir()
    stage_policy_sources(work6)
    shutil.copy2(ROOT / "Service.qml", work6 / "Service.qml")
    (work6 / "bin").mkdir()
    shutil.copy2(ROOT / "bin/omarchy-bluetooth-service", work6 / "bin/omarchy-bluetooth-service")
    teardown_log = work6 / "teardown.log"
    teardown_helper = work6 / "scripts/bluetooth-device-action"
    teardown_helper.write_text('''#!/bin/bash
printf 'start:%s\\n' "$1" >> "$BT_TEARDOWN_LOG"
child=
trap 'trap ":" INT TERM HUP; if [[ -n $child ]]; then kill "$child" 2>/dev/null; wait "$child" 2>/dev/null; fi; sleep .15; printf "cleanup:%s\\n" "$1" >> "$BT_TEARDOWN_LOG"; exit 130' TERM INT HUP
sleep .6 &
child=$!
wait "$child"
printf 'end:%s\\n' "$1" >> "$BT_TEARDOWN_LOG"
''')
    teardown_helper.chmod(0o755)
    teardown_qml = '''import QtQuick
import Quickshell

ShellRoot {
  id: harness
  property var serviceInstance: null
  property bool destroyedService: false

  Component {
    id: serviceComp
    Service {
      onReadyChanged: {
        if (!ready || harness.destroyedService) return
        if (!startDeviceAction("connect", "00:11:22:33:44:55", "connecting")) {
          console.error("Could not start connect action before teardown")
          Qt.exit(1)
        }
      }
    }
  }

  Component.onCompleted: {
    serviceInstance = serviceComp.createObject(harness)
  }

  Timer {
    interval: 20
    repeat: true
    running: !harness.destroyedService
    onTriggered: {
      if (harness.serviceInstance && harness.serviceInstance.ready
          && Object.keys(harness.serviceInstance.deviceActions).length > 0) {
        // Give the helper a moment to spawn before destroying Service.
        destroyDelay.start()
        running = false
      }
    }
  }
  Timer {
    id: destroyDelay
    interval: 120
    onTriggered: {
      harness.destroyedService = true
      harness.serviceInstance.destroy()
      harness.serviceInstance = null
      console.info("PASS: service teardown requested")
      quitDelay.start()
    }
  }
  Timer {
    id: quitDelay
    interval: 50
    onTriggered: Qt.quit()
  }
  Timer { interval: 8000; running: true; onTriggered: Qt.exit(1) }
}
'''
    for run_index in range(3):
        teardown_log.write_text("")
        run_quickshell(work6, teardown_qml, "PASS: service teardown requested",
                       env_extra={"BT_TEARDOWN_LOG": str(teardown_log)})
        deadline = time.monotonic() + 3
        while "cleanup:connect" not in teardown_log.read_text():
            assert time.monotonic() < deadline, (run_index, teardown_log.read_text())
            time.sleep(0.02)
        time.sleep(0.7)
        events = teardown_log.read_text().splitlines()
        assert events == ["start:connect", "cleanup:connect"], (run_index, events)
    print("PASS: service destruction stops in-flight helper cleanly across teardown runs")

# 7. Audit regression checks: alias reconciliation loop/clobber protection, policy
#    busy guard, profile pending timeout during busy command, unnamed rename reset,
#    multi-row menu ownership, and queued replacement failure clearing.
audit_fixes_qml = r'''
import QtQuick
import Quickshell
import "Model.js" as Model

ShellRoot {
  id: harness
  function check(cond, msg) {
    if (cond) return true
    console.error("FAIL:", msg)
    Qt.exit(1)
    return false
  }

  QtObject {
    id: devRenamed
    property string address: "00:11:22:33:44:55"
    property string dbusPath: "/org/bluez/hci0/dev_00_11_22_33_44_55"
    property string name: "BlueZ Alias"
    property string deviceName: "HW Model"
    property bool connected: true
    property bool paired: true
    property bool bonded: true
    property bool trusted: true
    property bool blocked: false
    property bool wakeAllowed: false
  }
  QtObject {
    id: devLongAlias
    property string address: "11:22:33:44:55:66"
    property string dbusPath: "/org/bluez/hci0/dev_11_22_33_44_55_66"
    property string name: "A".repeat(95)
    property string deviceName: "HW Long"
    property bool connected: true
    property bool paired: true
    property bool bonded: true
    property bool trusted: true
    property bool blocked: false
    property bool wakeAllowed: false
  }
  QtObject {
    id: devUnnamed
    property string address: "22:33:44:55:66:77"
    property string dbusPath: "/org/bluez/hci0/dev_22_33_44_55_66_77"
    property string name: "Custom Name"
    property string deviceName: ""
    property bool connected: true
    property bool paired: true
    property bool bonded: true
    property bool trusted: true
    property bool blocked: false
    property bool wakeAllowed: false
  }

  Item {
    id: root
    property bool destroying: false
    property bool opened: true
    property var devices: [devRenamed, devLongAlias, devUnnamed]
    property var connectedDevices: [devRenamed, devLongAlias, devUnnamed]
    property var bluetoothService: fakeService
    property bool audioControlInstalled: true
    property var audioControlAliases: ({ "bluez_output.00_11_22_33_44_55.1": "Companion Label" })
    property string deviceDetailsAddress: devUnnamed.address
    property string deviceDetailsPath: devUnnamed.dbusPath
    readonly property var deviceDetailsRow: {
      var dev = deviceByIdentity(deviceDetailsAddress, deviceDetailsPath)
      return dev ? Model.deviceRow(dev) : null
    }
    property bool deviceDetailsControlsBusy: false
    property bool audioPolicyPreferenceBusy: pendingAudioPolicy !== null
    property var pendingAudioPolicy: null
    property var pendingDeviceProperty: null
    property int devicePropertySequence: 0
    property string devicePropertyError: ""
    property var audioPreferences: Model.parseAudioPreferences("")
    property var pendingAudioProfile: ({ address: "001122334455", profile: "headset", id: 1 })
    property string audioProfileSetError: ""
    property bool audioProfileCommandBusy: true
    property bool audioProfileMenuOpen: false
    property var audioProfileMenuOwner: null
    property var aliasCalls: []
    property var policyRequests: []
    property var propertyRequests: []

    QtObject {
      id: audioControlService
      property string script: "__ALIAS_PROBE__"
    }
    QtObject {
      id: fakeService
      property bool ready: true
      function request(method, params, cb) {
        if (method === "policy.set") root.policyRequests = root.policyRequests.concat([params])
        else if (method === "device.property") {
          root.propertyRequests = root.propertyRequests.concat([params])
          if (cb) cb({ outcome: "applied" }, null)
        }
        return "req-1"
      }
    }
    QtObject {
      id: deviceDetailsView
      property string currentRename: ""
      function renameText() { return currentRename }
      function finishRename() {}
      function updateNameIfIdle() {}
    }
    QtObject { id: keyCatcher; function forceActiveFocus() {} }
    QtObject { id: audioPolicyPreferencesView; function reload() {} }
    QtObject {
      id: audioPolicyPreferenceProc
      property bool running: false
      property bool collecting: false
      property var command: []
      function prepare() {}
    }
    QtObject {
      id: devicePropertyProc
      property int operationId: 0
      property bool running: false
      property var command: []
      function prepare() {}
    }
    Timer { id: devicePropertyConfirmTimer; property int operationId: 0; interval: 4000 }
    __PENDING_TIMEOUT__

    function isAudioPolicyCoordinator() { return true }
    function bluetoothAudioSink(dev) {
      var mac = Model.normalizedAddress(dev.address)
      if (mac === "001122334455") return { name: "bluez_output.00_11_22_33_44_55.1" }
      if (mac === "112233445566") return { name: "bluez_output.11_22_33_44_55_66.1" }
      if (mac === "223344556677") return { name: "bluez_output.22_33_44_55_66_77.1" }
      return null
    }
    function bluetoothAudioSource(dev) {
      var mac = Model.normalizedAddress(dev.address)
      if (mac === "001122334455") return { name: "bluez_input.00_11_22_33_44_55.1" }
      return null
    }
    function deviceDisplayName(dev) { return dev ? dev.name : "" }
    function devicePropertyCommand() { return [] }
    function pluginScript(name) { return name }
    function cloneMap(m) { return Model.cloneMap(m) }
    function applyAudioPolicyOverride() {}
    function restorePanelFocus() {}

    __METHODS__
  }

  Service {
    id: realService
  }

  Component.onCompleted: {
    // 1. Companion alias wins and fills missing input node without clobbering existing sink alias,
    //    while >80-char BlueZ alias is skipped cleanly without looping.
    root.reconcileAudioControlAliases()

    // 2. Keyboard audio-policy stepping must obey deviceDetailsControlsBusy.
    root.deviceDetailsControlsBusy = true
    root.stepDeviceAudioPolicy(1)
    if (!harness.check(root.policyRequests.length === 0 && root.pendingAudioPolicy === null,
        "stepDeviceAudioPolicy bypassed deviceDetailsControlsBusy")) return
    root.deviceDetailsControlsBusy = false

    // 3. audioProfilePendingTimeout must not clear pendingAudioProfile while command is busy.
    audioProfilePendingTimeout.triggered()
    if (!harness.check(root.pendingAudioProfile !== null && root.audioProfileSetError === "",
        "audioProfilePendingTimeout cleared pending profile while command was still running")) return
    root.audioProfileCommandBusy = false
    audioProfilePendingTimeout.triggered()
    if (!harness.check(root.pendingAudioProfile === null && root.audioProfileSetError !== "",
        "audioProfilePendingTimeout did not fire after command completed")) return

    // 4. Rename validation rejects >160 UTF-8 bytes and bidi characters.
    deviceDetailsView.currentRename = "耳".repeat(60)
    root.commitDeviceRename()
    if (!harness.check(root.propertyRequests.length === 0 && root.devicePropertyError.indexOf("160 bytes") >= 0,
        "commitDeviceRename did not reject >160 UTF-8 bytes")) return
    deviceDetailsView.currentRename = "Headset\u202e"
    root.commitDeviceRename()
    if (!harness.check(root.propertyRequests.length === 0 && root.devicePropertyError.indexOf("control") >= 0,
        "commitDeviceRename did not reject bidi control character")) return

    // 5. Resetting alias on an unnamed device (deviceName === "") succeeds when BlueZ restores MAC,
    //    and subsequent alias reconciliation must NOT write that MAC back as a companion alias.
    deviceDetailsView.currentRename = ""
    root.commitDeviceRename()
    if (!harness.check(root.propertyRequests.length === 1 && root.pendingDeviceProperty !== null,
        "Unnamed device rename reset did not dispatch")) return
    devUnnamed.name = "22-33-44-55-66-77"
    root.confirmDevicePropertyIfReached()
    if (!harness.check(root.pendingDeviceProperty === null && root.devicePropertyError === "",
        "Unnamed device reset failed confirmation when BlueZ exposed MAC fallback")) return
    root.reconcileAudioControlAliases()

    // 5b. Explicit 81-160 char rename must clear a stale companion alias so the new BlueZ name wins.
    root.syncAudioControlAliases(devRenamed.address, "B".repeat(90), false)

    // 6. Multi-row audioProfileMenuOpen ownership prevents row A close from clobbering row B.
    var rowA = { id: "A" }
    var rowB = { id: "B" }
    root.setAudioProfileMenuOpen(rowA, true)
    root.setAudioProfileMenuOpen(rowB, true)
    root.setAudioProfileMenuOpen(rowA, false)
    if (!harness.check(root.audioProfileMenuOpen === true && root.audioProfileMenuOwner === rowB,
        "Closing row A clobbered row B's open profile menu")) return
    root.setAudioProfileMenuOpen(rowB, false)
    if (!harness.check(root.audioProfileMenuOpen === false,
        "Closing active menu owner did not clear audioProfileMenuOpen")) return

    // 7. Queueing a replacement connection clears stale error on the queued device.
    realService.deviceActions = {
      "001122334455": { action: "connect", address: "00:11:22:33:44:55", path: "", pending: "connecting", cancelled: false, requestId: "" }
    }
    realService.deviceActionResults = {
      "112233445566": { action: "connect", path: "", message: "Previous error", outcome: "rejected" }
    }
    realService.chooseDeviceConnection("connect", "11:22:33:44:55:66", "")
    if (!harness.check(!realService.deviceActionResults["112233445566"]
        && realService.queuedConnection !== null
        && realService.queuedConnection.address === "11:22:33:44:55:66",
        "Queued replacement did not clear stale failure for the target device")) return

    finishDelay.start()
  }

  Timer {
    id: finishDelay
    interval: 200
    onTriggered: {
      console.info("PASS: audit regression fixes verified in QML")
      Qt.quit()
    }
  }
  Timer { interval: 5000; running: true; onTriggered: Qt.exit(1) }
}
'''

with tempfile.TemporaryDirectory(prefix="bt-reg-audit-") as tmp7:
    work7 = Path(tmp7)
    stage_policy_sources(work7)
    shutil.copy2(ROOT / "Service.qml", work7 / "Service.qml")
    alias_calls_log = work7 / "alias-calls.log"
    alias_probe = work7 / "alias-probe"
    alias_probe.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"{alias_calls_log}\"\n")
    alias_probe.chmod(0o755)
    pending_timeout_block = panel_block(
        r"^  Timer \{\n    id: audioProfilePendingTimeout\n.*?^  \}",
        "audioProfilePendingTimeout",
    )
    rendered_audit = (
        audit_fixes_qml
        .replace("__ALIAS_PROBE__", str(alias_probe))
        .replace("__PENDING_TIMEOUT__", pending_timeout_block)
        .replace("__METHODS__", "\n".join(panel_method(m) for m in (
            "deviceByPath", "deviceByAddress", "deviceByIdentity",
            "audioControlAliasFor", "syncAudioControlAliases", "reconcileAudioControlAliases",
            "deviceAudioPolicy", "setDeviceAudioPolicy", "stepDeviceAudioPolicy",
            "setAudioProfileMenuOpen", "sameDetailsTarget", "liveDeviceProperty",
            "updateDeviceProperty", "finishDeviceProperty", "commitDeviceRename",
            "confirmDeviceProperty", "confirmDevicePropertyIfReached",
        )))
    )
    run_quickshell(work7, rendered_audit, "PASS: audit regression fixes verified in QML")
    alias_lines = alias_calls_log.read_text().splitlines() if alias_calls_log.exists() else []
    assert sorted(alias_lines) == sorted([
        "set-alias bluez_input.00_11_22_33_44_55.1 Companion Label",
        "set-alias bluez_output.22_33_44_55_66_77.1 Custom Name",
        "set-alias bluez_input.00_11_22_33_44_55.1 Companion Label",
        "set-alias bluez_output.00_11_22_33_44_55.1 ",
    ]), alias_lines
    print("PASS: alias reconciliation preserves companion aliases and skips oversized names")

# 8. Real Panel.qml startup and teardown with null bar -> scoped PluginBarApi / PluginShellApi
#    must emit no QML TypeErrors or "Unable to assign [undefined]" warnings (Issue #9).
with tempfile.TemporaryDirectory(prefix="bt-reg-startup-") as tmp8:
    work8 = Path(tmp8)
    shell8 = Path(os.environ.get("AUDIO_TEST_OMARCHY_SHELL", "/usr/share/omarchy/shell"))
    for name in ("Commons", "services"):
        (work8 / name).symlink_to(shell8 / name, target_is_directory=True)
    ui8 = work8 / "Ui"
    ui8.mkdir()
    for entry in (shell8 / "Ui").iterdir():
        if entry.name == "KeyboardPanel.qml":
            continue
        (ui8 / entry.name).symlink_to(entry)
    (ui8 / "KeyboardPanel.qml").write_text(
        "import QtQuick\n"
        "Item {\n"
        "  property var anchorItem: null\n"
        "  property var owner: null\n"
        "  property var bar: null\n"
        "  property bool open: false\n"
        "  property var focusTarget: null\n"
        "  property real contentWidth: 380\n"
        "  property real contentHeight: 300\n"
        "  function fittedContentWidth(v) { return v }\n"
        "  function fittedContentHeight(v) { return v }\n"
        "}\n"
    )
    startup_qml = f'''import QtQuick
import QtQuick.Window
import Quickshell
import qs.Ui
import qs.services

ShellRoot {{
  id: harness
  property var widget: null
  PluginShellApi {{
    id: shellApi
    pluginId: "ssupt.bluetooth-audio"
    _serviceLookup: function(id) {{ return undefined }}
  }}
  PluginBarApi {{
    id: barApi
    pluginId: "ssupt.bluetooth-audio"
    moduleName: "omarchy.bluetooth"
    shell: shellApi
    foreground: "#ffffff"
    barForeground: "#ffffff"
    background: "#000000"
    urgent: "#ff0000"
    fontFamily: "sans-serif"
  }}
  Window {{
    id: win
    width: 400; height: 400; visible: true
    Item {{ id: host; anchors.fill: parent }}
  }}
  Component.onCompleted: {{
    var comp = Qt.createComponent("{ROOT.as_uri()}/Panel.qml")
    if (comp.status !== Component.Ready) {{
      console.error(comp.errorString()); Qt.exit(1); return
    }}
    widget = comp.createObject(host, {{ moduleName: "omarchy.bluetooth" }})
    if (!widget) {{
      console.error(comp.errorString()); Qt.exit(1); return
    }}
    attachTimer.start()
  }}
  Timer {{
    id: attachTimer
    interval: 150
    onTriggered: {{
      widget.bar = barApi
      if (widget.bluetoothService !== null) {{
        console.error("Expected null bluetoothService when serviceFor returns undefined")
        Qt.exit(1)
        return
      }}
      quitTimer.start()
    }}
  }}
  Timer {{
    id: quitTimer
    interval: 250
    onTriggered: {{
      console.info("PASS: real Panel.qml starts cleanly with null bar and scoped PluginBarApi")
      Qt.quit()
    }}
  }}
  Timer {{ interval: 5000; running: true; onTriggered: Qt.exit(1) }}
}}
'''
    probe8 = work8 / "Probe.qml"
    probe8.write_text(startup_qml)
    env8 = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                XDG_RUNTIME_DIR=str(work8), XDG_CONFIG_HOME=str(work8 / "config"),
                XDG_STATE_HOME=str(work8 / "state"), XDG_CACHE_HOME=str(work8 / "cache"),
                DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + str(work8 / "absent-bus"))
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE", "QT_QPA_PLATFORMTHEME"):
        env8.pop(key, None)
    res8 = subprocess.run(["quickshell", "-p", str(probe8), "--no-color"],
                          env=env8, capture_output=True, text=True, timeout=15)
    out8 = res8.stdout + res8.stderr
    assert res8.returncode == 0 and "PASS: real Panel.qml starts cleanly" in out8, out8
    plugin_warnings = [
        line for line in out8.splitlines()
        if "WARN scene:" in line and (str(ROOT) in line or ".qml[" in line)
    ]
    assert not plugin_warnings, plugin_warnings
    assert not any(err in out8 for err in (
        "Cannot call method", "TypeError:", "ReferenceError:", "Unable to assign [undefined]",
    )), out8
    print("PASS: real Panel.qml starts cleanly with null bar and scoped PluginBarApi")
