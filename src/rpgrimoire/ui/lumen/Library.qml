import QtQuick
import QtQuick.Controls
import QtQuick.Window

Rectangle {
    id: root
    color: '#090811'
    property var games: []
    property int selected: -1
    property int listStart: 0
    property var stateInfo: ({})
    property string progress: ''
    property string query: ''
    property bool focused: false        // set from the window's activation
    property bool playing: false        // a game launched from here is running
    property real symbolShape: 0        // width/height of symbol.png; 0: the eye
    property bool commandSearch: false
    property string caption: ''
    property var channels: []
    property var shown: []
    property int menuIndex: 0
    property int menuDepth: 1          // more than 1: Esc goes back one page
    property bool menuOpen: false
    property bool searchOpen: false
    property Item opener: null
    property string footnote: ''
    readonly property bool searching: field.activeFocus
    readonly property bool overlay: channels.length > 0
    readonly property var activeGame: selected>=0 && selected<games.length ? games[selected] : null
    readonly property color accent: stateInfo.accent==='mint'?'#89f5d5':'#c5a5ff'
    readonly property color selection: stateInfo.accent==='mint'?'#f0123a33':'#f0352552'
    readonly property color line: stateInfo.theme==='contrast'?'#b9a8e0':'#3cc5a5ff'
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
    function search(){if(overlay)go('close'); searchOpen=true; field.text=query; field.forceActiveFocus(); field.selectAll()}
    function hideSearch(){if(field.activeFocus)root.forceActiveFocus()}
    // Keyboard moves keep the selection whole. Once the person scrolls away,
    // nothing but the keyboard brings the list back to it.
    property bool following: true
    property real wheelStamp: 0         // set by the window before each wheel event
    property real pointerX: -1
    property real pointerY: -1
    // Where the view must be for the selected game to be whole.
    function place(){
        if(selected<0 || selected>=games.length)return null
        gamesList.forceLayout()
        const top=gamesList.originY+Math.floor(selected/gamesList.columns)*gamesList.step
        const now=scroller.heading()
        return Math.min(top,Math.max(now,top+gamesList.step-gamesList.height))
    }
    function reveal(){following=true; const y=place(); if(y!==null)scroller.goTo(y)}
    // The same without motion: after a refresh or a change of geometry.
    function settle(){following=true; const y=place(); if(y!==null)scroller.jump(y)}
    function keep(){if(following)settle(); else gamesList.returnToBounds()}
    // A refresh that lists the same games puts the view back where it was.
    function keepPlace(y){gamesList.forceLayout(); scroller.jump(y); if(following)settle()}
    function filterMenu(){menuField.clear(); applyFilter()}
    // Rows one level down stay out of sight until something is typed.
    function applyFilter(){
        const q=commandSearch?menuField.text.trim().toLowerCase():''
        shown=channels.filter(c=>q?c.terms.includes(q):!c.hidden); menuIndex=0
    }
    function menuSide(right){
        const row=shown[menuIndex]
        if(right){if(row&&row.sub){go(row.key);return true}}
        else if(menuDepth>1){go('back');return true}
        return false
    }
    function menuStep(delta){if(shown.length){menuIndex=(menuIndex+delta+shown.length)%shown.length; menuView.positionViewAtIndex(menuIndex,ListView.Contain)}}
    function menuActivate(){if(channels.length && menuIndex<shown.length)go(shown[menuIndex].key)}
    function moveTo(row){
        if(!games.length)return
        request('pick',Math.max(0,Math.min(games.length-1,row)))
        reveal()
    }
    function picture(kind,w,h,key){return 'image://lumen/'+kind+'/'+Math.max(1,Math.round(w))+'x'+Math.max(1,Math.round(h))+'/'+key}
    onChannelsChanged: {
        // While closing, the last page stays drawn for the fade.
        if(channels.length){filterMenu(); menuOpen=true; if(commandSearch)menuField.forceActiveFocus(); else menuView.forceActiveFocus(); if(motion)turnPage.restart()}
        // Every action clears the menu; only a closing menu may move the focus.
        else if(menuOpen){menuOpen=false; if(!searching){root.forceActiveFocus(); Qt.callLater(restoreFocus)}}
    }
    // A menu opened from a button by keyboard hands the focus back to it.
    function restoreFocus(){
        if(channels.length)return       // a submenu replaced it: keep waiting
        if(!searching && opener && opener.visible)opener.forceActiveFocus()
        opener=null
    }
    onQueryChanged: if(field.text!==query)field.text=query
    Keys.onEscapePressed: {if(channels.length||searching)go('back');else if(games.length)go('reset')}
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
        Accessible.role:Accessible.Button
        onFired:{
            if(!action)return
            root.opener=activeFocus?this:null
            root.go(action)
            if(!root.channels.length)root.opener=null
        }
    }

    Item {
        id:stage;scale:root.zoom;transformOrigin:Item.TopLeft;width:root.width/scale;height:root.height/scale
        readonly property real margin: Math.round(Math.max(20,Math.min(48,width*.03)))
        readonly property real headerHeight: Math.round(72*root.unit)
        readonly property real bodyY: headerHeight
        readonly property real bodyHeight: height-headerHeight-margin
        Backdrop {
            anchors.fill:parent;motion:root.motion
            art:root.activeGame&&root.activeGame.hasCover?root.picture('ambient',384,256,root.activeGame.key):''
            contrast:root.stateInfo.theme==='contrast'
            light:root.stateInfo.theme==='light'||(root.stateInfo.theme==='system' && Qt.styleHints.colorScheme===Qt.Light)
        }

        // ---- top: the symbol, a magnifier, a menu --------------------------
        Item {
            id:header;width:parent.width;height:stage.headerHeight;enabled:!root.overlay
            Mark {
                objectName:'mark'
                // The picture keeps a margin for the glitch: pull it back to the edge.
                x:stage.margin-Math.round(6*root.unit);anchors.verticalCenter:parent.verticalCenter
                // A user's own symbol gets a taller box, shaped after the picture.
                height:Math.round(shape>0?58*root.unit:width*32/58)
                width:Math.round(shape>0?Math.min(132,52*shape+12)*root.unit:66*root.unit)
                shape:root.symbolShape
                accent:root.accent;pixel:root.pixel;live:root.motion&&root.focused&&!root.playing
                direct:!root.overlay
            }
            Rectangle {
                id:searchBox
                readonly property bool open: root.searchOpen || field.activeFocus || !!field.text
                visible:open
                anchors.right:menuKey.left;anchors.rightMargin:8*root.unit
                anchors.verticalCenter:parent.verticalCenter
                width:Math.min(380*root.unit,stage.width*.46);height:Math.round(38*root.unit);color:'#e0100c1f'
                Rectangle {anchors.bottom:parent.bottom;width:parent.width;height:field.activeFocus?2:1;color:field.activeFocus?root.accent:root.line}
                TextInput {
                    id:field;anchors.fill:parent;anchors.leftMargin:12*root.unit;anchors.rightMargin:clear.visible?clear.width+4:8
                    clip:true;selectByMouse:true;activeFocusOnTab:searchBox.open;color:'white';selectionColor:'#6b4ea3'
                    font.pixelSize:Math.round(15*root.unit);verticalAlignment:TextInput.AlignVCenter
                    onActiveFocusChanged:if(!activeFocus)root.searchOpen=false
                    onTextEdited:root.go('query:'+text)
                    onAccepted:root.hideSearch()
                    Keys.onUpPressed:root.moveTo(root.selected-gamesList.columns)
                    Keys.onDownPressed:root.moveTo(root.selected+gamesList.columns)
                    Ink {visible:!field.text;anchors.fill:parent;color:root.muted;text:root.stateInfo.placeholder||''}
                }
                Key {id:clear;anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter
                    height:parent.height-4;visible:!!root.query;label:'×';action:'reset';Accessible.name:root.stateInfo.clearText||''}
            }
            Key {
                id:searchKey
                anchors.right:menuKey.left;anchors.rightMargin:4*root.unit;anchors.verticalCenter:parent.verticalCenter
                visible:!searchBox.open&&!!root.stateInfo.total;width:40*root.unit;height:40*root.unit
                action:'Search';Accessible.name:root.stateInfo.searchName||''
                Rectangle {x:parent.width*.3;y:parent.height*.27;width:parent.width*.32;height:width;radius:width/2;color:'transparent';border.width:2;border.color:searchKey.ink}
                Rectangle {x:parent.width*.53;y:parent.height*.6;width:parent.width*.22;height:2;color:searchKey.ink;rotation:45}
            }
            Key {
                id:menuKey
                anchors.right:parent.right;anchors.rightMargin:stage.margin-10*root.unit;anchors.verticalCenter:parent.verticalCenter
                width:40*root.unit;height:40*root.unit;label:'≡';size:24*root.unit;action:'palette';Accessible.name:root.stateInfo.commands||''
            }
        }

        // ---- library: covers and their names -------------------------------
        Item {
            id:shelf;enabled:!root.overlay
            visible:!!root.stateInfo.total
            x:stage.margin
            y:root.stacked?hero.y+hero.height+gap:stage.bodyY
            width:root.stacked?stage.width-2*stage.margin
                 :gamesList.tiles?Math.max(260,columns*(artWide+spacing)-spacing)
                 :Math.round(Math.max(300,Math.min(760,stage.width*.37)))
            height:stage.height-y-(root.stacked?stage.margin:Math.round(stage.margin*.5))

            // Grid geometry depends only on the window and the saved cover
            // size, so the cover and the grid can both be laid out from it.
            readonly property real dense: root.stateInfo.compact?.8:1
            readonly property real wanted: Math.max(110,Math.min(380,(root.stateInfo.coverW||180)*1.2*root.unit*dense))
            readonly property real shape: Math.max(.45,Math.min(1.5,(root.stateInfo.coverH||240)/(root.stateInfo.coverW||180)*.5625))
            readonly property real spacing: 2*Math.round((root.stateInfo.compact?8:13)*root.unit)
            readonly property real headroom: Math.round(44*root.unit)
            readonly property real gap: Math.round(stage.margin*.6)
            readonly property real pad: Math.round(5*root.unit)       // room for the selection frame
            readonly property real nameGap: Math.round(7*root.unit)
            readonly property real nameHigh: Math.round(19*root.unit)
            readonly property real chrome: pad+nameGap+nameHigh+Math.round(5*root.unit)
            // Side by side: as many whole rows as come closest to the wanted size,
            // then stretched to fill the height, so no band is left empty below.
            readonly property real sideRoom: Math.max(1,stage.height-stage.bodyY-Math.round(stage.margin*.5)-headroom)
            readonly property int sideRows: Math.max(1,Math.round(sideRoom/(wanted*shape+chrome)))
            readonly property real sideHigh: Math.max(40,Math.floor(sideRoom/sideRows)-chrome)
            readonly property real widthCap: stage.width*(stage.width<1000?.42:.48)
            readonly property int sideColumns: {
                const fit=Math.min(Math.round((stage.width*.4+spacing)/(sideHigh/shape+spacing)),
                    Math.floor((widthCap+spacing)/(sideHigh/shape+spacing)))
                // Six games at a glance when the window has the width for it.
                const six=Math.ceil(6/sideRows)
                return Math.max(2,fit, six*(sideHigh/shape+spacing)-spacing<=widthCap?six:0)
            }
            // Stacked: columns follow the width; the cover above takes what is left.
            readonly property real topShare: stage.bodyHeight*(hero.activeHeight>.9?.52:.46)
            readonly property real stackedRoom: Math.max(1,stage.bodyHeight-topShare-gap-headroom)
            readonly property real stackedWidth: stage.width-2*stage.margin
            readonly property int stackedColumns: Math.max(2,Math.floor((stackedWidth+spacing)/(wanted+spacing)),
                Math.ceil((stackedWidth+spacing)/(Math.max(130,(stackedRoom/2-spacing)/shape)+spacing)))
            readonly property int columns: root.stacked?stackedColumns:sideColumns
            readonly property real artWide: 2*Math.floor((root.stacked
                ?Math.floor((stackedWidth+spacing)/columns)-spacing
                :Math.min(sideHigh/shape,(widthCap+spacing)/columns-spacing))/2)
            readonly property real cellTall: Math.round(artWide*shape)+chrome
            readonly property int stackedRows: Math.max(1,Math.floor(stackedRoom/cellTall))
            // Where the last row of names ends: the large cover ends there too.
            readonly property real rowsShown: Math.max(1,Math.floor((height-headroom)/cellTall))
            readonly property real namesEnd: headroom+rowsShown*cellTall-Math.round(5*root.unit)
            Key {
                id:viewKey;x:-8*root.unit
                label:root.stateInfo.viewLabel||'';big:true;size:22*root.unit;action:'view';trailing:18*root.unit
                width:Math.min(implicitWidth,shelf.width-40*root.unit)
                Ink {anchors.right:parent.right;anchors.rightMargin:8*root.unit;height:parent.height;text:'▾';color:root.muted;font.pixelSize:Math.round(12*root.unit)}
            }
            Key {anchors.left:viewKey.right;anchors.leftMargin:4;visible:!!root.stateInfo.filtered;label:'×';action:'reset';Accessible.name:root.stateInfo.clearText||''}
            GridView {
                id:gamesList;objectName:'groveList'
                readonly property bool tiles: !!root.stateInfo.tiles
                readonly property int columns: tiles?shelf.columns:1
                readonly property real artWidth: shelf.artWide
                readonly property real artHeight: Math.round(artWidth*shelf.shape)
                readonly property real step: cellHeight
                readonly property real room: Math.max(1,shelf.height-shelf.headroom)
                x:tiles?-shelf.spacing/2:0;y:shelf.headroom
                cellWidth:!tiles?shelf.width:root.stacked?Math.floor((shelf.width+shelf.spacing)/columns):artWidth+shelf.spacing
                cellHeight:tiles?shelf.cellTall:Math.round((root.stateInfo.compact?34:44)*root.unit)
                width:cellWidth*columns
                // The view rests anywhere: covers may be cut by either edge.
                height:room
                clip:true
                activeFocusOnTab:true;keyNavigationEnabled:false
                model:root.games;currentIndex:-1;boundsBehavior:Flickable.StopAtBounds
                cacheBuffer:Math.round(step*3)
                readonly property bool busy: scroller.busy || bar.pressed || moving
                onBusyChanged:if(busy)dwell.stop()
                ScrollBar.vertical:ScrollBar {
                    id:bar;objectName:'libraryBar'
                    policy:gamesList.contentHeight>gamesList.height+1?ScrollBar.AlwaysOn:ScrollBar.AlwaysOff
                    parent:shelf;x:shelf.width+Math.round(8*root.unit)-3;y:gamesList.y;height:gamesList.height
                    implicitWidth:16;padding:0
                    minimumSize:Math.min(.5,40*root.unit/Math.max(1,height))
                    onPressedChanged:if(pressed){scroller.stop();root.following=false}
                    // A thin wire with a bead that thickens under the pointer.
                    background:Item {
                        Rectangle {anchors.horizontalCenter:parent.horizontalCenter;width:1;height:parent.height;color:root.line;opacity:.55}
                    }
                    contentItem:Item {
                        implicitWidth:16;implicitHeight:40
                        Rectangle {
                            anchors.horizontalCenter:parent.horizontalCenter;height:parent.height
                            width:bar.pressed||bar.hovered?8:4;radius:width/2;color:root.accent
                            opacity:bar.pressed?1:bar.hovered?.85:scroller.busy?.65:.34
                            Behavior on width {enabled:root.motion;NumberAnimation{duration:140;easing.type:Easing.OutCubic}}
                            Behavior on opacity {enabled:root.motion;NumberAnimation{duration:220}}
                        }
                    }
                }
                onWidthChanged:Qt.callLater(root.keep)
                onHeightChanged:Qt.callLater(root.keep)
                onCellHeightChanged:Qt.callLater(root.keep)
                delegate:Item {
                    id:entry;width:gamesList.cellWidth;height:gamesList.cellHeight
                    readonly property bool chosen:index===root.selected
                    readonly property bool hot:over.containsMouse&&!gamesList.busy
                    property real lock:chosen?1:0
                    Behavior on lock {enabled:root.motion;NumberAnimation{duration:210;easing.type:Easing.OutCubic}}
                    Loader {
                        anchors.fill:parent
                        sourceComponent:gamesList.tiles?tile:row
                    }
                    Component {
                        id:tile
                        Item {
                            Item {
                                id:art
                                anchors.horizontalCenter:parent.horizontalCenter;y:shelf.pad
                                width:gamesList.artWidth;height:gamesList.artHeight
                                Rectangle {anchors.fill:parent;color:'#171226'}
                                // Rendered in 24 px steps, so resizing the window mostly reuses pictures.
                                Image {
                                    anchors.fill:parent
                                    readonly property real renderWidth:Math.ceil(gamesList.artWidth*root.pixel/24)*24
                                    smooth:Math.abs(renderWidth-gamesList.artWidth*root.pixel)>1
                                    source:root.picture('tile',renderWidth,renderWidth*shelf.shape,modelData.key)
                                }
                                // Everything but the selected game steps back.
                                Rectangle {
                                    anchors.fill:parent;color:'#090811';opacity:entry.chosen?0:entry.hot?.06:.2
                                    Behavior on opacity {enabled:root.motion;NumberAnimation{duration:190}}
                                }
                                // The frame closes in on the chosen cover, and fades out behind.
                                Rectangle {
                                    objectName:entry.chosen?'chosenFrame':''
                                    visible:entry.lock>0;opacity:entry.lock
                                    anchors.fill:parent;anchors.margins:-Math.round(5*root.unit*(2-entry.lock))
                                    color:'transparent';border.width:2;border.color:gamesList.activeFocus?'#ffffff':root.accent
                                }
                            }
                            Ink {
                                objectName:'tileName'
                                anchors.horizontalCenter:parent.horizontalCenter
                                y:art.y+art.height+shelf.nameGap;width:art.width;height:shelf.nameHigh
                                horizontalAlignment:Text.AlignHCenter;maximumLineCount:1
                                text:modelData.title.replace(/\s+/g,' ')
                                font.pixelSize:Math.round(13*root.unit);font.bold:entry.chosen
                                color:entry.chosen?'#ffffff':entry.hot?'#f4f1ff':root.muted
                                Behavior on color {enabled:root.motion;ColorAnimation{duration:190}}
                                style:Text.Raised;styleColor:'#d0000000'
                            }
                        }
                    }
                    Component {
                        id:row
                        Item {
                            Rectangle {
                                anchors.fill:parent;anchors.margins:1;color:entry.chosen?root.selection:entry.hot?'#1fc5a5ff':'#00352552'
                                Behavior on color {enabled:root.motion;ColorAnimation{duration:170}}
                            }
                            Rectangle {
                                visible:entry.lock>0;opacity:entry.lock;x:0;width:2
                                height:Math.round((parent.height-2)*entry.lock);anchors.verticalCenter:parent.verticalCenter
                                color:gamesList.activeFocus?'#ffffff':root.accent
                            }
                            Ink {x:16*root.unit;height:parent.height;width:parent.width-x-10*root.unit;elide:Text.ElideRight
                                text:modelData.title;color:entry.chosen?'#ffffff':root.muted
                                Behavior on color {enabled:root.motion;ColorAnimation{duration:170}}
                                font.pixelSize:Math.round((root.stateInfo.compact?14:16)*root.unit)}
                        }
                    }
                    Accessible.role:Accessible.ListItem;Accessible.name:modelData.title
                    MouseArea {id:over;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton;cursorShape:Qt.PointingHandCursor
                        // Rows follow the pointer at once. In the grid the pointer has to rest,
                        // so crossing other covers on the way to Play changes nothing.
                        onPositionChanged:mouse=>{
                            // Covers scrolling under a resting pointer also arrive here:
                            // only a pointer that really moved counts.
                            const at=over.mapToItem(null,mouse.x,mouse.y)
                            if(Math.abs(at.x-root.pointerX)+Math.abs(at.y-root.pointerY)<2)return
                            root.pointerX=at.x;root.pointerY=at.y
                            if(gamesList.busy || entry.chosen){dwell.stop();return}
                            if(!gamesList.tiles){root.request('pick',index);return}
                            dwell.row=index;dwell.restart()
                        }
                        onExited:if(dwell.row===index)dwell.stop()
                        onClicked:mouse=>{dwell.stop();root.opener=null;root.request(mouse.button===Qt.RightButton?'Game':'pick',index);if(mouse.button!==Qt.RightButton)gamesList.forceActiveFocus()}
                        onDoubleClicked:mouse=>{if(mouse.button===Qt.LeftButton)root.request('Play',index)}
                    }
                }
                Timer {id:dwell;interval:140;property int row:-1;onTriggered:if(!gamesList.busy)root.request('pick',row)}
            }
            Glide {
                id:scroller;objectName:'glide'
                x:gamesList.x;y:gamesList.y;width:gamesList.width;height:gamesList.height
                view:gamesList;motion:root.motion;pixel:root.pixel;stamp:root.wheelStamp;notch:Math.round(110*root.unit)
                onMoved:root.following=false
            }
            // Only where an edge actually cuts a row, and only as much as it does:
            // at rest on a row boundary the library looks as it always did.
            component Fade: Rectangle {
                property bool upper: true
                readonly property real past: gamesList.contentY-gamesList.originY
                readonly property real hidden: upper?past:gamesList.contentHeight-gamesList.height-past
                readonly property real sliver: (upper?past:past+gamesList.height)%Math.max(1,gamesList.step)
                readonly property real ramp: Math.min(24,gamesList.step/3)
                x:gamesList.x;width:gamesList.width;height:Math.round(Math.min(26*root.unit,gamesList.step*.6))
                y:upper?gamesList.y:gamesList.y+gamesList.height-height
                opacity:hidden<1?0:Math.max(0,Math.min(1,(sliver-shelf.pad)/ramp,(gamesList.step-sliver)/ramp))
                visible:opacity>0
                gradient:Gradient {
                    GradientStop {position:0;color:upper?'#8c090811':'#00090811'}
                    GradientStop {position:1;color:upper?'#00090811':'#8c090811'}
                }
            }
            Fade {objectName:'fadeTop'}
            Fade {objectName:'fadeBottom';upper:false}
            Column {
                // Centred on the window: with no matches the right side is empty too.
                y:shelf.headroom+48*root.unit;visible:!root.games.length;spacing:18*root.unit;width:stage.width-2*stage.margin
                Rune {width:parent.width;horizontalAlignment:Text.AlignHCenter;text:root.stateInfo.noMatch||'';color:root.muted}
                Key {anchors.horizontalCenter:parent.horizontalCenter;label:root.stateInfo.empty||'';action:'reset';framed:true}
            }
        }

        // ---- selected game: the cover, its name, three buttons -------------
        // Side by side it starts at the first cover and ends at the last name.
        Item {
            id:hero;visible:!!root.activeGame;enabled:!root.overlay
            readonly property bool aligned: !root.stacked && gamesList.tiles
            x:root.stacked?stage.margin:shelf.x+shelf.width+stage.margin*1.6
            y:aligned?stage.bodyY+shelf.headroom+shelf.pad:stage.bodyY
            width:stage.width-x-stage.margin
            height:!root.stateInfo.total?0
                  :root.stacked?Math.round(stage.bodyHeight-shelf.gap-shelf.headroom
                      -(gamesList.tiles?shelf.stackedRows*shelf.cellTall:stage.bodyHeight-shelf.topShare-shelf.gap-shelf.headroom))
                  :aligned?shelf.namesEnd-shelf.headroom-shelf.pad:stage.bodyHeight
            readonly property real activeHeight: root.activeGame?root.activeGame.nh/root.activeGame.nw:.75
            // Wide and short: cover beside the text instead of above it.
            readonly property bool side: width > height*1.75
            readonly property bool tight: height < 420*root.unit
            readonly property real spacing: Math.round((tight?14:28)*root.unit)
            readonly property real areaWidth: side?Math.round(width*.58):width
            // The text block at rest, summed from its parts: while its height is
            // still easing, the cover must not be rendered again at every step.
            readonly property real infoHeight: title.height+breath.height+actions.high+2*info.spacing
            readonly property real areaHeight: side?height:Math.max(60,height-infoHeight-spacing)
            readonly property real nativeWidth: root.activeGame?root.activeGame.nw:4
            readonly property real nativeHeight: root.activeGame?root.activeGame.nh:3
            // Whole cover, never cropped. Snap to a whole multiple when that
            // costs little size; the image provider keeps other factors crisp.
            readonly property real factor: {
                let s=Math.min((areaWidth-4)*root.pixel/nativeWidth,(areaHeight-4)*root.pixel/nativeHeight,6)
                const whole=Math.floor(s)
                return whole>=1 && whole/s>=.88 ? whole : Math.max(.01,s)
            }
            readonly property real artWidth: Math.round(nativeWidth*factor)/root.pixel
            readonly property real artHeight: Math.round(nativeHeight*factor)/root.pixel
            readonly property real offset: side?0:Math.max(0,Math.round((height-artHeight-spacing-infoHeight)*(root.stacked?0:.45)))

            // What is on screen. It eases towards the new size when the game
            // changes, so the cover, the name and the buttons glide together.
            property string shownKey: ''
            property real shownWidth: 0
            property real shownHeight: 0
            property real shownOffset: 0
            property real shownTitle: 0
            property real slip: 0               // the name's colours, apart
            function retune(){
                const game=root.activeGame
                if(!game){shownKey='';return}
                const changed=game.key!==shownKey
                const animate=root.motion && visible && shownKey!=='' && (changed||morph.running)
                const url=root.picture('art',artWidth*root.pixel,artHeight*root.pixel,game.key)
                if(changed)picture.show(url,artWidth,artHeight,animate)
                else picture.fit(url,artWidth,artHeight)
                if(changed){
                    shownKey=game.key
                    if(animate)decode.restart(); else {decode.stop();slip=0}
                }
                morph.stop()
                if(animate){
                    toWidth.to=artWidth;toHeight.to=artHeight;toOffset.to=offset;toTitle.to=title.height
                    morph.start()
                } else {shownWidth=artWidth;shownHeight=artHeight;shownOffset=offset;shownTitle=title.height}
            }
            // Everything that changes in one event is dealt with once.
            function later(){Qt.callLater(hero.retune)}
            readonly property string signalKey: root.activeGame?root.activeGame.key:''
            onSignalKeyChanged: later()
            onArtWidthChanged: later()
            onArtHeightChanged: later()
            onOffsetChanged: later()
            onVisibleChanged: later()
            Component.onCompleted: later()
            Connections {
                target: root
                function onMotionChanged(){if(!root.motion){morph.stop();decode.stop();picture.settle();hero.slip=0} hero.later()}
                function onPixelChanged(){hero.later()}
            }
            ParallelAnimation {
                id:morph
                NumberAnimation {id:toWidth;target:hero;property:'shownWidth';duration:260;easing.type:Easing.OutCubic}
                NumberAnimation {id:toHeight;target:hero;property:'shownHeight';duration:260;easing.type:Easing.OutCubic}
                NumberAnimation {id:toOffset;target:hero;property:'shownOffset';duration:260;easing.type:Easing.OutCubic}
                NumberAnimation {id:toTitle;target:hero;property:'shownTitle';duration:260;easing.type:Easing.OutCubic}
            }
            NumberAnimation {id:decode;target:hero;property:'slip';from:1;to:0;duration:280;easing.type:Easing.OutCubic}

            Item {
                id:window;objectName:'heroFrame'
                width:hero.shownWidth;height:hero.shownHeight
                x:Math.round((hero.areaWidth-width)/2)
                y:Math.round(hero.side?(hero.height-height)/2:hero.shownOffset)
                Repeater {
                    model:4
                    Rectangle {anchors.fill:parent;anchors.margins:-(index+1)*5;color:'transparent';border.width:5;border.color:'#000000';opacity:.26-index*.06}
                }
                Rectangle {anchors.fill:parent;anchors.margins:-1;color:'transparent';border.width:1;border.color:root.line}
                Cover {id:picture;objectName:'cover';anchors.fill:parent;accent:root.accent;pixel:root.pixel}
            }

            Column {
                id:info
                x:hero.side?hero.areaWidth+stage.margin:Math.round((hero.width-width)/2)
                y:hero.side?Math.round((hero.height-height)/2):window.y+window.height+hero.spacing
                width:hero.side?hero.width-hero.areaWidth-stage.margin:Math.min(hero.width,760*root.unit)
                spacing:Math.round((hero.tight?4:8)*root.unit)
                Item {
                    id:titleBox;width:parent.width;height:hero.shownTitle
                    // Two tinted echoes of the new name close in on it.
                    Repeater {
                        model:[[1,'#c5a5ff'],[-1,'#89f5d5']]
                        Rune {
                            x:Math.round(modelData[0]*12*root.unit*hero.slip);width:title.width
                            visible:hero.slip>.01;opacity:hero.slip*.6;color:modelData[1]
                            text:title.text;font.pixelSize:title.font.pixelSize
                            horizontalAlignment:title.horizontalAlignment
                            wrapMode:Text.Wrap;maximumLineCount:title.maximumLineCount;lineHeight:.9
                        }
                    }
                    Rune {
                        id:title;objectName:'heroTitle'
                        width:parent.width;text:root.activeGame?root.activeGame.title:''
                        opacity:1-hero.slip*.65
                        horizontalAlignment:hero.side?Text.AlignLeft:Text.AlignHCenter
                        wrapMode:Text.Wrap;maximumLineCount:hero.side?3:2;lineHeight:.9
                        // Kana and kanji are about twice as wide as Latin letters.
                        readonly property int span: text.length+(text.match(/[\u2e80-\u9fff\uac00-\ud7a3\uff00-\uff60]/g)||[]).length
                        font.pixelSize:Math.round((span>48||hero.tight||root.stacked?31:span>24?40:50)*root.unit)
                        onHeightChanged:hero.later()
                    }
                }
                Item {id:breath;height:(hero.tight?6:12)*root.unit;width:1}
                Row {
                    id:actions
                    x:hero.side?0:Math.round((info.width-width)/2)
                    spacing:8*root.unit
                    readonly property real high: (hero.tight?40:48)*root.unit
                    Key {label:'▶  '+(root.stateInfo.play||'');big:true;lit:true;framed:true;width:Math.min(190*root.unit,info.width-2*(actions.high+actions.spacing));height:actions.high;action:'Play'}
                    Key {label:root.activeGame&&root.activeGame.favorite?'♥':'♡';framed:true;size:25*root.unit;ink:root.activeGame&&root.activeGame.favorite?'#ff7f9c':'#e6def8';width:actions.high;height:actions.high;action:'Favorite';Accessible.name:root.stateInfo.favoriteName||''}
                    Key {label:'•••';framed:true;size:16*root.unit;ink:'#e6def8';width:actions.high;height:actions.high;action:'Game';Accessible.name:root.stateInfo.more||''}
                }
            }
        }

        // ---- empty library ---------------------------------------------------
        Item {
            visible:!root.stateInfo.total;enabled:!root.overlay
            y:stage.bodyY;width:parent.width;height:stage.bodyHeight
            Column {
                anchors.centerIn:parent;width:Math.min(470*root.unit,parent.width-48);spacing:20*root.unit
                Rune {width:parent.width;horizontalAlignment:Text.AlignHCenter;text:root.stateInfo.noGames||'';font.pixelSize:Math.round(44*root.unit);wrapMode:Text.Wrap}
                Ink {width:parent.width;horizontalAlignment:Text.AlignHCenter;wrapMode:Text.Wrap;text:root.stateInfo.drop||'';color:root.muted}
                Item {width:1;height:4}
                Key {anchors.horizontalCenter:parent.horizontalCenter;label:'+  '+(root.stateInfo.empty||'');lit:true;framed:true;height:46*root.unit;width:implicitWidth+24*root.unit;action:'reset'}
            }
        }

        // ---- status: only while something is happening ----------------------
        Mono {
            x:stage.margin;y:stage.height-height-4;height:20*root.unit;width:stage.width-2*stage.margin
            visible:!!root.progress;text:root.progress;color:root.accent
        }

        // ---- menus -------------------------------------------------------------
        Rectangle {
            anchors.fill:parent;color:'#de07050e';visible:opacity>0;opacity:root.overlay?1:0;enabled:root.overlay
            Behavior on opacity {enabled:root.motion;NumberAnimation{duration:130}}
            MouseArea {anchors.fill:parent;hoverEnabled:true;onClicked:root.go('close');onWheel:wheel=>wheel.accepted=true}
            Rectangle {
                id:sheet
                readonly property real foot: root.footnote?34*root.unit:0
                readonly property real listTop: Math.round((root.commandSearch?108:62)*root.unit)
                readonly property real listHeight: root.shown.reduce((sum,row)=>sum+menuView.row+(row.line?menuView.gap:0),0)
                anchors.centerIn:parent;width:Math.min(500*root.unit,stage.width*.92)
                height:Math.min(stage.height-16,listTop+Math.max(menuView.row,listHeight)+14+foot)
                color:'#fa0f0c1b';border.color:root.line;border.width:1
                scale:root.overlay||!root.motion?1:.97
                Behavior on scale {enabled:root.motion;NumberAnimation{duration:130;easing.type:Easing.OutCubic}}
                MouseArea {anchors.fill:parent}
                Key {id:menuBack;visible:root.menuDepth>1;x:10*root.unit;y:14*root.unit;label:'‹';size:24*root.unit;Accessible.name:root.stateInfo.goBack||'';onFired:root.go('back')}
                Rune {x:root.menuDepth>1?menuBack.x+menuBack.width+6:24*root.unit;y:14*root.unit;width:parent.width-x-60*root.unit;color:root.accent;text:root.caption}
                Key {anchors.right:parent.right;anchors.rightMargin:12*root.unit;y:14*root.unit;label:'×';size:20*root.unit;Accessible.name:root.stateInfo.close||'';onFired:root.go('close')}
                Item {
                    x:24*root.unit;y:60*root.unit;width:parent.width-48*root.unit;height:38*root.unit
                    visible:root.commandSearch
                    Rectangle {anchors.bottom:parent.bottom;width:parent.width;height:menuField.activeFocus?2:1;color:menuField.activeFocus?root.accent:root.line}
                    Ink {anchors.fill:parent;anchors.margins:6;visible:!menuField.text;color:root.muted;text:root.stateInfo.searchName||''}
                    TextInput {
                        id:menuField;anchors.fill:parent;anchors.margins:6;clip:true;color:'white';selectByMouse:true
                        font.pixelSize:Math.round(16*root.unit);verticalAlignment:TextInput.AlignVCenter
                        onTextEdited:root.applyFilter()
                        onAccepted:root.menuActivate()
                        Keys.onUpPressed:root.menuStep(-1)
                        Keys.onDownPressed:root.menuStep(1)
                        Keys.onTabPressed:root.menuStep(1)
                        Keys.onBacktabPressed:root.menuStep(-1)
                        Keys.onRightPressed:event=>event.accepted=!text&&root.menuSide(true)
                        Keys.onLeftPressed:event=>event.accepted=!text&&root.menuSide(false)
                    }
                }
                ListView {
                    id:menuView
                    readonly property real row: Math.round(38*root.unit)
                    readonly property real gap: Math.round(9*root.unit)
                    x:12*root.unit;y:sheet.listTop;width:parent.width-24*root.unit;height:Math.max(0,parent.height-y-10-sheet.foot)
                    clip:true;model:root.shown;currentIndex:root.menuIndex;keyNavigationEnabled:false
                    boundsBehavior:Flickable.StopAtBounds
                    ScrollBar.vertical:ScrollBar{}
                    onCurrentIndexChanged:Qt.callLater(function(){menuView.positionViewAtIndex(root.menuIndex,ListView.Contain)})
                    NumberAnimation on opacity {id:turnPage;running:false;from:.2;to:1;duration:150;easing.type:Easing.OutCubic}
                    Keys.onUpPressed:root.menuStep(-1)
                    Keys.onDownPressed:root.menuStep(1)
                    Keys.onReturnPressed:root.menuActivate()
                    Keys.onEnterPressed:root.menuActivate()
                    Keys.onSpacePressed:root.menuActivate()
                    Keys.onTabPressed:root.menuStep(1)
                    Keys.onBacktabPressed:root.menuStep(-1)
                    Keys.onRightPressed:root.menuSide(true)
                    Keys.onLeftPressed:root.menuSide(false)
                    delegate:Item {
                        width:ListView.view.width;height:menuView.row+(modelData.line?menuView.gap:0)
                        Rectangle {visible:modelData.line;x:14*root.unit;width:parent.width-28*root.unit;height:1;y:Math.round(menuView.gap/2);color:root.line}
                        Rectangle {
                            anchors.bottom:parent.bottom;width:parent.width;height:menuView.row
                            color:index===root.menuIndex?root.selection:'transparent'
                            Rectangle {visible:index===root.menuIndex;width:3;height:parent.height;color:root.accent}
                            Ink {x:14*root.unit;height:parent.height;width:parent.width-x-keys.width-30*root.unit;text:modelData.title;color:modelData.danger?'#ff9aab':'#f4f1ff'}
                            Mono {id:keys;anchors.right:parent.right;anchors.rightMargin:14*root.unit;height:parent.height
                                text:(modelData.mark?modelData.mark+'  ':'')+modelData.hint+(modelData.sub?'  ›':'')}
                            MouseArea {anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                                onPositionChanged:root.menuIndex=index
                                onClicked:root.go(modelData.key)}
                        }
                    }
                }
                Mono {
                    visible:sheet.foot>0;x:24*root.unit;width:parent.width-48*root.unit;height:sheet.foot;y:parent.height-height-4
                    text:root.footnote;horizontalAlignment:Text.AlignHCenter;opacity:.8
                }
            }
        }
    }
}
