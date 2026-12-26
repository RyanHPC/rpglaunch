import QtQuick
import QtQuick.Controls

Rectangle {
    id: sheet
    color:'#090811'
    property var info: ({})
    property var entries: []
    signal answer(bool ok)
    signal choose(int index, bool enabled)
    FontLoader {id: runes; source:'Jersey.ttf'}
    Signal {anchors.fill:parent;opacity:.19}
    Rectangle {x:0;y:0;height:73;width:parent.width;color:'#d9120e20'}
    Rectangle {x:28;y:72;height:1;width:parent.width-56;color:'#966abc'}
    component Copy: Text {
        color:'#f5f0ff'; font.family:'DejaVu Sans'; font.pixelSize:17; elide:Text.ElideRight; textFormat:Text.PlainText
    }
    Copy { x:34; y:16; width:parent.width-68; font.family:runes.name; font.pixelSize:34; color:'#c6a5ff'; text:'/// '+(sheet.info.title || '') }
    Copy { x:34; y:78; width:parent.width-68; text:sheet.info.hint || ''; font.pixelSize:15 }
    ListView {
        x:34; y:112; width:parent.width-68; height:parent.height-188; model:sheet.entries; clip:true; ScrollBar.vertical:ScrollBar{}
        delegate: Rectangle {
            id:item
            width:ListView.view.width; height:61; radius:0
            border.width:activeFocus||modelData.checked?2:0; border.color:activeFocus?'white':'#c6a5ff'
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
            Keys.onSpacePressed:toggle()
            Keys.onReturnPressed:toggle()
            Copy { x:12; y:7; width:parent.width-24; text:(sheet.info.restore?(modelData.checked?'☑   ':'☐   '):'')+modelData.title }
            Copy { x:12; y:32; width:parent.width-24; text:modelData.path; color:'#c5badb'; font.pixelSize:14 }
            MouseArea {
                id:over; anchors.fill:parent; enabled:!!sheet.info.restore; hoverEnabled:true; cursorShape:Qt.PointingHandCursor
                onClicked:item.toggle()
            }
        }
    }
    Row {
        anchors.right:parent.right; anchors.bottom:parent.bottom; anchors.margins:30; spacing:40
        Repeater {
            model:[sheet.info.cancel || '',sheet.info.ok || '']
            Copy { font.family:runes.name; font.pixelSize:27; text:modelData; color:target.containsMouse||activeFocus?'white':'#c6a5ff'
                activeFocusOnTab:true
                Keys.onReturnPressed:sheet.answer(index===1)
                Keys.onEnterPressed:sheet.answer(index===1)
                Keys.onSpacePressed:sheet.answer(index===1)
                Rectangle { anchors.fill:parent; anchors.margins:-5; color:'transparent'; border.width:2; border.color:'white'; visible:parent.activeFocus }
                MouseArea { id:target; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:sheet.answer(index===1) }
            }
        }
    }
}
