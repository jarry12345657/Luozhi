import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: Math.min(908, Screen.desktopAvailableWidth - 24)
    height: Math.min(652, Screen.desktopAvailableHeight - 36)
    minimumWidth: 704
    minimumHeight: 470
    visible: false
    color: "#ffffff"
    title: backend.brand + "  ·  " + backend.english
    font.family: "Microsoft YaHei UI"
    font.pixelSize: 14
    property int page: 0
    property var pages: ["语音输入", "历史记录", "个人词典", "快捷键", "处理结果"]
    property color ink: "#172d2b"
    property color teal: "#146354"
    property color muted: "#6a7975"
    property color line: "#e6ebe9"
    property real level: 0
    property bool testing: false
    property var historyList: []
    property var selected: ({})
    property string notice: ""
    property string resultText: ""
    property string glossaryText: ""
    property bool edited: false
    property int navWidth: width < 800 ? 178 : 210

    onClosing: function(close) { close.accepted = false; win.hide(); endTest() }
    Shortcut { sequence: "Escape"; onActivated: win.close() }
    function endTest() {
        if (testing) backend.meter(-2)
        testing = false
        level = 0
    }
    function navigate(next) {
        endTest()
        notice = ""
        if (next === 1) {
            historyList = backend.history()
            selected = historyList[0] || {}
        }
        if (next === 2 && !edited) glossaryText = backend.glossary()
        page = next
    }
    function present(next, content) {
        resultText = content
        navigate(next)
        showNormal()
        raise()
        requestActivate()
    }
    function notify(message) { notice = message; clearNotice.restart() }
    Timer { id: clearNotice; interval: 2800; onTriggered: win.notice = "" }

    component LabelText: Text {
        font.family: "Microsoft YaHei UI"
        font.pixelSize: 14
        color: win.ink
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    component Glyph: Button {
        property string glyph
        property color tint: win.muted
        property int pixels: 18
        icon.source: "icons/" + glyph + ".svg"
        icon.width: pixels
        icon.height: pixels
        icon.color: tint
        display: AbstractButton.IconOnly
        padding: 0
        implicitWidth: pixels
        implicitHeight: pixels
        background: null
        enabled: false
    }
    component Action: Button {
        property string glyph: ""
        property bool primary: false
        property color tint: primary ? "#ffffff" : win.teal
        font.pixelSize: 13
        font.weight: Font.DemiBold
        leftPadding: 15
        rightPadding: 15
        implicitHeight: 36
        icon.source: glyph ? "icons/" + glyph + ".svg" : ""
        icon.width: 16
        icon.height: 16
        spacing: 7
        icon.color: tint
        palette.buttonText: tint
        background: Rectangle {
            radius: 7
            border.color: parent.primary ? "transparent" : "#c9dcd5"
            color: parent.primary ? (parent.hovered ? "#0d5547" : win.teal) : (parent.hovered ? "#eef6f2" : "#ffffff")
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
    component Rule: Rectangle { width: parent.width; height: 1; color: win.line }
    component Pick: ComboBox {
        id: cb
        implicitHeight: 36
        implicitWidth: 167
        font.pixelSize: 13
        leftPadding: 13
        rightPadding: 30
        contentItem: LabelText { text: cb.displayText; font.pixelSize: 13 }
        indicator: Glyph { glyph: "chevron-down"; pixels: 15; x: cb.width - 25; anchors.verticalCenter: parent.verticalCenter }
        background: Rectangle { color: "#fff"; radius: 6; border.color: cb.hovered ? win.teal : "#dbe3df" }
        delegate: ItemDelegate {
            width: cb.width
            height: 33
            text: modelData
            font.pixelSize: 13
            highlighted: index === cb.highlightedIndex
        }
        palette.highlight: "#d9eee6"
        palette.highlightedText: win.teal
    }
    component Toggle: Switch {
        id: sw
        padding: 0
        implicitHeight: 28
        implicitWidth: 40
        indicator: Rectangle {
            y: 3
            width: 40
            height: 22
            radius: 11
            color: sw.checked ? win.teal : "#c7cfcd"
            Rectangle {
                width: 16
                height: 16
                radius: 8
                x: sw.checked ? 21 : 3
                y: 3
                color: "#fff"
                Behavior on x { NumberAnimation { duration: 130 } }
            }
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
    component Setting: RowLayout {
        property string label
        property string glyph
        width: parent.width
        height: 54
        spacing: 12
        Glyph { glyph: parent.glyph; pixels: 17 }
        LabelText { Layout.fillWidth: true; text: parent.label }
    }

    Rectangle {
        width: win.navWidth
        height: parent.height
        color: "#f4f6f3"
        Image {
            width: parent.width
            height: width * 1.5
            anchors.bottom: parent.bottom
            source: "landscape.png"
            mipmap: true
            Rectangle {
                width: parent.width
                height: 76
                gradient: Gradient {
                    GradientStop { position: 0; color: "#f4f6f3" }
                    GradientStop { position: 1; color: "#00f4f6f3" }
                }
            }
        }
        Row {
            x: 25; y: 30; spacing: 10
            Image {
                width: 49; height: 49
                source: "luozhi.svg"; sourceSize: Qt.size(196, 196)
                mipmap: true
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                LabelText { text: backend.brand; font.family: "STKaiti"; font.pixelSize: 26; font.bold: true; height: 24 }
                LabelText { text: backend.english; font.family: "Georgia"; font.pixelSize: 13; color: "#677972"; height: 15 }
            }
        }
        Column {
            y: 116; x: 15; width: parent.width - 30; spacing: 6
            Repeater {
                model: ["mic", "history", "book-open", "keyboard"]
                Button {
                    id: nav
                    required property int index
                    required property string modelData
                    width: parent.width
                    height: 44
                    onClicked: win.navigate(index)
                    property bool current: win.page === index
                    background: Rectangle {
                        radius: 7
                        color: nav.current ? "#dcece5" : nav.hovered ? "#e8efeb" : "transparent"
                    }
                    contentItem: Row {
                        leftPadding: 12
                        spacing: 13
                        Glyph { glyph: nav.modelData; anchors.verticalCenter: parent.verticalCenter; tint: nav.current ? win.teal : "#566764" }
                        LabelText {
                            anchors.verticalCenter: parent.verticalCenter
                            text: win.pages[nav.index]
                            color: nav.current ? win.teal : "#354541"
                            font.bold: nav.current
                        }
                    }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                }
            }
        }
        Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: "#e7ebe7" }
    }
    Item {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; leftMargin: win.navWidth + 36; rightMargin: 36 }
        RowLayout {
            id: titleRow
            width: parent.width
            y: 27; height: 37
            LabelText { text: win.pages[win.page]; font.pixelSize: 23; font.bold: true; Layout.fillWidth: true }
            Row {
                visible: win.page === 0
                spacing: 7
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 4; color: "#369b78" }
                LabelText { text: "听写待命"; font.pixelSize: 12; color: win.muted }
                Rectangle {
                    height: 23; width: shortcut.implicitWidth + 16; radius: 5
                    color: "#f6f8f7"; border.color: "#dee6e2"
                    LabelText { id: shortcut; text: backend.shortcut; font.pixelSize: 12; anchors.centerIn: parent }
                }
            }
        }
        Loader {
            id: loader
            anchors { left: parent.left; right: parent.right; top: titleRow.bottom; topMargin: 19; bottom: parent.bottom; bottomMargin: 20 }
            sourceComponent: [settings, history, dictionary, hotkeys, result][win.page]
        }
        Rectangle {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 67 }
            visible: win.notice !== ""
            width: feedback.implicitWidth + 28
            height: 35
            color: "#203b35"
            radius: 6
            LabelText { id: feedback; text: win.notice; anchors.centerIn: parent; color: "#fff"; font.pixelSize: 13 }
        }
    }
    Component {
        id: settings
        Item {
            Flickable {
                anchors { fill: parent; bottomMargin: 55 }
                contentHeight: content.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: parent.contentHeight > parent.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
                Column {
                    id: content
                    width: parent.width
                    Rectangle {
                        width: parent.width; height: 122; radius: 8
                        color: "#f5f9f7"; border.color: "#deebe5"
                        RowLayout {
                            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
                            spacing: 12
                            Glyph { glyph: "mic"; tint: win.teal; pixels: 20 }
                            Pick {
                                id: device
                                Layout.fillWidth: true
                                model: backend.devices
                                currentIndex: backend.deviceIndex
                                leftPadding: 0
                                background: null
                                onActivated: win.endTest()
                            }
                            Action {
                                text: win.testing ? "停止试音" : "麦克风试音"
                                glyph: win.testing ? "square" : "audio-lines"
                                onClicked: {
                                    if (win.testing) win.endTest()
                                    else if (backend.meter(device.currentIndex)) win.testing = true
                                    else win.notify("麦克风忙或不可用")
                                }
                            }
                        }
                        Row {
                            anchors { left: parent.left; leftMargin: 20; right: parent.right; rightMargin: 20; bottom: parent.bottom; bottomMargin: 16 }
                            height: 42; spacing: 3
                            Repeater {
                                model: Math.floor(parent.width / 6)
                                Rectangle {
                                    required property int index
                                    width: 3; radius: 1.5
                                    anchors.verticalCenter: parent.verticalCenter
                                    height: 4 + (win.testing ? 34 * win.level * (0.2 + 0.8 * Math.abs(Math.sin(index*2.33) * Math.sin(index*0.15))) : 0)
                                    color: win.testing ? "#267e67" : "#b6d1c7"
                                    Behavior on height { NumberAnimation { duration: 70 } }
                                }
                            }
                        }
                    }
                    Item { width: 1; height: 11 }
                    Setting {
                        label: "输出风格"; glyph: "sliders-horizontal"
                        Pick { id: style; model: backend.styles; currentIndex: backend.styleIndex }
                    }
                    Rule {}
                    Setting {
                        label: "翻译目标"; glyph: "languages"
                        Pick { id: language; model: backend.languages; currentIndex: backend.languageIndex }
                    }
                    Rule {}
                    Setting {
                        label: "保存本地历史"; glyph: "history"
                        Pick {
                            id: days
                            model: backend.retention; currentIndex: backend.daysIndex
                            visible: keepHistory.checked; implicitWidth: 105
                        }
                        Toggle { id: keepHistory; checked: backend.keepHistory }
                    }
                    Rule {}
                    Setting {
                        label: "保存录音与诊断"; glyph: "file-text"
                        Toggle { id: keepAudio; checked: backend.keepAudio }
                    }
                    Rule {}
                    Setting {
                        label: "自动粘贴到原窗口"; glyph: "copy"
                        Toggle { id: paste; checked: backend.paste }
                    }
                    Rule {}
                    RowLayout {
                        width: parent.width; height: 61; spacing: 10
                        Glyph { glyph: "cloud"; pixels: 17 }
                        LabelText { text: "语音识别"; font.pixelSize: 12; color: win.muted }
                        LabelText { text: backend.asr; font.pixelSize: 13; Layout.fillWidth: true }
                        LabelText { text: "文字整理"; font.pixelSize: 12; color: win.muted }
                        LabelText { text: backend.llm; font.pixelSize: 13; Layout.fillWidth: true }
                    }
                }
            }
            Rule { anchors.bottom: parent.bottom; anchors.bottomMargin: 53 }
            Action {
                anchors { right: parent.right; bottom: parent.bottom }
                text: "保存设置"; primary: true; glyph: "check"
                onClicked: {
                    win.endTest()
                    win.notify(backend.save(device.currentIndex, style.currentIndex, language.currentIndex,
                        days.currentIndex, keepHistory.checked, keepAudio.checked, paste.checked))
                }
            }
        }
    }

    Component {
        id: history
        ColumnLayout {
            spacing: 12
            RowLayout {
                Layout.fillWidth: true; spacing: 14
                Pick {
                    Layout.fillWidth: true
                    model: win.historyList.map(function(v) { return v.label })
                    onActivated: win.selected = win.historyList[currentIndex]
                }
                LabelText { text: win.selected.time || ""; color: win.muted; font.pixelSize: 12 }
            }
            Repeater {
                model: ["整理结果", "原始识别"]
                ColumnLayout {
                    required property int index
                    required property string modelData
                    spacing: 9
                    LabelText { text: modelData; font.bold: true; color: index === 0 ? win.teal : win.muted }
                    ScrollView {
                        Layout.fillHeight: true; Layout.fillWidth: true
                        TextArea {
                            readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                            padding: 16; color: win.ink; font.pixelSize: 15
                            text: (index === 0 ? win.selected.refined : win.selected.raw) || "暂无内容"
                            background: Rectangle { radius: 7; color: index === 0 ? "#f2f8f5" : "#f6f7f7" }
                        }
                    }
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Action { glyph: "rotate-ccw"; text: "重新整理"; enabled: !!win.selected.raw; onClicked: backend.retry(win.selected.id) }
                Action { glyph: "copy"; text: "复制结果"; primary: true; enabled: !!win.selected.refined; onClicked: win.notify(backend.copy(win.selected.refined)) }
            }
        }
    }
    Component {
        id: hotkeys
        ListView {
            clip: true
            model: backend.keys
            delegate: Item {
                required property var modelData
                width: ListView.view.width; height: 61
                LabelText { text: modelData.label; anchors.verticalCenter: parent.verticalCenter }
                Row {
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    spacing: 6
                    Repeater {
                        model: modelData.value.split(" + ")
                        Rectangle {
                            width: keyText.implicitWidth + 22; height: 32; radius: 6; border.color: "#dae3df"; color: "#f7faf8"
                            LabelText { id: keyText; anchors.centerIn: parent; text: modelData; font.pixelSize: 13 }
                        }
                    }
                }
                Rule { anchors.bottom: parent.bottom }
            }
        }
    }
    Component {
        id: dictionary
        ColumnLayout {
            spacing: 15
            LabelText { text: "常用词与替换规则"; color: win.muted }
            ScrollView {
                Layout.fillWidth: true; Layout.fillHeight: true
                TextArea {
                    id: editor
                    text: win.glossaryText
                    selectByMouse: true; padding: 15; wrapMode: TextEdit.Wrap
                    color: win.ink; font.pixelSize: 15
                    placeholderText: "派森=Python"
                    onTextChanged: if (activeFocus) { win.edited = true; win.glossaryText = text }
                    background: Rectangle { border.color: "#d8e2dc"; radius: 7 }
                }
            }
            Action {
                Layout.alignment: Qt.AlignRight; text: "保存词典"; primary: true; glyph: "check"
                onClicked: {
                    if (backend.saveGlossary(editor.text)) { win.edited = false; win.notify("已保存词典") }
                    else win.notify("暂时无法保存")
                }
            }
        }
    }
    Component {
        id: result
        ColumnLayout {
            spacing: 16
            ScrollView {
                Layout.fillWidth: true; Layout.fillHeight: true
                TextArea {
                    text: win.resultText; selectByMouse: true; readOnly: true; wrapMode: TextEdit.Wrap
                    padding: 16; color: win.ink; font.pixelSize: 15
                    background: Rectangle { color: "#f3f7f5"; radius: 7 }
                }
            }
            Action { Layout.alignment: Qt.AlignRight; text: "复制结果"; primary: true; glyph: "copy"; onClicked: win.notify(backend.copy(win.resultText)) }
        }
    }
}
