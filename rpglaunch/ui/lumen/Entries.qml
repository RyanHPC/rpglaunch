import QtQuick
import QtQuick.Controls

Rectangle {
    id: sheet
    color:'#070910'
    property var info: ({})
    property var entries: []
    signal answer(bool ok)
    signal choose(int index, bool enabled)
    FontLoader {id: runes; source:'Jersey.ttf'}
    Image {anchors.fill:parent;source:'grove.jpg';fillMode:Image.PreserveAspectCrop;opacity:.28}
    Rectangle {anchors.fill:parent;gradient:Gradient {GradientStop{position:0;color:'#85030c17'} GradientStop{position:1;color:'#f0040c16'}}}
    Rectangle {x:28;y:72;height:1;width:parent.width-56;color:'#89ffd77d'}
    component Copy: Text {
        color:'#e6e2ff'; font.family:'DejaVu Sans'; font.pixelSize:17; elide:Text.ElideRight; textFormat:Text.PlainText
    }
    Copy { x:34; y:16; width:parent.width-68; font.family:runes.name; font.pixelSize:38; color:'#ffda80'; text: sheet.info.title || '' }
    Copy { x:34; y:78; width:parent.width-68; text:sheet.info.hint || ''; font.pixelSize:15 }
    ListView {
        x:34; y:112; width:parent.width-68; height:parent.height-188; model:sheet.entries; clip:true; ScrollBar.vertical:ScrollBar{}
        delegate: Rectangle {
            width:ListView.view.width; height:61; border.width:modelData.checked?2:0; border.color:'#ffda80'; color:over.containsMouse?'#e2325456':'#d40c1f2c'; radius:0
            Copy { x:12; y:7; width:parent.width-24; text:(sheet.info.restore?(modelData.checked?'☑   ':'☐   '):'')+modelData.title }
            Copy { x:12; y:32; width:parent.width-24; text:modelData.path; color:'#a7bdc6'; font.pixelSize:14 }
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
            Copy { font.family:runes.name; font.pixelSize:27; text:modelData; color:target.containsMouse?'white':'#ffda80'
                MouseArea { id:target; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:sheet.answer(index===1) }
            }
        }
    }
}
