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
    property bool commandSearch: false
    property string caption: ''
    property var channels: []
    property var shown: []
    property int menuIndex: 0
    property bool menuOpen: false
    readonly property bool searching: field.activeFocus
    readonly property bool overlay: channels.length > 0 || details
    readonly property var activeGame: selected>=0 && selected<games.length ? games[selected] : null
    readonly property color accent: stateInfo.accent==='mint'?'#89f5d5':'#c5a5ff'
    readonly property color selection: stateInfo.accent==='mint'?'#f0123a33':'#f0352552'
    readonly property color panel: stateInfo.theme==='contrast'?'#f808070f':'#d60e0b1a'
    readonly property color muted: stateInfo.theme==='contrast'?'#e6e0f5':'#ada3c9'
    readonly property bool motion: !!stateInfo.motion
    // Portrait windows stack the cover above the library; small windows scale down.
    readonly property bool stacked: width < height*1.05
    readonly property real zoom: Math.max(.01, Math.min(1, width/(stacked?440:760), height/(stacked?660:430)))
    readonly property real unit: Math.max(.9, Math.min(1.35, stage.width/(stacked?620:1280), stage.height/(stacked?1000:800)))
    // Device pixels per scene unit: covers are rendered at exactly this density.
    readonly property real pixel: zoom*Screen.devicePixelRatio
    signal request(string action, int row)
    function go(key){request(key,-1)}
    function search(){if(details)go("Details"); field.text=query; field.forceActiveFocus(); field.selectAll()}
    function hideSearch(){if(field.activeFocus)root.forceActiveFocus()}
    function reveal(){if(selected>=0) gamesList.positionViewAtIndex(selected,GridView.Contain)}
    function filterMenu(){menuField.clear(); applyFilter()}
    function applyFilter(){shown=channels.filter(c=>!commandSearch||c.title.toLowerCase().includes(menuField.text.toLowerCase())); menuIndex=0}
    function menuStep(delta){if(shown.length){menuIndex=(menuIndex+delta+shown.length)%shown.length; menuView.positionViewAtIndex(menuIndex,ListView.Contain)}}
    function menuActivate(){if(channels.length && menuIndex<shown.length)go(shown[menuIndex].key)}
    function moveTo(row){
        if(!games.length)return
        request('pick',Math.max(0,Math.min(games.length-1,row)))
        reveal()
    }
    function picture(kind,w,h,key){return 'image://lumen/'+kind+'/'+Math.max(1,Math.round(w))+'x'+Math.max(1,Math.round(h))+'/'+key}
    onChannelsChanged: {
        filterMenu()
        if(channels.length){menuOpen=true; if(commandSearch)menuField.forceActiveFocus(); else menuView.forceActiveFocus()}
        // Every action clears the menu; only a closing menu may move the focus.
        else if(menuOpen){menuOpen=false; if(!searching)root.forceActiveFocus()}
    }
    onDetailsChanged: if(details)closeDetails.forceActiveFocus(); else root.forceActiveFocus()
    onQueryChanged: if(field.text!==query)field.text=query
    Keys.onEscapePressed: {if(details && !channels.length && !searching)go('Details');else if(channels.length||searching)go('back');else if(games.length)go('reset')}
    Keys.onPressed: event => {
        if(overlay)return
        const page=gamesList.columns*Math.max(1,Math.floor(gamesList.height/gamesList.step))
        const steps={}
        steps[Qt.Key_Up]=-gamesList.columns; steps[Qt.Key_Down]=gamesList.columns
        steps[Qt.Key_Left]=-1; steps[Qt.Key_Right]=1
        steps[Qt.Key_PageUp]=-page; steps[Qt.Key_PageDown]=page
        steps[Qt.Key_Home]=-games.length; steps[Qt.Key_End]=games.length
        if(event.modifiers===Qt.NoModifier && steps[event.key]!==undefined){event.accepted=true;moveTo(selected+steps[event.key])}
        else if(event.key===Qt.Key_Menu || (event.key===Qt.Key_F10 && event.modifiers===Qt.ShiftModifier)){event.accepted=true;go('Game')}
    }
    FontLoader {id: jersey; source:'Jersey.ttf'}
    component Ink: Text {
        font.family:'DejaVu Sans';color:'#f4f1ff'; font.pixelSize:Math.round(15*root.unit); textFormat:Text.PlainText
        elide:Text.ElideRight; verticalAlignment:Text.AlignVCenter
    }
    component Mono: Ink {font.family:'DejaVu Sans Mono';font.pixelSize:Math.round(12*root.unit);color:root.muted}
    component Rune: Ink {font.family:jersey.name; font.pixelSize:Math.round(32*root.unit)}
    component Key: Press {
        property string action
        unit:root.unit; accent:root.accent; family:jersey.name
        onFired:if(action)root.go(action)
    }
    component Heart: Text {
        text:'♥';color:'#ff7f9c';font.pixelSize:Math.round(14*root.unit);style:Text.Outline;styleColor:'#120c20'
    }

    Item {
        id:stage;scale:root.zoom;transformOrigin:Item.TopLeft;width:root.width/scale;height:root.height/scale
        readonly property real gap: Math.round(14*root.unit)
        readonly property real headerHeight: Math.round(58*root.unit)
        readonly property real footerHeight: Math.round(28*root.unit)
        readonly property real bodyY: headerHeight
        readonly property real bodyHeight: height-headerHeight-footerHeight
        Backdrop {
            anchors.fill:parent;motion:root.motion
            art:root.activeGame&&root.activeGame.hasCover?root.picture('ambient',384,256,root.activeGame.key):''
            contrast:root.stateInfo.theme==='contrast'
            light:root.stateInfo.theme==='light'||(root.stateInfo.theme==='system' && Qt.styleHints.colorScheme===Qt.Light)
        }

        // ---- top bar -------------------------------------------------------
        Item {
            id:header;width:parent.width;height:stage.headerHeight;enabled:!root.overlay
            Rectangle {anchors.fill:parent;color:'#a8090811'}
            Rectangle {anchors.bottom:parent.bottom;width:parent.width;height:1;color:'#52c5a5ff'}
            Rune {id:logo;x:stage.gap;height:parent.height;text:'/// RPGLaunch';color:root.accent;font.pixelSize:Math.round(34*root.unit);elide:Text.ElideNone}
            Mono {id:wired;visible:stage.width>=1100;anchors.left:logo.right;anchors.leftMargin:10;height:parent.height;text:'[ WIRED ]'}
            Rectangle {
                id:searchBox
                anchors.left:wired.visible?wired.right:logo.right;anchors.leftMargin:stage.gap*1.5
                anchors.right:tools.left;anchors.rightMargin:stage.gap
                anchors.verticalCenter:parent.verticalCenter
                height:Math.round(36*root.unit);color:'#d0100c1f'
                border.width:field.activeFocus?2:1;border.color:field.activeFocus?root.accent:'#4a3b6b'
                Mono {x:10;height:parent.height;text:'>';color:root.accent;font.pixelSize:Math.round(15*root.unit)}
                TextInput {
                    id:field;anchors.fill:parent;anchors.leftMargin:28*root.unit;anchors.rightMargin:clear.visible?clear.width+4:8
                    clip:true;selectByMouse:true;activeFocusOnTab:true;color:'white';selectionColor:'#6b4ea3'
                    font.pixelSize:Math.round(15*root.unit);verticalAlignment:TextInput.AlignVCenter
                    onTextEdited:root.go('query:'+text)
                    onAccepted:root.hideSearch()
                    Keys.onUpPressed:root.moveTo(root.selected-gamesList.columns)
                    Keys.onDownPressed:root.moveTo(root.selected+gamesList.columns)
                    Ink {visible:!field.text;anchors.fill:parent;color:root.muted;text:root.stateInfo.placeholder||''}
                }
                Key {id:clear;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;anchors.rightMargin:2
                    height:parent.height-4;visible:!!(root.query||root.stateInfo.filtered);label:'×';action:'reset'}
            }
            Row {
                id:tools;anchors.right:parent.right;anchors.rightMargin:stage.gap;anchors.verticalCenter:parent.verticalCenter;spacing:6*root.unit
                Key {label:'⚙';size:20*root.unit;action:'Settings'}
                Key {framed:true;label:stage.width<620?'≡':'≡  '+(root.stateInfo.commands||'');action:'palette'}
                Rune {id:clock;visible:stage.width>=900;leftPadding:8;height:34*root.unit;font.pixelSize:Math.round(28*root.unit);text:Qt.formatTime(new Date(),'hh:mm');color:root.accent
                    Timer {running:true;repeat:true;interval:10000;onTriggered:clock.text=Qt.formatTime(new Date(),'hh:mm')}
                }
            }
        }

        // ---- library -------------------------------------------------------
        Item {
            id:shelf;enabled:!root.overlay
            visible:!!root.stateInfo.total
            x:stage.gap
            y:root.stacked?hero.y+hero.height+stage.gap*.5:stage.bodyY+stage.gap
            width:root.stacked?stage.width-2*stage.gap:Math.round(Math.max(380,Math.min(900,stage.width*.47)))
            height:stage.height-stage.footerHeight-y
            Rectangle {anchors.fill:parent;color:root.panel;border.width:1;border.color:gamesList.activeFocus?root.accent:'#3d315a'}
            readonly property bool oneLine: width >= tabs.width+chips.width+24
            Row {
                id:tabs;x:6;y:5;spacing:2
                Repeater {
                    // A fixed count keeps the buttons (and keyboard focus) across refreshes.
                    model:3
                    Key {
                        readonly property var tab: root.stateInfo.tabs ? root.stateInfo.tabs[index] : ({})
                        label:tab.title||'';big:true;size:22*root.unit;ghost:true;lit:root.stateInfo.shelf===tab.shelf
                        action:tab.key||''
                        Rectangle {anchors.bottom:parent.bottom;width:parent.width;height:2;color:root.accent;visible:parent.lit}
                    }
                }
            }
            Row {
                id:chips
                x:shelf.width-width-6;y:shelf.oneLine?5:tabs.y+tabs.height+4;spacing:4*root.unit
                Key {framed:true;size:13*root.unit;lit:!!root.stateInfo.engineSet;ghost:true;label:(root.stateInfo.engine||'')+'  ▾';action:'engines'
                    width:Math.min(implicitWidth,150*root.unit)}
                Key {framed:true;size:13*root.unit;label:'⇅ '+(root.stateInfo.order||'');action:'order';width:Math.min(implicitWidth,130*root.unit)}
                Key {label:'▦';size:17*root.unit;ghost:true;framed:true;lit:!!root.stateInfo.tiles;action:'Grid'}
                Key {label:'☰';size:15*root.unit;ghost:true;framed:true;lit:!root.stateInfo.tiles;action:'List'}
            }
            Rectangle {x:6;width:parent.width-12;height:1;y:gamesList.y-5;color:'#44c5a5ff'}
            GridView {
                id:gamesList;objectName:'groveList'
                x:6;y:(shelf.oneLine?tabs.y+tabs.height:chips.y+chips.height)+10
                width:parent.width-12;height:parent.height-y-6;clip:true
                activeFocusOnTab:true;keyNavigationEnabled:false
                model:root.games;currentIndex:-1;boundsBehavior:Flickable.StopAtBounds
                cacheBuffer:Math.round(step*2)
                readonly property bool tiles: !!root.stateInfo.tiles
                readonly property real dense: root.stateInfo.compact?.82:1
                // The saved cover size sets the column width and cell shape.
                readonly property real wanted: Math.max(96,Math.min(280,(root.stateInfo.coverW||180)*.7*root.unit*dense))
                readonly property real shape: Math.max(.45,Math.min(1.5,(root.stateInfo.coverH||240)/(root.stateInfo.coverW||180)*.5625))
                readonly property real usable: width-10
                readonly property int columns: tiles?Math.max(2,Math.floor(usable/wanted)):1
                readonly property real artWidth: Math.floor((usable/columns-12)/2)*2
                readonly property real artHeight: Math.round(artWidth*shape)
                readonly property real captionHeight: Math.round((root.stateInfo.compact?36:40)*root.unit)
                readonly property real step: cellHeight
                cellWidth:Math.floor(usable/columns)
                cellHeight:tiles?artHeight+captionHeight+12:Math.round((root.stateInfo.compact?27:33)*root.unit)
                ScrollBar.vertical:ScrollBar {id:bar;policy:ScrollBar.AsNeeded}
                onWidthChanged:Qt.callLater(root.reveal)
                onHeightChanged:Qt.callLater(root.reveal)
                onCellHeightChanged:Qt.callLater(root.reveal)
                delegate:Item {
                    id:entry;width:gamesList.cellWidth;height:gamesList.cellHeight
                    readonly property bool chosen:index===root.selected
                    Rectangle {
                        anchors.fill:parent;anchors.margins:gamesList.tiles?2:1
                        color:entry.chosen?root.selection:over.containsMouse?'#33c5a5ff':!gamesList.tiles&&index%2?'#12c5a5ff':'transparent'
                        border.width:entry.chosen?(gamesList.tiles?2:1):0;border.color:root.accent
                    }
                    Loader {
                        anchors.fill:parent
                        sourceComponent:gamesList.tiles?tile:row
                    }
                    Component {
                        id:tile
                        Item {
                            Rectangle {
                                x:(parent.width-width)/2;y:6;width:gamesList.artWidth;height:gamesList.artHeight;color:'#171226'
                                // Rendered in 24 px steps, so resizing the window mostly reuses pictures.
                                Image {
                                    id:thumb;anchors.fill:parent
                                    readonly property real renderWidth:Math.ceil(gamesList.artWidth*root.pixel/24)*24
                                    smooth:Math.abs(renderWidth-gamesList.artWidth*root.pixel)>1
                                    source:root.picture('tile',renderWidth,renderWidth*gamesList.shape,modelData.key)
                                }
                                Heart {visible:modelData.favorite;anchors.right:parent.right;anchors.rightMargin:4;y:2}
                            }
                            Column {
                                x:(parent.width-gamesList.artWidth)/2;y:gamesList.artHeight+8;width:gamesList.artWidth
                                Ink {width:parent.width;height:Math.round(gamesList.captionHeight*.55);text:modelData.title
                                    font.pixelSize:Math.round(13*root.unit);font.bold:entry.chosen;color:entry.chosen?'#ffffff':'#e4ddf5'}
                                Mono {width:parent.width;height:Math.round(gamesList.captionHeight*.4);elide:Text.ElideMiddle
                                    text:(modelData.unclear?'↳ ':'')+modelData.hint;font.pixelSize:Math.round(10.5*root.unit)
                                    color:modelData.unclear?root.accent:root.muted}
                            }
                        }
                    }
                    Component {
                        id:row
                        Item {
                            Ink {visible:entry.chosen;text:'›';color:root.accent;x:8;height:parent.height;font.pixelSize:Math.round(20*root.unit)}
                            Ink {x:24*root.unit;height:parent.height;width:parent.width-x-hintText.width-code.width-44*root.unit
                                text:modelData.title;color:entry.chosen?'#ffffff':'#e4ddf5';font.bold:entry.chosen
                                font.pixelSize:Math.round((root.stateInfo.compact?13:14)*root.unit)}
                            Mono {id:hintText;visible:modelData.unclear;width:visible?Math.min(implicitWidth,parent.width*.34):0
                                anchors.right:code.left;anchors.rightMargin:10;height:parent.height;elide:Text.ElideMiddle
                                text:'↳ '+modelData.hint;color:root.accent;font.pixelSize:Math.round(11*root.unit)}
                            Mono {id:code;width:54*root.unit;anchors.right:parent.right;anchors.rightMargin:24*root.unit;height:parent.height
                                horizontalAlignment:Text.AlignRight;text:modelData.short;font.pixelSize:Math.round(11*root.unit)}
                            Heart {visible:modelData.favorite;anchors.right:parent.right;anchors.rightMargin:6;anchors.verticalCenter:parent.verticalCenter}
                        }
                    }
                    MouseArea {id:over;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton;cursorShape:Qt.PointingHandCursor
                        // Rows follow the pointer at once. In the grid the pointer has to rest,
                        // so crossing other covers on the way to Play changes nothing.
                        onPositionChanged:{
                            if(gamesList.moving || entry.chosen){dwell.stop();return}
                            if(!gamesList.tiles){root.request('pick',index);return}
                            dwell.row=index;dwell.restart()
                        }
                        onExited:if(dwell.row===index)dwell.stop()
                        onClicked:mouse=>{dwell.stop();root.request(mouse.button===Qt.RightButton?'Game':'pick',index);gamesList.forceActiveFocus()}
                        onDoubleClicked:mouse=>{if(mouse.button===Qt.LeftButton)root.request('Play',index)}
                    }
                }
                Timer {id:dwell;interval:140;property int row:-1;onTriggered:root.request('pick',row)}
            }
            Column {
                anchors.centerIn:gamesList;visible:!root.games.length;spacing:12;width:gamesList.width
                Rune {width:parent.width;horizontalAlignment:Text.AlignHCenter;text:root.stateInfo.noMatch||'';color:root.accent}
                Key {anchors.horizontalCenter:parent.horizontalCenter;label:root.stateInfo.empty||'';action:'reset';framed:true}
            }
        }

        // ---- selected game ---------------------------------------------------
        Item {
            id:hero;visible:!!root.activeGame;enabled:!root.overlay
            x:root.stacked?stage.gap:shelf.x+shelf.width+stage.gap*1.5
            y:stage.bodyY+stage.gap
            width:stage.width-x-(root.stacked?stage.gap:stage.gap*1.5)
            height:!root.stateInfo.total?0:root.stacked?Math.round(stage.bodyHeight*(activeHeight>.9?.5:.45)):stage.bodyHeight-stage.gap
            readonly property real activeHeight: root.activeGame?root.activeGame.nh/root.activeGame.nw:.75
            // Wide and short: cover beside the text instead of above it.
            readonly property bool side: width > height*1.75
            readonly property bool tight: height < 420*root.unit
            readonly property real areaWidth: side?Math.round(width*.54):width
            readonly property real areaHeight: side?height:Math.max(60,height-info.height-stage.gap-6-Math.round(14*root.unit))
            readonly property real captionSpace: Math.round(22*root.unit)
            readonly property real nativeWidth: root.activeGame?root.activeGame.nw:4
            readonly property real nativeHeight: root.activeGame?root.activeGame.nh:3
            // Whole cover, never cropped. Snap to a whole multiple when that
            // costs little size; the image provider keeps other factors crisp.
            readonly property real factor: {
                let s=Math.min((areaWidth-8)*root.pixel/nativeWidth,(areaHeight-captionSpace-6)*root.pixel/nativeHeight,6)
                const whole=Math.floor(s)
                return whole>=1 && whole/s>=.84 ? whole : Math.max(.01,s)
            }
            readonly property real artWidth: Math.round(nativeWidth*factor)/root.pixel
            readonly property real artHeight: Math.round(nativeHeight*factor)/root.pixel
            readonly property real offset: side?0:Math.max(0,Math.round((height-captionSpace-artHeight-stage.gap-6-info.height)*(root.stacked?0:.42)))

            Item {
                id:window
                width:hero.artWidth;height:hero.artHeight+hero.captionSpace
                x:Math.round((hero.areaWidth-width)/2)
                y:hero.side?Math.round((hero.height-height)/2):hero.offset
                Mono {height:hero.captionSpace-4;width:parent.width*.7;color:root.accent
                    text:'// '+String(root.selected+1).padStart(2,'0')+(root.activeGame&&root.activeGame.hasCover?'':'  no signal')}
                Mono {visible:!!root.activeGame&&root.activeGame.hasCover&&parent.width>190;anchors.right:parent.right;height:hero.captionSpace-4
                    text:root.activeGame?root.activeGame.nw+'×'+root.activeGame.nh:''}
                Item {
                    y:hero.captionSpace;width:hero.artWidth;height:hero.artHeight
                    Repeater {
                        model:3
                        Rectangle {anchors.fill:parent;anchors.margins:-(index+1)*3;color:'transparent';border.width:3;border.color:'#000000';opacity:.34-index*.1}
                    }
                    Rectangle {anchors.fill:parent;anchors.margins:-1;color:'transparent';border.width:1;border.color:'#8a70bd'}
                    Image {
                        id:cover;anchors.fill:parent;smooth:false
                        source:root.activeGame?root.picture('art',hero.artWidth*root.pixel,hero.artHeight*root.pixel,root.activeGame.key):''
                    }
                    Rectangle {id:sweep;width:parent.width;height:2;color:root.accent;opacity:0}
                    Repeater {
                        model:4
                        Item {
                            x:index%2?cover.width+5:-6;y:index>1?cover.height+5:-6
                            Rectangle {width:13;height:2;color:root.accent;x:index%2?-12:0}
                            Rectangle {width:2;height:13;color:root.accent;y:index>1?-11:0;x:index%2?-1:0}
                        }
                    }
                }
            }
            // One thin scan line when the signal changes.
            property string signalKey: root.activeGame?root.activeGame.key:''
            onSignalKeyChanged: if(root.motion && visible)tune.restart()
            ParallelAnimation {
                id:tune
                NumberAnimation {target:cover;property:'opacity';from:.35;to:1;duration:180}
                NumberAnimation {target:sweep;property:'y';from:0;to:hero.artHeight;duration:240;easing.type:Easing.OutQuad}
                NumberAnimation {target:sweep;property:'opacity';from:.8;to:0;duration:240}
            }

            Rectangle {
                anchors.fill:info;anchors.margins:-Math.round(10*root.unit);color:'#a60a0814'
                Rectangle {width:2;height:parent.height;color:root.accent}
            }
            Column {
                id:info
                x:hero.side?hero.areaWidth+stage.gap*1.5:Math.round((hero.width-width)/2)
                y:hero.side?Math.round((hero.height-height)/2):window.y+window.height+stage.gap+6
                width:hero.side?hero.width-hero.areaWidth-stage.gap*1.5-10:Math.min(hero.width-20,620*root.unit)
                spacing:Math.round((hero.tight?3:6)*root.unit)
                Rune {
                    width:parent.width;text:root.activeGame?root.activeGame.title:''
                    wrapMode:Text.Wrap;maximumLineCount:2;lineHeight:.9
                    font.pixelSize:Math.round((text.length>48||hero.tight||root.stacked?31:text.length>24?40:50)*root.unit)
                }
                Ink {width:parent.width;color:'#ded6fa';text:root.activeGame?root.activeGame.label+'   /   '+root.activeGame.stats:''
                    font.pixelSize:Math.round(13*root.unit)}
                Mono {width:parent.width;elide:Text.ElideMiddle;text:root.activeGame?root.activeGame.path:''}
                Item {height:4*root.unit;width:1}
                Row {
                    spacing:9*root.unit
                    Key {label:'▶  '+(root.stateInfo.play||'');big:true;lit:true;framed:true;width:Math.min(196*root.unit,info.width-2*(height+9*root.unit));height:(hero.tight?40:48)*root.unit;action:'Play'}
                    Key {label:root.activeGame&&root.activeGame.favorite?'♥':'♡';size:22*root.unit;ink:root.activeGame&&root.activeGame.favorite?'#ff7f9c':'white';framed:true;width:height;height:(hero.tight?40:48)*root.unit;action:'Favorite'}
                    Key {label:'•••';size:13*root.unit;framed:true;width:height;height:(hero.tight?40:48)*root.unit;action:'Game'}
                }
            }
        }

        // ---- empty library ---------------------------------------------------
        Item {
            visible:!root.stateInfo.total;enabled:!root.overlay
            y:stage.bodyY;width:parent.width;height:stage.bodyHeight
            Rectangle {anchors.centerIn:parent;width:Math.min(520*root.unit,parent.width-32);height:welcome.height+56;color:root.panel;border.color:'#5d4b80';border.width:1}
            Column {
                id:welcome;anchors.centerIn:parent;width:Math.min(470*root.unit,parent.width-64);spacing:14*root.unit
                Rune {width:parent.width;horizontalAlignment:Text.AlignHCenter;text:root.stateInfo.noGames||'';color:root.accent;font.pixelSize:Math.round(40*root.unit);wrapMode:Text.Wrap}
                Ink {width:parent.width;horizontalAlignment:Text.AlignHCenter;wrapMode:Text.Wrap;text:root.stateInfo.drop||'';color:root.muted}
                Key {anchors.horizontalCenter:parent.horizontalCenter;label:'+  '+(root.stateInfo.empty||'');lit:true;framed:true;height:44*root.unit;action:'reset'}
                Mono {width:parent.width;horizontalAlignment:Text.AlignHCenter;text:'Ctrl+O  ·  Ctrl+K'}
            }
        }

        // ---- status line -------------------------------------------------------
        Item {
            y:stage.height-stage.footerHeight;width:parent.width;height:stage.footerHeight;enabled:!root.overlay
            Rectangle {anchors.fill:parent;color:'#b0090811'}
            Mono {id:count;x:stage.gap;height:parent.height;text:root.games.length+'  '+(root.stateInfo.count||'')}
            Row {
                id:paging;anchors.left:count.right;anchors.leftMargin:8;anchors.verticalCenter:parent.verticalCenter
                visible:gamesList.contentHeight>gamesList.height+1
                Key {label:'⌃';height:parent.parent.height-2;onFired:gamesList.contentY=Math.max(gamesList.originY,gamesList.contentY-gamesList.step)}
                Key {label:'⌄';height:parent.parent.height-2;onFired:gamesList.contentY=Math.min(gamesList.originY+Math.max(0,gamesList.contentHeight-gamesList.height),gamesList.contentY+gamesList.step)}
            }
            Mono {anchors.left:paging.visible?paging.right:count.right;anchors.leftMargin:16;anchors.right:legend.left;anchors.rightMargin:12;height:parent.height;text:root.progress;color:root.accent}
            Mono {id:legend;anchors.right:parent.right;anchors.rightMargin:stage.gap;height:parent.height;visible:stage.width>=700&&!!root.games.length
                text:'←↑↓→   Tab   Enter ▶   Ctrl+F ⌕   Ctrl+K ≡'}
        }

        // ---- menus and details -------------------------------------------------
        Rectangle {
            anchors.fill:parent;color:'#d207050e';visible:opacity>0;opacity:root.overlay?1:0;enabled:root.overlay
            Behavior on opacity {enabled:root.motion;NumberAnimation{duration:125}}
            MouseArea {anchors.fill:parent;hoverEnabled:true;onClicked:if(root.channels.length)root.go('back');else root.go('Details')}
            Rectangle {
                anchors.centerIn:parent;width:Math.min(560*root.unit,stage.width*.92)
                height:Math.min(stage.height*.86,root.details&&!root.channels.length?430*root.unit:menuView.y+Math.max(1,root.shown.length)*menuView.row+14)
                color:'#fa100d1d';border.color:root.accent;border.width:1
                MouseArea {anchors.fill:parent}
                Rune {x:20;y:10;width:parent.width-80;color:root.accent;text:root.channels.length?root.caption:root.activeGame?root.activeGame.title:''}
                Key {id:closeDetails;anchors.right:parent.right;anchors.rightMargin:8;y:10;label:'×';action:root.channels.length?'back':'Details'}
                Rectangle {
                    x:18;y:56*root.unit;width:parent.width-36;height:40*root.unit;color:'#1b1530';border.color:root.accent
                    visible:root.channels.length>0&&root.commandSearch
                    TextInput {
                        id:menuField;anchors.fill:parent;anchors.margins:8;clip:true;color:'white';selectByMouse:true
                        font.pixelSize:Math.round(15*root.unit);verticalAlignment:TextInput.AlignVCenter
                        onTextEdited:root.applyFilter()
                        onAccepted:root.menuActivate()
                        Keys.onUpPressed:root.menuStep(-1)
                        Keys.onDownPressed:root.menuStep(1)
                    }
                }
                ListView {
                    id:menuView
                    readonly property real row: Math.round(34*root.unit)
                    x:14;y:(root.channels.length&&root.commandSearch?104:58)*root.unit;width:parent.width-28;height:parent.height-y-10
                    clip:true;model:root.shown;visible:root.channels.length>0;currentIndex:root.menuIndex;keyNavigationEnabled:false
                    boundsBehavior:Flickable.StopAtBounds
                    ScrollBar.vertical:ScrollBar{}
                    Keys.onUpPressed:root.menuStep(-1)
                    Keys.onDownPressed:root.menuStep(1)
                    Keys.onReturnPressed:root.menuActivate()
                    Keys.onTabPressed:root.menuStep(1)
                    Keys.onBacktabPressed:root.menuStep(-1)
                    delegate:Rectangle {
                        width:ListView.view.width;height:menuView.row
                        color:index===root.menuIndex?root.selection:'transparent'
                        border.width:index===root.menuIndex?1:0;border.color:root.accent
                        Ink {anchors.fill:parent;anchors.leftMargin:12;anchors.rightMargin:12;text:modelData.title}
                        MouseArea {anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                            onPositionChanged:root.menuIndex=index
                            onClicked:root.go(modelData.key)}
                    }
                }
                ScrollView {
                    x:20;y:60*root.unit;width:parent.width-40;height:parent.height-y-16;visible:!root.channels.length;contentWidth:availableWidth
                    TextArea {background:Rectangle{color:'#1b1530'} font.pixelSize:Math.round(14*root.unit)
                        text:root.activeGame?root.activeGame.title+'\n'+root.activeGame.label+'\n'+root.activeGame.path+'\n\n'+root.activeGame.info:''
                        wrapMode:TextEdit.Wrap;readOnly:true;selectByMouse:true;color:'white';activeFocusOnTab:true}
                }
            }
        }
    }
}
