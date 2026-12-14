import QtQuick
import QtQuick.Controls.Basic

Window {
    id: bar
    width: 320; height: 52
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    property string stateName: "ready"
    property string labelText: ""
    property string elapsed: "00:00"
    property var levels: []
    property bool recording: stateName === "recording"
    property bool busy: stateName === "processing"
    visible: stateName !== "ready"
    x: (Screen.width - width)/2
    y: Screen.desktopAvailableHeight - height - 34
    Rectangle {
        id: pill
        anchors.fill: parent; radius: 26; color: "#162c2a"
        border.color: "#344b47"
        DragHandler { onActiveChanged: if (active) bar.startSystemMove() }
        Button {
            x: 9; y: 9; width: 34; height: 34
            icon.source: "icons/" + (bar.recording ? "square" : bar.busy ? "audio-lines" : bar.stateName === "error" ? "x" : "check") + ".svg"
            icon.color: "#203431"; icon.width: 17; icon.height: 17
            enabled: bar.recording
            onClicked: backend.command("stop")
            background: Rectangle { radius: 17; color: bar.recording || bar.stateName === "error" ? "#ff987a" : "#83e1bf" }
            ToolTip.visible: hovered
            ToolTip.text: "结束听写"
        }
        Text {
            x: 55; height: parent.height; width: bar.recording || bar.busy ? 76 : 211
            verticalAlignment: Text.AlignVCenter; font.family: "Microsoft YaHei UI"
            font.pixelSize: 14; font.bold: true; color: "#f5faf8"
            elide: Text.ElideRight; text: bar.labelText
        }
        Row {
            x: 133; height: 34; y: 9; spacing: 2; visible: bar.recording
            Repeater {
                model: 21
                Rectangle {
                    width: 2; anchors.verticalCenter: parent.verticalCenter
                    color: "#8ae4bf"; radius: 1
                    height: 3 + 27 * (bar.levels[index] || 0)
                    Behavior on height { NumberAnimation { duration: 45 } }
                }
            }
        }
        Rectangle {
            x: 135; y: 24; height: 4; width: 78; radius: 2; color: "#526c64"; visible: bar.busy
            Rectangle {
                width: 26; height: 4; radius: 2; color: "#9fe2c1"
                SequentialAnimation on x {
                    running: bar.busy; loops: Animation.Infinite
                    NumberAnimation { from: 0; to: 52; duration: 580; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 52; to: 0; duration: 580; easing.type: Easing.InOutSine }
                }
            }
        }
        Text {
            x: 226; height: parent.height; verticalAlignment: Text.AlignVCenter
            font.family: "Consolas"; font.pixelSize: 14; color: "#e1eee9"
            text: bar.elapsed; visible: bar.recording || bar.busy
        }
        Rectangle { x: 274; y: 17; width: 1; height: 18; color: "#445f59" }
        Button {
            x: 277; y: 8; width: 36; height: 36
            icon.source: "icons/" + (bar.recording ? "x" : "settings-2") + ".svg"
            icon.color: "#dfe9e6"; icon.width: 17; icon.height: 17
            onClicked: backend.command(bar.recording ? "cancel" : "panel")
            ToolTip.visible: hovered
            ToolTip.text: bar.recording ? "取消录音" : "输入设置"
            background: Rectangle { radius: 18; color: parent.hovered ? "#40544b" : "transparent" }
        }
    }
}
