import QtQuick

// A one line text box with a placeholder and a visible focus frame.
Rectangle {
    id: field
    property alias text: input.text
    property alias input: input
    property string placeholder: ''
    property color accent: '#c5a5ff'
    signal edited(string value)
    signal entered()
    implicitHeight: 36
    implicitWidth: 200
    color: '#241b38'
    border.width: input.activeFocus ? 2 : 1
    border.color: input.activeFocus ? '#ffffff' : '#5d4b80'
    function focusInput() { input.forceActiveFocus() }
    TextInput {
        id: input
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        verticalAlignment: TextInput.AlignVCenter
        activeFocusOnTab: true
        clip: true
        selectByMouse: true
        color: '#ffffff'
        selectionColor: '#6b4ea3'
        font.family: 'DejaVu Sans'
        font.pixelSize: 14
        onTextEdited: field.edited(text)
        onAccepted: field.entered()
        onActiveFocusChanged: if (!activeFocus) cursorPosition = 0
    }
    Text {
        anchors.fill: input
        visible: !input.text
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideMiddle
        textFormat: Text.PlainText
        text: field.placeholder
        color: '#b3a9cc'
        font: input.font
    }
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.IBeamCursor
        acceptedButtons: Qt.NoButton
    }
}
