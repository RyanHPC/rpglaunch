import QtQuick
import QtQuick.Controls

Rectangle {
    id: root
    color: '#090811'
    property var games: []
    property int selected: -1
    property int listStart: 0
    property var stateInfo: ({})
    property string progress: ''
    property string query: ''
    property bool details: false
    property bool searching: false
    property bool commandSearch: false
    property string caption: ''
    property var channels: []
    property var shown: []
    property var activeGame: selected>=0 && selected<games.length ? games[selected] : null
    readonly property color accent: stateInfo.accent==='mint'?'#89f5d5':'#c5a5ff'
    readonly property bool narrow: width < height*.95
    readonly property real zoom: Math.min(1,width/(narrow?420:900),height/(narrow?710:575))
    readonly property real unit: Math.min(1.6,Math.max(.86,stage.height/820))
    signal request(string action, int row)
    function go(key){request(key,-1)}
    function search(){if(details)go("Details");searching=true; field.text=query; field.forceActiveFocus(); field.selectAll()}
    function hideSearch(){searching=false;root.forceActiveFocus()}
    function reveal(){if(selected>=0) gamesList.positionViewAtIndex(selected,ListView.Contain)}
    function filterMenu(){menuField.clear(); applyFilter()}
    function applyFilter(){shown=channels.filter(c=>!commandSearch||c.title.toLowerCase().includes(menuField.text.toLowerCase()))}
    onChannelsChanged: { filterMenu(); if(channels.length && commandSearch)menuField.forceActiveFocus() }
    Keys.onEscapePressed: {if(details && !channels.length && !searching)go('Details');else if(channels.length||searching)go('back');else if(games.length)go('reset')}
    FontLoader {id: pixel; source:'Jersey.ttf'}
    component Ink: Text {
        font.family:'DejaVu Sans';color:'#f7f4ff'; font.pixelSize:Math.round(17*root.unit); textFormat:Text.PlainText
        elide:Text.ElideRight; verticalAlignment:Text.AlignVCenter
    }
    component Rune: Ink {font.family:pixel.name; font.pixelSize:32*root.unit}
    component Key: Rectangle {
        id:k
        property string label
        property string action
        property bool big:false
        property bool lit:false
        property bool framed:false
        property color ink:lit?'#130d21':hit.containsMouse?root.accent:'#f7f4ff'
        signal fired()
        onFired:if(action)root.go(action)
        width:Math.max(40,textItem.implicitWidth+22);height:42*unit
        color:lit?(hit.containsMouse?'#e7d9ff':root.accent):hit.containsMouse?'#392657':framed?'#1c172b':'transparent'
        border.width:framed?1:0;border.color:lit?'#c5a5ff':'#786298';radius:1
        Ink {id:textItem;anchors.fill:parent;anchors.margins:4;horizontalAlignment:Text.AlignHCenter;text:k.label;color:k.ink;font.family:k.big?pixel.name:'DejaVu Sans';font.pixelSize:(k.big?33:17)*root.unit}
        MouseArea {id:hit;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:k.fired()}
    }
    component Input: Rectangle {
        property alias text: edit.text
        property alias hint: hint.text
        property alias entry: edit
        color:'#ee100b1c';border.color:root.accent
        TextInput {id:edit; anchors.fill:parent;anchors.margins:9;clip:true;selectByMouse:true;color:'white';font.pixelSize:17*unit;verticalAlignment:TextInput.AlignVCenter
            Ink {id:hint;visible:!edit.text;opacity:.6;anchors.fill:parent}
        }
        function clear(){edit.clear()}
        function selectAll(){edit.selectAll()}
        onActiveFocusChanged:if(activeFocus)edit.forceActiveFocus()
    }
    Item {
        id:stage;scale:root.zoom;transformOrigin:Item.TopLeft;width:root.width/Math.max(.01,scale);height:root.height/Math.max(.01,scale)
        Backdrop {
            anchors.fill:parent;art:activeGame?activeGame.art:'';motion:!!stateInfo.motion
            contrast:stateInfo.theme==='contrast'
            light:stateInfo.theme==='light'||(stateInfo.theme==='system' && Qt.styleHints.colorScheme===Qt.Light)
        }
        Rectangle {width:parent.width;height:stage.height*.117;color:'#ce0b0914'}
        Rune {x:stage.width*.04;y:stage.height*.032;font.pixelSize:(narrow?30:43)*unit;text:'/// RPGLaunch';color:accent}
        Ink {visible:!narrow && stage.width>700*unit;x:stage.width*.04+245*unit;y:stage.height*.04;height:42*unit;text:'[ WIRED ]';font.family:'monospace';color:'#d2bdff';font.pixelSize:14*unit}
        Rectangle {x:shelf.x-12;y:shelf.y-8;width:shelf.width+24;height:shelf.height+16;color:'#ed0d0b19';border.color:'#655083'}
        Row {anchors.right:parent.right;anchors.rightMargin:stage.width*.045;y:stage.height*.04;spacing:9
            Key {label:'⌕';action:'Search';big:false; Ink{anchors.centerIn:parent;text:'⚲';rotation:-42;font.pixelSize:26*unit} ink:'transparent'}
            Key {label:'⚙';action:'Settings';width:43; Ink{anchors.centerIn:parent;text:'⚙';font.pixelSize:24*unit} ink:'transparent'}
            Key {label:'☰';action:'Commands'}
            Rune {id:clock;visible:!narrow;height:42*unit;text:Qt.formatTime(new Date(),'hh:mm');color:accent
                Timer {running:true;repeat:true;interval:10000;onTriggered:clock.text=Qt.formatTime(new Date(),'hh:mm')}
            }
        }
        Item {
            id:shelf;x:stage.width*.05;y:stage.height*.155;width:stage.width*(narrow?.9:.335);height:stage.height*(narrow?.415:.72)
            Row {width:parent.width;height:46*unit
                Key {visible:!searching;width:parent.width-sort.width-clear.width;big:true;ink:accent;label:(root.query||stateInfo.collection||'')+'   ▾';action:'shelf'}
                Input {id:field;visible:searching;width:parent.width-sort.width-clear.width;height:parent.height;hint:stateInfo.placeholder||'';entry.onTextEdited:root.go('query:'+text);entry.onAccepted:root.hideSearch()}
                Key {id:clear;width:(searching||query||stateInfo.filtered)?42:0;visible:width>0;label:'×';action:'reset'}
                Key {id:sort;width:48;label:'⇅';action:'order'}
            }
            Rectangle {width:parent.width;height:1;y:47*unit;color:'#88c5a5ff'}
            ListView {
                id:gamesList;objectName:'groveList';width:parent.width;y:55*unit;height:parent.height-y-40*unit;clip:true
                model:root.games;currentIndex:-1;boundsBehavior:Flickable.StopAtBounds
                property real step:height/(narrow?5:stateInfo.tiles?Math.max(5,Math.min(9,(stateInfo.cols||6)+1)):10)
                ScrollBar.vertical:ScrollBar {policy:ScrollBar.AsNeeded}
                delegate:Item {
                    id:entry;width:gamesList.width;height:gamesList.step
                    property bool chosen:index===root.selected
                    Rectangle {anchors.fill:parent;anchors.topMargin:2;anchors.bottomMargin:2;visible:entry.chosen;color:stateInfo.accent==='mint'?'#10352f':'#382553';border.color:root.accent;border.width:1;radius:0}
                    Ink {visible:entry.chosen;text:'›';color:accent;anchors.verticalCenter:parent.verticalCenter;x:8;font.pixelSize:22*unit}
                    Item {id:art;x:26*unit;height:parent.height*Math.min(.85,Math.max(.5,.71*(stateInfo.ratio||1)));width:stateInfo.tiles?height:0;visible:width>0;anchors.verticalCenter:parent.verticalCenter;clip:true
                        Image {id:cover;anchors.fill:parent;source:stateInfo.tiles?modelData.art:'';fillMode:Image.PreserveAspectCrop;sourceSize.width:Math.round(art.height*2);asynchronous:true;smooth:false}
                        Rectangle {visible:cover.status!==Image.Ready;anchors.fill:parent;color:'#473169';Rune {anchors.centerIn:parent;text:modelData.title.slice(0,1);font.pixelSize:art.height*.85}}
                    }
                    Ink {x:art.x+art.width+12;height:parent.height;width:parent.width-x-35*unit;text:modelData.title;color:entry.chosen?root.accent:'#efeafb';font.bold:entry.chosen}
                    Ink {visible:modelData.favorite;anchors.right:parent.right;anchors.rightMargin:14;height:parent.height;text:'♥';color:'#ff738f'}
                    MouseArea {anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton;cursorShape:Qt.PointingHandCursor
                        onPositionChanged:if(!gamesList.moving && !entry.chosen)root.request('pick',index)
                        onClicked:mouse=>root.request(mouse.button===Qt.RightButton?'Game':'pick',index)
                        onDoubleClicked:mouse=>{if(mouse.button===Qt.LeftButton)root.request('Play',index)}
                    }
                }
            }
            Key {anchors.centerIn:parent;visible:!games.length;label:stateInfo.empty||'';action:'reset';framed:true}
            Row {anchors.bottom:parent.bottom;anchors.horizontalCenter:parent.horizontalCenter
                Key {label:'⌃';onFired:gamesList.contentY=Math.max(gamesList.originY,gamesList.contentY-gamesList.step)}
                Ink {height:42*unit;text:games.length+'  '+(stateInfo.count||'');opacity:.76}
                Key {label:'⌄';onFired:gamesList.contentY=Math.min(gamesList.originY+Math.max(0,gamesList.contentHeight-gamesList.height),gamesList.contentY+gamesList.step)}
            }
        }
        Column {
            id:hero;visible:!!activeGame;width:stage.width*(narrow?.9:.51);x:stage.width*(narrow?.05:.445);anchors.bottom:parent.bottom;anchors.bottomMargin:stage.height*.115;spacing:8*unit
            Ink {text:'//  '+String(root.selected+1).padStart(2,'0')+'   ──────';color:accent;font.family:'monospace';font.bold:true;visible:!narrow}
            Rune {width:parent.width;text:activeGame?activeGame.title:'';font.pixelSize:(narrow?46:84)*unit;minimumPixelSize:22;fontSizeMode:Text.HorizontalFit}
            Ink {width:parent.width;text:activeGame?activeGame.label+'   /   '+activeGame.info.split('\n')[0]:'';color:'#ded6fa';font.family:'monospace'}
            Item {height:5*unit;width:1}
            Row {spacing:11*unit
                Key {label:'▶  '+(stateInfo.play||'');big:true;lit:true;framed:true;width:198*unit;height:55*unit;action:'Play'}
                Key {label:activeGame&&activeGame.favorite?'♥':'♡';ink:activeGame&&activeGame.favorite?'#ff738f':'white';framed:true;width:55*unit;height:width;action:'Favorite'}
                Key {label:'•••';framed:true;width:55*unit;height:width;action:'Game'}
            }
        }
        Key {x:shelf.x;anchors.bottom:parent.bottom;anchors.bottomMargin:stage.height*.02;label:'☰   '+(stateInfo.commands||'');action:'palette'}
        Ink {x:shelf.x+170*unit;anchors.bottom:parent.bottom;anchors.bottomMargin:stage.height*.02;height:42*unit;width:parent.width-x-24;text:progress;opacity:.8}
        Rectangle {
            anchors.fill:parent;color:'#ce07050e';visible:opacity>0;opacity:channels.length>0||details?1:0;enabled:channels.length>0||details
            Behavior on opacity {enabled:!!stateInfo.motion;NumberAnimation{duration:125}}
            MouseArea {anchors.fill:parent;onClicked:if(channels.length)root.go('back');else root.go('Details')}
            Rectangle {anchors.centerIn:parent;width:Math.min(550*unit,stage.width*.9);height:Math.min(stage.height*.82,Math.max(details?390:240,125*unit+shown.length*44*unit+(commandSearch?56:0)));color:'#110e1d';border.color:accent;border.width:1
                MouseArea {anchors.fill:parent}
                Rune {x:24;y:14;width:parent.width-90;color:accent;text:channels.length?caption:activeGame?activeGame.title:''}
                Key {anchors.right:parent.right;anchors.margins:10;y:10;label:'×';action:channels.length?'back':'Details'}
                Input {id:menuField;x:22;y:64*unit;visible:channels.length>0&&commandSearch;width:parent.width-44;height:46*unit;entry.onTextEdited:applyFilter()}
                ListView {x:20;y:menuField.visible?120*unit:65*unit;width:parent.width-40;height:parent.height-y-16;clip:true;model:shown;visible:channels.length>0;ScrollBar.vertical:ScrollBar{}
                    delegate:Key {width:ListView.view.width;label:modelData.title;action:modelData.key}
                }
                ScrollView {x:24;y:65*unit;width:parent.width-48;height:parent.height-y-20;visible:!channels.length;contentWidth:availableWidth
                    TextArea {background:Rectangle{color:'#201a31'} font.pixelSize:16*unit;text:activeGame?activeGame.title+'\n'+activeGame.label+'\n\n'+activeGame.info:'';wrapMode:TextEdit.Wrap;readOnly:true;selectByMouse:true;color:'white'}
                }
            }
        }
    }
}
