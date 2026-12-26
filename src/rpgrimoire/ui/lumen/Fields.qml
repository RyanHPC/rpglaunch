import QtQuick
import QtQuick.Controls
import QtQuick.Window

Rectangle {
    id: pane
    color: '#090811'
    property var headings: []
    property var rows: []
    property int current: 0
    property var words: ({})
    property string output: ''
    property int recording: -1
    signal edit(int row, string command, string value)
    function send(row, command, value='') {
        // Rows are rebuilt after an edit; give a keyboard user the same row back.
        const focused = pane.Window.activeFocusItem
        const restore = row >= 0 && command !== 'write' && focused && focused.activeFocusOnTab
        edit(row, command, value)
        if (restore) {
            body.forceLayout()
            body.positionViewAtIndex(row, ListView.Contain)
            const item = body.itemAtIndex(row)
            if (item) item.focusControl()
        }
    }
    function refresh() { recording=-1; body.contentY=0 }
    FontLoader {id: runes; source:'Jersey.ttf'}
    Signal {anchors.fill:parent;opacity:.19}
    Rectangle {x:0;y:0;height:73;width:parent.width;color:'#d9120e20'}
    Rectangle {x:28;y:72;height:1;width:parent.width-56;color:'#966abc'}
    component Copy: Text {
        color:'#f5f0ff'; font.pixelSize:16; font.family:'DejaVu Sans'; verticalAlignment:Text.AlignVCenter
        elide:Text.ElideRight; textFormat:Text.PlainText
    }
    component Link: Copy {
        signal trigger()
        property bool selected:false
        color: hotspot.containsMouse?'white':selected?'#c6a5ff':'#d2baff'
        height:38; font.bold:hotspot.containsMouse || selected
        activeFocusOnTab: visible && enabled
        Keys.onReturnPressed: trigger()
        Keys.onEnterPressed: trigger()
        Keys.onSpacePressed: trigger()
        Rectangle { anchors.fill:parent; anchors.margins:2; anchors.leftMargin:-5; anchors.rightMargin:-5; color:'transparent'; border.width:2; border.color:'white'; visible:parent.activeFocus }
        MouseArea { id:hotspot; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:parent.trigger() }
    }
    Copy { x:32; y:20; width:parent.width*.45; height:40; text: '/// '+(pane.words.title || ''); font.family:runes.name; font.pixelSize:34; color:'#c6a5ff' }
    Rectangle {
        x:pane.width*.56; y:23; width:pane.width*.40; height:37; color:'#ff2b203d'; radius:0
        TextInput {
            id:search; activeFocusOnTab:true; anchors.fill:parent; anchors.margins:7; color:'white'; font.pixelSize:16; clip:true; selectByMouse:true
            onTextChanged: body.contentY=0
            Copy { text:pane.words.search || ''; visible:!search.text; opacity:.68 }
        }
    }
    ListView {
        id:groups; x:66; y:78; height:47; width:pane.width-132
        onCurrentIndexChanged: Qt.callLater(function(){if(groups && groups.currentIndex>=0)groups.positionViewAtIndex(groups.currentIndex,ListView.Contain)})
        orientation:ListView.Horizontal; spacing:24
        model:pane.headings; clip:true; currentIndex:pane.current; visible:model.length>0
        delegate: Link {
            width:implicitWidth+4; text:modelData; selected:pane.current===index && !search.text
            Rectangle {width:parent.width;height:2;y:37;visible:parent.selected;color:'#c6a5ff'}
            onTrigger: { search.clear(); pane.current=index; pane.refresh() }
        }
    }
    Link {x:30;y:78;visible:groups.visible;text:'◀';onTrigger:groups.contentX=Math.max(0,groups.contentX-groups.width*.7)}
    Link {x:pane.width-47;y:78;visible:groups.visible;text:'▶';onTrigger:groups.contentX=Math.max(0,Math.min(groups.contentWidth-groups.width,groups.contentX+groups.width*.7))}
    ListView {
        id:body; x:30; y:groups.visible?130:88; width:parent.width-60; height:parent.height-y-78
        clip:true; model:pane.rows; spacing:0; boundsBehavior:Flickable.StopAtBounds
        cacheBuffer:2000
        function show(row) { positionViewAtIndex(row, ListView.Contain) }
        ScrollBar.vertical:ScrollBar{}
        delegate: Item {
            id:line
            function focusControl() {
                if (valueLink.visible && valueLink.enabled) valueLink.forceActiveFocus()
                else if (overrideLink.visible) overrideLink.forceActiveFocus()
            }
            property bool match: search.text?modelData.terms.toLowerCase().includes(search.text.toLowerCase()):modelData.group===pane.current
            width:body.width; height:match?88:0; visible:match
            Rectangle { anchors.fill:parent; anchors.bottomMargin:3; radius:0; color:index%2?'#f1110e1d':'#f11c162b' }
            Copy { x:12; y:5; height:29; width:Math.max(70,line.width-tools.width-36); text:modelData.name; font.pixelSize:17 }
            Copy { x:12; y:39; width:line.width-24; height:41; font.pixelSize:13; color:'#c6bed8'; wrapMode:Text.Wrap; maximumLineCount:2; text:modelData.note }
            Row {
                id:tools; anchors.right:parent.right; anchors.rightMargin:10; y:3; spacing:10
                Link { id:overrideLink; visible:modelData.override; onActiveFocusChanged:if(activeFocus)body.show(line.rowId); text:modelData.enabled?'☑':'☐'; onTrigger:pane.send(index,'override') }
                Link {
                    id:valueLink
                    visible:modelData.kind!=='input'; enabled:modelData.enabled; onActiveFocusChanged:if(activeFocus)body.show(line.rowId); opacity:enabled?1:.65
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
                    visible:modelData.kind==='input'; width:line.width*.28; height:32; radius:0; color:'#382a4e'; enabled:modelData.enabled; opacity:enabled?1:.65
                    border.width:entryField.activeFocus?2:0; border.color:'white'
                    TextInput { id:entryField; activeFocusOnTab:true; onActiveFocusChanged:if(activeFocus)body.show(line.rowId); anchors.fill:parent; anchors.margins:6; text:modelData.value; clip:true; selectByMouse:true; color:'white'; font.pixelSize:15; onTextEdited:pane.send(index,'write',text) }
                }
                Repeater {
                    model:modelData.buttons
                    Link { text:modelData; onActiveFocusChanged:if(activeFocus)body.show(line.rowId); onTrigger:pane.send(line.rowId,'button',String(index)) }
                }
            }
            property int rowId:index
        }
    }
    Row {
        x:30; y:parent.height-62; spacing:20
        Repeater {
            model:pane.words.commands || []
            Link { font.family:runes.name; font.pixelSize:pane.width<790?20:26;selected:index===0;text:modelData; onTrigger:pane.send(-1,'command',String(index)) }
        }
    }
    Rectangle {
        anchors.fill:parent; anchors.margins:30; color:'#fc100d1d'; visible:!!pane.output
        MouseArea { anchors.fill:parent }
        Flickable { anchors.fill:parent; anchors.margins:25; anchors.bottomMargin:60; contentHeight:report.height; clip:true
            TextEdit { id:report; width:parent.width; wrapMode:TextEdit.Wrap; text:pane.output; color:'white'; readOnly:true; selectByMouse:true }
        }
        Link { anchors.bottom:parent.bottom; anchors.horizontalCenter:parent.horizontalCenter; text:'×'; font.pixelSize:28; onTrigger:pane.output='' }
    }
}
