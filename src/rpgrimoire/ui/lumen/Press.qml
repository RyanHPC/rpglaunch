import QtQuick

// A button usable by pointer and keyboard: Tab reaches it, Return or Space fire it.
Rectangle {
    id: key
    property string label
    property bool big: false
    property bool lit: false
    property bool framed: false
    property bool ghost: false          // no fill when lit: tabs and toggles
    property real unit: 1
    property real trailing: 0           // room for a mark after the label
    property color accent: '#c5a5ff'
    property string family: 'DejaVu Sans'
    property bool takesFocus: false     // forms: a click also moves the focus
    property color ink: lit && !ghost ? '#130d21' : lit || hit.containsMouse ? accent : '#f4f1ff'
    property real size: (big ? 27 : 15) * unit
    signal fired()
    activeFocusOnTab: visible && enabled
    implicitWidth: Math.max(34 * unit, text.implicitWidth + 22 * unit + trailing)
    implicitHeight: 34 * unit
    width: implicitWidth
    height: implicitHeight
    color: lit && !ghost ? (hit.containsMouse ? Qt.lighter(accent, 1.12) : accent)
         : hit.containsMouse || activeFocus ? '#38275a' : framed ? '#d9181329' : 'transparent'
    border.width: activeFocus ? 2 : framed ? 1 : 0
    border.color: activeFocus ? '#ffffff' : lit ? accent : '#5d4b80'
    Text {
        id: text
        anchors.fill: parent
        anchors.leftMargin: 3
        anchors.rightMargin: 3 + key.trailing
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        textFormat: Text.PlainText
        text: key.label
        color: key.ink
        font.family: key.big ? key.family : 'DejaVu Sans'
        font.pixelSize: Math.round(key.size)
    }
    function mine(k) { return k === Qt.Key_Return || k === Qt.Key_Enter || k === Qt.Key_Space }
    // Keep the library's Play shortcut from stealing Return from a focused button.
    Keys.onShortcutOverride: event => event.accepted = mine(event.key) && event.modifiers === Qt.NoModifier
    Keys.onPressed: event => {
        if (mine(event.key) && event.modifiers === Qt.NoModifier) { event.accepted = true; key.fired() }
    }
    MouseArea {
        id: hit
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            if (key.takesFocus) key.forceActiveFocus()
            key.fired()
        }
    }
}
