import QtQuick

Item {
    id: screen
    property string art: ''
    property bool motion: true
    property bool contrast: false
    property bool light: false
    property Item front: first
    property Item pending: null
    onArtChanged: settle.restart()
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
        Signal {anchors.fill:parent; visible:picture.status!==Image.Ready}
        Image {
            id:picture; anchors.fill:parent; clip:true; source:frame.path
            asynchronous:true; smooth:false; fillMode:Image.PreserveAspectCrop
            onStatusChanged:frame.ready()
        }
    }
    Layer {id:first}
    Layer {id:second;opacity:0}
    NumberAnimation {
        id:blend;property:'opacity';from:0;to:1;duration:screen.motion?310:0;easing.type:Easing.InOutQuad
        onFinished:{screen.front.opacity=0;screen.front=target;target.z=0;if(screen.art!==target.path)settle.restart()}
    }
    Rectangle {anchors.fill:parent;z:2;color:screen.contrast?'#af090811':screen.light?'#22daaaff':'#38331a60'}
    Canvas {
        anchors.fill:parent;z:3
        onWidthChanged:requestPaint();onHeightChanged:requestPaint()
        onPaint:{let p=getContext('2d');p.clearRect(0,0,width,height);p.fillStyle='#23070613';for(let y=0;y<height;y+=4)p.fillRect(0,y,width,1)}
    }
    Rectangle {anchors.fill:parent;z:4;gradient:Gradient {
        GradientStop{position:0;color:'#de090811'} GradientStop{position:.25;color:'transparent'}
        GradientStop{position:.44;color:'transparent'} GradientStop{position:.72;color:'#e0090811'} GradientStop{position:1;color:'#090811'}
    }}
}
