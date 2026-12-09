pragma Singleton
import QtQuick
import Quickshell.Io

Item {
  id: bridge
  property var status: ({})
  property bool checking: false
  property bool destroying: false
  readonly property bool enabled: status.enabled === true
  readonly property bool disabled: status.enabled === false
  readonly property bool ready: status.ready === true
  readonly property var capabilities: status.capabilities || []
  readonly property bool manualAudioBusy: selection.busy
  readonly property string manualAudioError: selection.error
  readonly property string script: decodeURIComponent(
    String(Qt.resolvedUrl("scripts/audio-control-bridge")).replace(/^file:\/\//, ""))

  function request(method, params, callback) {
    return run([method, JSON.stringify(params)], callback)
  }

  function selectDeviceAudio(address, output, input) {
    return selection.select(output, input)
  }

  function run(args, callback) {
    if (destroying) {
      if (callback) callback(null, {
        code: "bridge_failed", outcome: "rejected",
        message: "Audio bridge is shutting down"
      })
      return null
    }
    var child = command.createObject(bridge, {
      command: [script].concat(args), callback: callback
    })
    child.running = true
    Qt.callLater(function() {
      if (!child || child.running || child.exited || child.finished) return
      child.exitCode = -1
      child.exited = true
      child.collected = true
      child.finish()
    })
    return child
  }

  function refresh() {
    if (checking || destroying) return
    checking = true
    run(["status"], function(result, failure) {
      bridge.status = failure ? ({}) : result
      bridge.checking = false
    })
  }

  Component.onDestruction: {
    destroying = true
    pollTimer.stop()
  }

  Timer {
    id: pollTimer
    interval: bridge && bridge.disabled ? 30000 : 5000
    running: true
    repeat: true
    triggeredOnStart: true
    onTriggered: if (bridge) bridge.refresh()
  }

  ManualAudioSelection {
    id: selection
    transport: bridge
  }

  Component {
    id: command
    Process {
      id: process
      property var callback
      property bool started: false
      property bool collected: false
      property bool exited: false
      property bool finished: false
      property int exitCode: 0

      function finish() {
        if (finished || !collected || !exited) return
        finished = true
        timeoutTimer.stop()
        if (running) running = false
        var reply = null
        try {
          if (exitCode === 0) reply = JSON.parse(output.text)
        } catch (_error) {}
        var didStart = started
        var cb = callback
        callback = null
        destroy()
        if (!cb || bridge.destroying) return
        if (reply && (reply.error || reply.result)) {
          cb(reply.result || null, reply.error || null)
          return
        }
        if (!didStart) {
          cb(null, {
            code: "not_ready", outcome: "rejected",
            message: "Audio service is unavailable"
          })
          return
        }
        cb(null, {
          code: "bridge_failed", outcome: "unknown",
          message: "Audio service did not confirm the change"
        })
      }

      property Timer timeoutTimer: Timer {
        interval: 40000
        onTriggered: {
          process.exitCode = -1
          process.exited = true
          process.collected = true
          process.finish()
        }
      }

      onStarted: {
        started = true
        timeoutTimer.restart()
      }
      Component.onDestruction: timeoutTimer.stop()

      stdout: StdioCollector {
        id: output
        onStreamFinished: {
          process.collected = true
          process.finish()
        }
      }
      onRunningChanged: {
        if (!running && !exited && !finished) {
          Qt.callLater(function() {
            if (!process || process.running || process.exited || process.finished) return
            process.exitCode = -1
            process.exited = true
            process.collected = true
            process.finish()
          })
        }
      }
      onExited: function(code) {
        exitCode = code
        exited = true
        finish()
      }
    }
  }
}
