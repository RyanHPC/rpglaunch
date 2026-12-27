import QtQuick
import QtQuick.Controls

Rectangle {
    id: sheet
    color:'#090811'
    property var info: ({})
    property var entries: []
    property bool motion: true
    property bool contrast: false
    property color accent: '#c5a5ff'
    property bool leaving: false
    property bool ready: false
    signal answer(bool ok)
    signal choose(int index, bool enabled)
    // Restore: start on the first game. Removal: start on Cancel, the safe choice.
    function appear() {
        ready = true
        const first = list.itemAtIndex(0)
        if (info.restore && first) first.forceActiveFocus()
        else cancel.forceActiveFocus()
    }
    Keys.onEscapePressed: answer(false)
    FontLoader {id: runes; source:'Jersey.ttf'}
    Signal {anchors.fill:parent;opacity:.19}
    component Copy: Text {
        color:'#f5f0ff'; font.family:'DejaVu Sans'; font.pixelSize:17; elide:Text.ElideRight; textFormat:Text.PlainText
    }
    Item {
        anchors.fill:parent; enabled:!sheet.leaving
        opacity:sheet.leaving?0:sheet.ready||!sheet.motion?1:0
        Behavior on opacity {enabled:sheet.motion;NumberAnimation{duration:sheet.leaving?90:150}}
        Rectangle {x:0;y:0;height:73;width:parent.width;color:'#d9120e20'}
        Rectangle {x:28;y:72;height:1;width:parent.width-56;color:'#966abc'}
        Copy { x:34; y:16; width:parent.width-68; font.family:runes.name; font.pixelSize:34; color:sheet.accent; text:sheet.info.title || '' }
        Copy { x:34; y:76; width:parent.width-68; height:34; text:sheet.info.hint || ''; font.pixelSize:14
               wrapMode:Text.Wrap; maximumLineCount:2; color:sheet.contrast?'#ffffff':'#d5cdea' }
        ListView {
            id:list
            x:34; y:112; width:parent.width-68; height:parent.height-188; model:sheet.entries; clip:true; ScrollBar.vertical:ScrollBar{}
            boundsBehavior:Flickable.StopAtBounds
            delegate: Rectangle {
                id:item
                width:ListView.view.width; height:61; radius:0
                border.width:activeFocus?2:modelData.checked?1:0; border.color:activeFocus?'white':sheet.accent
                color:over.containsMouse||activeFocus?'#f1443058':'#f1110e1d'
                activeFocusOnTab:!!sheet.info.restore
                onActiveFocusChanged:if(activeFocus)ListView.view.positionViewAtIndex(index,ListView.Contain)
                function toggle() {
                    const view=ListView.view, y=view.contentY, row=index
                    let rows=sheet.entries.slice(); rows[row].checked=!rows[row].checked
                    sheet.choose(row,rows[row].checked); sheet.entries=rows
                    view.contentY=y; view.forceLayout()
                    const again=view.itemAtIndex(row); if(again)again.forceActiveFocus()
                }
                function move(delta) {
                    const next=ListView.view.itemAtIndex(index+delta)
                    if(next)next.forceActiveFocus()
                }
                Keys.onUpPressed:move(-1)
                Keys.onDownPressed:move(1)
                Keys.onSpacePressed:toggle()
                Keys.onReturnPressed:toggle()
                Keys.onEnterPressed:toggle()
                Copy { x:12; y:7; width:parent.width-24; text:(sheet.info.restore?(modelData.checked?'☑   ':'☐   '):'')+modelData.title }
                Copy { x:12; y:32; width:parent.width-24; text:modelData.path; color:'#c5badb'; font.pixelSize:14; elide:Text.ElideMiddle }
                MouseArea {
                    id:over; anchors.fill:parent; enabled:!!sheet.info.restore; hoverEnabled:true; cursorShape:Qt.PointingHandCursor
                    onClicked:item.toggle()
                }
            }
        }
        Row {
            anchors.right:parent.right; anchors.bottom:parent.bottom; anchors.margins:22; spacing:12
            Press {
                id:cancel
                label:sheet.info.cancel||''; family:runes.name; accent:sheet.accent; framed:true
                size:16; implicitHeight:38; width:Math.max(110,implicitWidth)
                onFired:sheet.answer(false)
            }
            Press {
                visible:!!sheet.info.ok
                label:sheet.info.ok||''; family:runes.name; accent:sheet.accent; framed:true; lit:true
                size:16; implicitHeight:38; width:Math.max(110,implicitWidth)
                onFired:sheet.answer(true)
            }
        }
    }
}
