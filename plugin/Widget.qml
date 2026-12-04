import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "roubilibo.zapfastplus-widget"

  readonly property string pluginDir:
    Quickshell.env("HOME") + "/.config/omarchy/plugins/roubilibo.zapfastplus-widget"
  readonly property string toggleScript: root.pluginDir + "/plugin/hypr/toggle-zapfast"
  readonly property string closeScript: root.pluginDir + "/plugin/hypr/close-zapfast"
  readonly property string restartScript: root.pluginDir + "/plugin/hypr/restart-zapfast"
  property bool zapfastRunning: false
  property string unreadBadge: ""
  property bool launcherEntrySeen: false
  property bool popupOpen: false

  implicitWidth: Style.bar.statusSlot
  implicitHeight: barSize

  function refresh() {
    if (!unreadProc.running) unreadProc.running = true
  }

  function runAction(script) {
    actionProc.command = [script]
    actionProc.running = true
    root.popupOpen = false
  }

  function triggerPress(button) {
    if (button !== Qt.LeftButton) return
    toggleProc.command = [root.toggleScript]
    toggleProc.running = true
  }

  function close() { root.popupOpen = false }

  Component.onCompleted: root.refresh()

  Timer {
    interval: 3000
    running: true
    repeat: true
    triggeredOnStart: true
    onTriggered: root.refresh()
  }

  Process {
    id: unreadProc
    command: ["python3", root.pluginDir + "/scripts/read_unread_badge.py"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          const status = JSON.parse(text.trim())
          root.zapfastRunning = status.running === true
          if (!root.zapfastRunning) {
            root.unreadBadge = ""
            root.launcherEntrySeen = false
          } else if (!root.launcherEntrySeen) {
            root.unreadBadge = /^(?:[1-9]|9\+)$/.test(status.badge) ? status.badge : ""
          }
        } catch (error) {
          root.zapfastRunning = false
          root.unreadBadge = ""
          root.launcherEntrySeen = false
        }
      }
    }
  }

  Timer {
    id: launcherEntryRestartTimer
    interval: 3000
    repeat: false
    onTriggered: if (!launcherEntryProc.running) launcherEntryProc.running = true
  }

  Process {
    id: launcherEntryProc
    running: true
    command: ["python3", root.pluginDir + "/scripts/read_unread_badge.py", "--monitor-launcher-entry"]
    onRunningChanged: {
      if (running) launcherEntryRestartTimer.stop()
      else {
        root.launcherEntrySeen = false
        launcherEntryRestartTimer.start()
      }
    }

    stdout: SplitParser {
      onRead: function(line) {
        if (line.length > 16 * 1024) return
        try {
          const msg = JSON.parse(line)
          if (!msg.payload || !msg.payload.data || msg.payload.data[0] !== "application://zapfast.desktop") return

          const props = msg.payload.data[1] || {}
          const visible = props["count-visible"] ? props["count-visible"].data === true : false
          const count = (visible && props.count) ? Number(props.count.data) : 0
          if (!isFinite(count) || count < 0 || Math.floor(count) !== count) return

          root.launcherEntrySeen = true
          root.unreadBadge = count > 99 ? "99+" : count > 0 ? String(count) : ""
        } catch (error) {}
      }
    }
  }

  Process { id: toggleProc }
  Process { id: actionProc }

  Text {
    anchors.centerIn: parent
    width: 16
    height: 16
    text: "\uf232"
    color: root.zapfastRunning ? "#00E676" : Color.foreground
    font.family: "Font Awesome 7 Brands"
    font.pixelSize: 13
    textFormat: Text.PlainText
    renderType: Text.NativeRendering
    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
  }

  Rectangle {
    visible: root.unreadBadge.length > 0
    x: (parent.width - 16) / 2 + 8
    y: (parent.height - 16) / 2 - 2
    width: root.unreadBadge.length >= 3 ? 18 : root.unreadBadge.length === 2 ? 15 : 10
    height: 10
    radius: 5
    color: "#f72525"
    z: 1

    Text {
      anchors.centerIn: parent
      anchors.verticalCenterOffset: 1
      text: root.unreadBadge
      textFormat: Text.PlainText
      color: "#ffffff"
      font.family: Style.font.menuFamily
      font.pixelSize: root.unreadBadge.length >= 3 ? 7 : root.unreadBadge.length === 2 ? 8 : 9
      font.bold: true
      horizontalAlignment: Text.AlignHCenter
      verticalAlignment: Text.AlignVCenter
    }
  }

  MouseArea {
    anchors.fill: parent
    acceptedButtons: Qt.RightButton
    onClicked: function(mouse) {
      root.popupOpen = true
    }
  }

  PopupCard {
    id: popup
    anchorItem: root
    bar: root.bar
    owner: root
    open: root.popupOpen
    contentWidth: popup.fittedContentWidth(Style.space(300))
    contentHeight: popup.fittedContentHeight(menuColumn.implicitHeight)

    Column {
      id: menuColumn
      width: parent.width
      spacing: Style.space(8)

      Text {
        width: parent.width
        text: "ZapFast Plus"
        textFormat: Text.PlainText
        color: Color.popups.text
        font.family: Style.font.menuFamily
        font.pixelSize: Style.font.subtitle
        font.bold: true
      }

      Rectangle {
        width: parent.width
        height: Style.spacing.hairline
        color: Util.alpha(Color.popups.border, 0.5)
      }

      Rectangle {
        width: parent.width
        height: Style.spacing.popupRowHeight
        radius: Style.cornerRadius
        color: closeMouse.containsMouse ? Color.menu.selectedBackground : "transparent"

        Text {
          anchors.left: parent.left
          anchors.leftMargin: Style.spacing.controlPaddingX
          anchors.verticalCenter: parent.verticalCenter
          text: "󰆴"
          textFormat: Text.PlainText
          color: closeMouse.containsMouse ? Color.menu.selectedText : Color.popups.text
          font.family: Style.font.menuFamily
          font.pixelSize: Style.font.body
        }

        Text {
          anchors.left: parent.left
          anchors.leftMargin: Style.spacing.controlPaddingX + Style.space(24)
          anchors.verticalCenter: parent.verticalCenter
          text: "Close WhatsApp"
          textFormat: Text.PlainText
          color: closeMouse.containsMouse ? Color.menu.selectedText : Color.popups.text
          font.family: Style.font.menuFamily
          font.pixelSize: Style.font.body
        }

        MouseArea {
          id: closeMouse
          anchors.fill: parent
          hoverEnabled: true
          onClicked: root.runAction(root.closeScript)
        }
      }

      Rectangle {
        width: parent.width
        height: Style.spacing.popupRowHeight
        radius: Style.cornerRadius
        color: restartMouse.containsMouse ? Color.menu.selectedBackground : "transparent"

        Text {
          anchors.left: parent.left
          anchors.leftMargin: Style.spacing.controlPaddingX
          anchors.verticalCenter: parent.verticalCenter
          text: "󰑐"
          textFormat: Text.PlainText
          color: restartMouse.containsMouse ? Color.menu.selectedText : Color.popups.text
          font.family: Style.font.menuFamily
          font.pixelSize: Style.font.body
        }

        Text {
          anchors.left: parent.left
          anchors.leftMargin: Style.spacing.controlPaddingX + Style.space(24)
          anchors.verticalCenter: parent.verticalCenter
          text: "Restart WhatsApp"
          textFormat: Text.PlainText
          color: restartMouse.containsMouse ? Color.menu.selectedText : Color.popups.text
          font.family: Style.font.menuFamily
          font.pixelSize: Style.font.body
        }

        MouseArea {
          id: restartMouse
          anchors.fill: parent
          hoverEnabled: true
          onClicked: root.runAction(root.restartScript)
        }
      }
    }
  }
}
