import QtQuick

// The cover as atmosphere: a blurred, darkened copy fills the window, so it can
// never fight the text. The sharp, whole cover is drawn by the scene itself.
Item {
    id: screen
    property string art: ''
    property bool motion: true
    property bool contrast: false
    property bool light: false
    property Item front: first
    property Item pending: null
    onArtChanged: settle.restart()
    Component.onCompleted: settle.restart()
    Timer {
        id: settle; interval: 96
        onTriggered: {
            if (blend.running) return
            screen.pending=null
            if (screen.front.path===screen.art) return
            const next=screen.front===first?second:first
            next.path=screen.art
            screen.pending=next
            next.ready()
        }
    }
    component Layer: Item {
        id: frame
        anchors.fill: parent
        property string path: ''
        function ready() {
            if(screen.pending!==frame || path!==screen.art || (path && picture.status!==Image.Ready && picture.status!==Image.Error)) return
            screen.pending=null
            frame.z=1
            blend.target=frame
            blend.start()
        }
        // Without a cover the drawn skyline stands in.
        Rectangle {anchors.fill:parent; color:'#090811'; visible:picture.status!==Image.Ready}
        Signal {anchors.fill:parent; opacity:.36; visible:picture.status!==Image.Ready}
        Image {
            id:picture; anchors.fill:parent; clip:true; source:frame.path
            smooth:true; fillMode:Image.PreserveAspectCrop
            onStatusChanged:frame.ready()
        }
    }
    Layer {id:first}
    Layer {id:second;opacity:0}
    NumberAnimation {
        id:blend;property:'opacity';from:0;to:1;duration:screen.motion?310:0;easing.type:Easing.InOutQuad
        onFinished:{screen.front.opacity=0;screen.front=target;target.z=0;if(screen.art!==target.path)settle.restart()}
    }
    Rectangle {anchors.fill:parent;z:2;color:screen.contrast?'#b8050409':screen.light?'#1cdaaaff':'#14331a60'}
    Canvas {
        anchors.fill:parent;z:3
        onWidthChanged:requestPaint();onHeightChanged:requestPaint()
        onPaint:{let p=getContext('2d');p.clearRect(0,0,width,height);p.fillStyle='#24070613';for(let y=0;y<height;y+=3)p.fillRect(0,y,width,1)}
    }
    // A calm veil, so only the sharp cover stands out.
    Rectangle {anchors.fill:parent;z:4;color:screen.light?'#30090811':'#78090811';gradient:Gradient {
        GradientStop{position:0;color:screen.light?'#60090811':'#a8090811'} GradientStop{position:.55;color:screen.light?'#30090811':'#78090811'}
        GradientStop{position:1;color:'#e0090811'}
    }}
    // Overhead power lines, barely there: the Wired is always humming.
    Canvas {
        anchors.fill:parent;z:5;visible:!screen.contrast;opacity:.13
        onWidthChanged:requestPaint();onHeightChanged:requestPaint()
        onPaint:{
            const p=getContext('2d');p.reset();p.strokeStyle='#c5a5ff';p.lineWidth=1
            for(const [from,to,sag] of [[8,44,34],[22,56,52]]){
                p.beginPath();p.moveTo(0,from);p.quadraticCurveTo(width*.46,to+sag,width,to);p.stroke()
            }
        }
    }
}
