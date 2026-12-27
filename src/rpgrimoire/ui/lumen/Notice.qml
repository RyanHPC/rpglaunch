import QtQuick
import QtQuick.Controls

// A short screen: rename, a report or an error.
Rectangle {
    id: notice
    color: '#090811'
    property var info: ({})
    property bool motion: true
    property bool contrast: false
    property color accent: '#c5a5ff'
    property bool leaving: false
    property bool ready: false
    signal answer(int index, string text)
    function appear() {
        ready = true
        if (info.field) { field.text = info.value; field.focusInput(); field.input.selectAll() }
        else if (buttons.count) buttons.itemAt(buttons.count - 1).forceActiveFocus()
    }
    Keys.onEscapePressed: answer(-1, field.text)
    FontLoader { id: runes; source: 'Jersey.ttf' }
    Signal { anchors.fill: parent; opacity: .14 }
    Item {
        anchors.fill: parent; enabled: !notice.leaving
        opacity: notice.leaving ? 0 : notice.ready || !notice.motion ? 1 : 0
        Behavior on opacity { enabled: notice.motion; NumberAnimation { duration: notice.leaving ? 90 : 150 } }
        Text {
            id: title; x: 24; y: 16; width: parent.width - 48; textFormat: Text.PlainText; elide: Text.ElideRight
            text: notice.info.title || ''; color: notice.accent; font.family: runes.name; font.pixelSize: 32
        }
        Text {
            id: hint; x: 24; y: title.y + title.height + 6; width: parent.width - 48; textFormat: Text.PlainText
            wrapMode: Text.Wrap; maximumLineCount: 4; elide: Text.ElideRight
            text: notice.info.hint || ''; color: notice.contrast ? '#ffffff' : '#d5cdea'
            font.family: 'DejaVu Sans'; font.pixelSize: 14
        }
        Field {
            id: field; x: 24; y: hint.y + hint.height + 14; width: parent.width - 48
            visible: !!notice.info.field; accent: notice.accent
            input.activeFocusOnTab: visible
            onEntered: notice.answer(0, text)
        }
        ScrollView {
            x: 24; y: hint.y + hint.height + 12; width: parent.width - 48; height: parent.height - y - 72
            visible: !!notice.info.body; contentWidth: availableWidth
            TextArea {
                text: notice.info.body || ''; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                textFormat: TextEdit.PlainText; activeFocusOnTab: !!notice.info.body
                color: '#f5f0ff'; font.family: 'DejaVu Sans Mono'; font.pixelSize: 13
                background: Rectangle { color: '#1b1629'; border.width: parent.activeFocus ? 2 : 1
                                        border.color: parent.activeFocus ? '#ffffff' : '#5d4b80' }
            }
        }
        Row {
            anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 20; spacing: 10
            layoutDirection: Qt.RightToLeft
            Repeater {
                id: buttons
                model: notice.info.buttons || []
                Press {
                    required property string modelData
                    required property int index
                    label: modelData; family: runes.name; accent: notice.accent; framed: true
                    lit: index === 0; size: 16; implicitHeight: 36; width: Math.max(96, implicitWidth)
                    onFired: notice.answer(index, field.text)
                }
            }
        }
    }
}
