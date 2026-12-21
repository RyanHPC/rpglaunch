import QtQuick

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
    Image { anchors.fill:parent; source:'channels.jpg'; fillMode:Image.PreserveAspectCrop; opacity:.56 }
    component Copy: Text {
        color:'#eae7ff'; font.pixelSize:16; font.family:'Lato'; verticalAlignment:Text.AlignVCenter
        elide:Text.ElideRight; textFormat:Text.PlainText
    }
    component Link: Copy {
        signal trigger()
        property bool selected:false
        color: hotspot.containsMouse?'white':selected?'#fff7ab':'#c7c1f6'
        height:38; font.bold:hotspot.containsMouse || selected
        MouseArea { id:hotspot; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:parent.trigger() }
    }
    Copy { x:32; y:20; width:parent.width*.45; height:40; text: pane.words.title || ''; font.pixelSize:24; color:'#fff8bd' }
    Rectangle {
        x:pane.width*.56; y:23; width:pane.width*.40; height:37; color:'#ab14162d'; radius:7
        TextInput {
            id:search; anchors.fill:parent; anchors.margins:7; color:'white'; font.pixelSize:16; clip:true; selectByMouse:true
            onTextChanged: body.contentY=0
            Copy { text:pane.words.search || ''; visible:!search.text; opacity:.68 }
        }
    }
    ListView {
        id:groups; x:26; y:86; height:parent.height-165; width:Math.min(224,pane.width*.24)
        model:pane.headings; clip:true; currentIndex:pane.current; visible:model.length>0
        delegate: Link {
            width:groups.width-8; text:modelData; selected:pane.current===index && !search.text
            onTrigger: { search.clear(); pane.current=index; pane.refresh() }
        }
    }
    ListView {
        id:body; x:groups.visible?groups.x+groups.width+8:35; y:86; width:parent.width-x-30; height:parent.height-y-82
        clip:true; model:pane.rows; spacing:0; boundsBehavior:Flickable.StopAtBounds
        delegate: Item {
            id:line
            property bool match: search.text?modelData.terms.toLowerCase().includes(search.text.toLowerCase()):modelData.group===pane.current
            width:body.width; height:match?76:0; visible:match
            Rectangle { anchors.fill:parent; anchors.bottomMargin:3; radius:6; color:'#bc101226' }
            Copy { x:12; y:5; height:29; width:line.width*.52; text:modelData.name; font.pixelSize:17 }
            Copy { x:12; y:34; width:line.width-24; height:34; font.pixelSize:13; color:'#a1a5c9'; wrapMode:Text.Wrap; maximumLineCount:2; text:modelData.note }
            Row {
                anchors.right:parent.right; anchors.rightMargin:10; y:3; spacing:10
                Link { visible:modelData.override; text:modelData.enabled?'☑':'☐'; onTrigger:pane.send(index,'override') }
                Link {
                    visible:modelData.kind!=='input'; enabled:modelData.enabled; opacity:enabled?1:.38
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
                    visible:modelData.kind==='input'; width:line.width*.28; height:32; radius:4; color:'#242643'; enabled:modelData.enabled; opacity:enabled?1:.38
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
        x:34; y:parent.height-62; spacing:32
        Repeater {
            model:pane.words.commands || []
            Link { text:modelData; onTrigger:pane.send(-1,'command',String(index)) }
        }
    }
    Rectangle {
        anchors.fill:parent; anchors.margins:30; color:'#fa0c0d21'; visible:!!pane.output
        MouseArea { anchors.fill:parent }
        Flickable { anchors.fill:parent; anchors.margins:25; anchors.bottomMargin:60; contentHeight:report.height; clip:true
            TextEdit { id:report; width:parent.width; wrapMode:TextEdit.Wrap; text:pane.output; color:'white'; readOnly:true; selectByMouse:true }
        }
        Link { anchors.bottom:parent.bottom; anchors.horizontalCenter:parent.horizontalCenter; text:'×'; font.pixelSize:28; onTrigger:pane.output='' }
    }
}
