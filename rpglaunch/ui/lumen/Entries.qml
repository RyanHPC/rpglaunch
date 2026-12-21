import QtQuick

Rectangle {
    id: sheet
    color:'#070910'
    property var info: ({})
    property var entries: []
    signal answer(bool ok)
    signal choose(int index, bool enabled)
    Image { anchors.fill:parent; source:'channels.jpg'; opacity:.64 }
    component Copy: Text {
        color:'#e6e2ff'; font.family:'Lato'; font.pixelSize:17; elide:Text.ElideRight; textFormat:Text.PlainText
    }
    Copy { x:34; y:26; font.pixelSize:23; color:'#fff7ae'; text: sheet.info.title || '' }
    Copy { x:34; y:69; width:parent.width-68; text:sheet.info.hint || ''; font.pixelSize:15 }
    ListView {
        x:34; y:103; width:parent.width-68; height:parent.height-188; model:sheet.entries; clip:true
        delegate: Rectangle {
            width:ListView.view.width; height:61; color:over.containsMouse?'#b73c315f':'#aa121324'; radius:5
            Copy { x:12; y:7; width:parent.width-24; text:(sheet.info.restore?(modelData.checked?'☑   ':'☐   '):'')+modelData.title }
            Copy { x:12; y:32; width:parent.width-24; text:modelData.path; color:'#afaaca'; font.pixelSize:14 }
            MouseArea {
                id:over; anchors.fill:parent; enabled:!!sheet.info.restore; hoverEnabled:true; cursorShape:Qt.PointingHandCursor
                onClicked:{let rows=sheet.entries.slice(); rows[index].checked=!modelData.checked; sheet.choose(index,rows[index].checked); sheet.entries=rows}
            }
        }
    }
    Row {
        anchors.right:parent.right; anchors.bottom:parent.bottom; anchors.margins:30; spacing:40
        Repeater {
            model:[sheet.info.cancel || '',sheet.info.ok || '']
            Copy { text:modelData; color:target.containsMouse?'white':'#c8bafa'
                MouseArea { id:target; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:sheet.answer(index===1) }
            }
        }
    }
}
