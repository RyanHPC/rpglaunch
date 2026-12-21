import QtQuick

Rectangle {
    id: screen
    property int listStart: 0
    color: '#070810'
    property var games: []
    property int selected: -1
    property var game: games[selected] || ({})
    property var stateInfo: ({})
    property var channels: []
    property bool commandSearch: false
    property string caption: ''
    property string query: ''
    property bool searching: false
    property bool details: false
    property string progress: ''
    property real zoom: Math.min(width/1200, height/675)
    signal request(string action, int row)
    function go(action, row=-1) { request(action, row) }
    function reveal() { if (selected>=0) grid.positionViewAtIndex(selected, GridView.Contain) }
    function search() { searching=true; entry.forceActiveFocus() }
    function hideSearch() { searching=false; screen.forceActiveFocus() }
    Keys.onEscapePressed: { channels=[]; hideSearch() }
    function filterMenu() { filter.clear(); filter.forceActiveFocus() }
    component Label: Text {
        font.family: 'Lato'; font.pixelSize: 15; color: '#eff4ff'
        textFormat: Text.PlainText; verticalAlignment: Text.AlignVCenter
        renderType: Text.QtRendering
    }
    component Action: Label {
        property string command
        property bool hot: pointer.containsMouse
        color: hot ? 'white' : '#b4bed9'
        MouseArea {
            id: pointer; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: screen.go(parent.command)
        }
    }
    Image { anchors.fill: parent; source: 'sky.jpg'; sourceClipRect: Qt.rect(1400,0,1000,1350); visible: !screen.channels.length }
    Item {
        width: 1200; height: 675; anchors.centerIn: parent; scale: screen.zoom
        visible: !screen.channels.length
        Image { anchors.fill: parent; source: 'sky.jpg' }
        MouseArea { anchors.fill: parent; onClicked: screen.hideSearch(); onDoubleClicked: screen.go('Commands') }
        Repeater {
            model: screen.stateInfo.nav || []
            Action {
                property int distance: index-(screen.stateInfo.tab || 0)
                x: 365-Math.abs(distance)*32; y: 137+distance*(Math.abs(distance)>1?49:59)
                height: 44; width: 163; minimumPixelSize: 14; fontSizeMode: Text.Fit
                font.pixelSize: distance===0?31:Math.abs(distance)===1?24:18
                opacity: hot || !distance?1:Math.abs(distance)===1?.74:.45
                color: hot || !distance?'#ffffff':'#9bbaf1'
                text: modelData; command: ['Recently played','Favorites','All games','Settings'][index]
                Image { z:-2; source:'halo.webp'; width:parent.implicitWidth*2; height:83; x:-parent.implicitWidth/2; y:-20; opacity:.12; visible:!distance }
                Text { z:-1; visible:!distance; anchors.fill:parent; text:parent.text; font:parent.font; verticalAlignment:Text.AlignVCenter; style:Text.Outline; styleColor:'#506481cd'; color:'white'; scale:1.025; opacity:.54 }
                style: Text.Outline; styleColor: !distance?'#446a82ba':'transparent'
            }
        }
        Action { x: 58; y: 304; height: 24; text: screen.game.label || ''; command: 'Properties' }
        Action {
            x: 58; y: 326; width: 278; height: 26; elide: Text.ElideRight
            font.pixelSize: 20; text: (screen.game.favorite?'★ ':'')+(screen.game.title || '')
            color: 'white'; command: 'Game'
            Image { z:-1; x:-38; y:-12; source:'halo.webp'; width:Math.min(310,parent.implicitWidth+80); height:49; opacity:.08 }
        }
        Label { x: 58; y: 364; width: 360; height: 240; visible: screen.details; wrapMode: Text.Wrap; elide: Text.ElideRight; text: screen.game.info || '' }
        Repeater {
            model: screen.details || screen.selected<0 ? 0 : Math.min(12,screen.games.length-screen.listStart)
            Label {
                property int row: screen.listStart+index
                property bool active: row===screen.selected
                x: 58; y: 359+index*20.6; height: 21; width: 305; elide: Text.ElideRight
                text: (screen.games[row] || {}).title || ''; font.pixelSize: 14
                opacity: active?1:.34; color: active?'white':'#b3b9df'; font.bold: active
                Row { visible:parent.active; x:-24; y:4; spacing:2
                    Repeater { model:[6,12,8,11]; Rectangle { y:12-modelData; width:2; height:modelData; color:'white' } }
                }
                MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onPositionChanged: if (screen.selected!==parent.row) screen.go('pick',parent.row)
                    onClicked: screen.go('Game',parent.row)
                }
            }
        }
        Action { x:605; y:73; height:42; width:300; elide: Text.ElideRight; command:'Commands'; visible: !screen.searching; color: 'white'; text: screen.query || screen.stateInfo.heading || '' }
        TextInput {
            id: entry; visible: screen.searching; x:605; y:82; width:310; font.pixelSize:18; color:'white'; clip:true
            text: screen.query; onTextEdited: screen.go('query:'+text); onAccepted: screen.hideSearch()
            Label { visible: !entry.text; text: screen.stateInfo.placeholder || ''; opacity:.6 }
        }
        Action { x:920; y:73; width:250; height:42; horizontalAlignment: Text.AlignRight; command:'order'; text:(screen.stateInfo.order || '')+'  ⌄' }
        GridView {
            id:grid; x:595; y:120; width:586; height:530; clip:false
            property bool tiles: screen.stateInfo.tiles!==false
            property int cols: tiles?(screen.stateInfo.cols || 6):1
            cellWidth: width/cols; cellHeight: tiles?cellWidth*Math.max(1,1.2*(screen.stateInfo.ratio || 1)):65
            boundsBehavior: Flickable.StopAtBounds; model:screen.games; cacheBuffer:180
            delegate: Item {
                id:cell; width:grid.cellWidth; height:grid.cellHeight
                property real cy: y+height/2-grid.contentY
                property bool active: index===screen.selected
                z: active?4:0
                opacity: Math.min(1,Math.max(0,cy/48),Math.max(0,(544-cy)/190))*(active?1:.84)
                Item {
                    width: grid.tiles?cell.width*.8:50; height:width; x:grid.tiles?(cell.width-width)/2:8; y:(cell.height-height)/2
                    rotation: cell.active && grid.tiles?-4:0; scale: cell.active && grid.tiles?1.66:1
                    Behavior on scale { NumberAnimation { duration: screen.stateInfo.motion?135:0; easing.type:Easing.OutCubic } }
                    Image { visible: cell.active; width: parent.width*2.3; height:width; anchors.centerIn:parent; source:'halo.webp' }
                    Rectangle { visible: cover.status!==Image.Ready; anchors.fill:parent; radius:6; color:'#191d47'; border.color: cell.active?'#e4d8ff':'#303258'
                        Label { anchors.fill:parent; anchors.margins:4; font.pixelSize:12; wrapMode:Text.Wrap; elide:Text.ElideRight; horizontalAlignment:Text.AlignHCenter; text:modelData.title }
                    }
                    Image { id:cover; anchors.fill:parent; source:modelData.art; sourceSize.width:320; sourceSize.height:320; cache:false; asynchronous:true; fillMode: Image.PreserveAspectCrop; visible:status===Image.Ready }
                }
                Label { visible: !grid.tiles; x:80; height:parent.height; width:470; elide:Text.ElideRight; text:modelData.title; font.pixelSize:cell.active?22:17 }
                MouseArea {
                    anchors.fill:parent; hoverEnabled:true; cursorShape: Qt.PointingHandCursor; acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onEntered: if (!cell.active && !grid.moving) screen.go('pick',index)
                    onPositionChanged: if (!cell.active && !grid.moving) screen.go('pick',index)
                    onPressed: screen.go('pick',index)
                    onClicked: mouse=>{ if(mouse.button===Qt.RightButton)screen.go('Game',index) }
                    onDoubleClicked: mouse=>{ if(mouse.button===Qt.LeftButton)screen.go('Play',index) }
                }
            }
        }
        Image { x:0; y:360; width:1200; height:285; source:'tide.webp' }
        Image {
            id:beam; property real dx: grid.x+(screen.selected%grid.cols+.5)*grid.cellWidth-195
            property real dy: grid.y+(Math.floor(screen.selected/grid.cols)+.5)*grid.cellHeight-grid.contentY-330
            visible: screen.selected>=0 && grid.tiles && dy>-210 && dy<320
            x:195; y:330; width:600; height:215; source:'beam.webp'; transformOrigin:Item.TopLeft
            transform: [Translate{x:-35;y:-85},Scale{xScale: Math.hypot(beam.dx,beam.dy)/547;yScale:1},Rotation{angle:Math.atan2(beam.dy,beam.dx)*57.296+3.6}]
        }
        Action { x:600; y:250; width:560; height:90; horizontalAlignment:Text.AlignHCenter; visible: !screen.games.length; text:screen.stateInfo.empty || ''; font.pixelSize:22; command:'reset' }
        Action { x:58; y:620; height:34; text:screen.progress; command:'Scan' }
    }
    Image { anchors.fill:parent; visible:screen.channels.length>0; source:'channels.jpg' }
    Item {
        width:1200; height:675; anchors.centerIn:parent; scale:screen.zoom; visible: screen.channels.length>0
        Label { x:52; y:50; text:'◆   RPGLaunch'; font.pixelSize:27 }
        Label { x:78; y:125; width:525; horizontalAlignment:Text.AlignHCenter; text:screen.caption; font.pixelSize:28; color:'#fff8a9'; elide:Text.ElideRight }
        TextInput { id:filter; x:640; y:60; width:450; color:'white'; font.pixelSize:22; clip:true; visible:screen.commandSearch
            onTextChanged: options.contentY=0
            Label { text:screen.stateInfo.placeholder || ''; visible:!filter.text; opacity:.75; font.pixelSize:19 }
        }
        ListView { id:options; x:62; y:187; width:560; height:375; clip:true; model:screen.channels.filter(item=>!screen.commandSearch || item.title.toLowerCase().includes(filter.text.toLowerCase()))
            delegate: Action { width:560; height:41; horizontalAlignment:Text.AlignHCenter; font.pixelSize:screen.commandSearch?20:25; font.letterSpacing:1.5; minimumPixelSize:14; fontSizeMode:Text.Fit; text:modelData.title; command:modelData.key; color:hot?'white':'#c9bdff'; font.bold:true }
        }
        Action { x:500; y:585; width:200; height:54; horizontalAlignment:Text.AlignHCenter; font.pixelSize:22; text:'×   '+(screen.stateInfo.back || 'Back'); command:'back' }
    }
}
