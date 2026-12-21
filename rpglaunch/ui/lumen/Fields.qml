import QtQuick
import QtQuick.Controls

Rectangle {
    id: pane
    color: '#070913'
    property var headings: []
    property var rows: []
    property int current: 0
    property var words: ({})
    property string output: ''
    property int recording: -1
    signal edit(int row, string command, string value)
    function send(row, command, value='') { edit(row, command, value) }
    function refresh() { recording=-1; body.contentY=0 }
    FontLoader {id: runes; source:'Jersey.ttf'}
    Image {anchors.fill:parent;source:'grove.jpg';fillMode:Image.PreserveAspectCrop;opacity:.28}
    Rectangle {anchors.fill:parent;gradient:Gradient {GradientStop{position:0;color:'#85030c17'} GradientStop{position:1;color:'#f0040c16'}}}
    Rectangle {x:28;y:72;height:1;width:parent.width-56;color:'#89ffd77d'}
    component Copy: Text {
        color:'#eae7ff'; font.pixelSize:16; font.family:'DejaVu Sans'; verticalAlignment:Text.AlignVCenter
        elide:Text.ElideRight; textFormat:Text.PlainText
    }
    component Link: Copy {
        signal trigger()
        property bool selected:false
        color: hotspot.containsMouse?'white':selected?'#ffd779':'#a8dbdb'
        height:38; font.bold:hotspot.containsMouse || selected
        MouseArea { id:hotspot; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:parent.trigger() }
    }
    Copy { x:32; y:20; width:parent.width*.45; height:40; text: '◆  '+(pane.words.title || ''); font.family:runes.name; font.pixelSize:38; color:'#ffda80' }
    Rectangle {
        x:pane.width*.56; y:23; width:pane.width*.40; height:37; color:'#da102636'; radius:0
        TextInput {
            id:search; anchors.fill:parent; anchors.margins:7; color:'white'; font.pixelSize:16; clip:true; selectByMouse:true
            onTextChanged: body.contentY=0
            Copy { text:pane.words.search || ''; visible:!search.text; opacity:.68 }
        }
    }
    ListView {
        id:groups; x:66; y:78; height:47; width:pane.width-132
        orientation:ListView.Horizontal; spacing:24
        model:pane.headings; clip:true; currentIndex:pane.current; visible:model.length>0
        delegate: Link {
            width:implicitWidth+4; text:modelData; selected:pane.current===index && !search.text
            Rectangle {width:parent.width;height:2;y:37;visible:parent.selected;color:'#ffda80'}
            onTrigger: { search.clear(); pane.current=index; pane.refresh() }
        }
    }
    Link {x:30;y:78;visible:groups.visible;text:'◀';onTrigger:groups.contentX=Math.max(0,groups.contentX-groups.width*.7)}
    Link {x:pane.width-47;y:78;visible:groups.visible;text:'▶';onTrigger:groups.contentX=Math.max(0,Math.min(groups.contentWidth-groups.width,groups.contentX+groups.width*.7))}
    ListView {
        id:body; x:30; y:groups.visible?130:88; width:parent.width-60; height:parent.height-y-78
        clip:true; model:pane.rows; spacing:0; boundsBehavior:Flickable.StopAtBounds
        ScrollBar.vertical:ScrollBar{}
        delegate: Item {
            id:line
            property bool match: search.text?modelData.terms.toLowerCase().includes(search.text.toLowerCase()):modelData.group===pane.current
            width:body.width; height:match?88:0; visible:match
            Rectangle { anchors.fill:parent; anchors.bottomMargin:3; radius:0; color:index%2?'#d40c1f2c':'#d4122935' }
            Copy { x:12; y:5; height:29; width:Math.max(70,line.width-tools.width-36); text:modelData.name; font.pixelSize:17 }
            Copy { x:12; y:39; width:line.width-24; height:41; font.pixelSize:13; color:'#c7d9de'; wrapMode:Text.Wrap; maximumLineCount:2; text:modelData.note }
            Row {
                id:tools; anchors.right:parent.right; anchors.rightMargin:10; y:3; spacing:10
                Link { visible:modelData.override; text:modelData.enabled?'☑':'☐'; onTrigger:pane.send(index,'override') }
                Link {
                    visible:modelData.kind!=='input'; enabled:modelData.enabled; opacity:enabled?1:.65
                    width:Math.min(implicitWidth+10,line.width*.27); horizontalAlignment:Text.AlignRight
                    text:pane.recording===index?'…':modelData.value || '—'
                    onTrigger:{ if(modelData.kind==='shortcut'){pane.recording=index;forceActiveFocus()}else pane.send(index,'toggle') }
                    Keys.onPressed: event=>{
                        if(pane.recording===index){
                            event.accepted=true
                            if(event.key===Qt.Key_Escape) pane.recording=-1
                            else if(![Qt.Key_Shift,Qt.Key_Alt,Qt.Key_Control,Qt.Key_Meta].includes(event.key)) pane.send(index,'key',String(event.key)+':'+String(event.modifiers))
                        }
                    }
                }
                Rectangle {
                    visible:modelData.kind==='input'; width:line.width*.28; height:32; radius:0; color:'#1b3946'; enabled:modelData.enabled; opacity:enabled?1:.65
                    TextInput { anchors.fill:parent; anchors.margins:6; text:modelData.value; clip:true; selectByMouse:true; color:'white'; font.pixelSize:15; onTextEdited:pane.send(index,'write',text) }
                }
                Repeater {
                    model:modelData.buttons
                    Link { text:modelData; onTrigger:pane.send(line.rowId,'button',String(index)) }
                }
            }
            property int rowId:index
        }
    }
    Row {
        x:30; y:parent.height-62; spacing:20
        Repeater {
            model:pane.words.commands || []
            Link { font.family:runes.name; font.pixelSize:pane.width<790?21:26;selected:index===0;text:modelData; onTrigger:pane.send(-1,'command',String(index)) }
        }
    }
    Rectangle {
        anchors.fill:parent; anchors.margins:30; color:'#fc0a1825'; visible:!!pane.output
        MouseArea { anchors.fill:parent }
        Flickable { anchors.fill:parent; anchors.margins:25; anchors.bottomMargin:60; contentHeight:report.height; clip:true
            TextEdit { id:report; width:parent.width; wrapMode:TextEdit.Wrap; text:pane.output; color:'white'; readOnly:true; selectByMouse:true }
        }
        Link { anchors.bottom:parent.bottom; anchors.horizontalCenter:parent.horizontalCenter; text:'×'; font.pixelSize:28; onTrigger:pane.output='' }
    }
}
