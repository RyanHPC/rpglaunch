import QtQuick

// The symbol in the corner. It rests almost all the time; now and then the
// signal breaks up for a quarter of a second. Each frame is a picture the
// provider draws once, so a glitch repaints nothing but this item.
Item {
    id: mark
    property color accent: '#c5a5ff'
    property real pixel: 1              // device pixels per logical unit
    property bool live: false           // false: stands still on the clean frame
    property int frame: 0
    property int step: 0
    readonly property var burst: [1, 2, 0, 3, 0]
    function picture(n) {
        return 'image://lumen/mark/' + Math.round(width*pixel) + 'x' + Math.round(height*pixel)
            + '/' + n + '-' + String(accent).slice(-6)
    }
    onLiveChanged: if(!live){beat.stop();frame=0}
    Accessible.role: Accessible.Graphic
    Accessible.name: 'RPGLaunch'
    Image {
        anchors.fill: parent
        smooth: false
        source: mark.width > 0 ? mark.picture(mark.frame) : ''
    }
    // The pause between bursts: 5 to 11 seconds.
    Timer {
        id: rest; objectName: 'markRest'
        interval: 7000; repeat: true
        running: mark.live && !beat.running
        onTriggered: {
            interval = 5000 + Math.floor(Math.random()*6000)
            mark.step = 0
            mark.frame = mark.burst[0]
            beat.start()
        }
    }
    Timer {
        id: beat; objectName: 'markBeat'
        interval: 65; repeat: true
        onTriggered: {
            mark.step += 1
            mark.frame = mark.burst[mark.step] || 0
            if(mark.step >= mark.burst.length-1) stop()
        }
    }
}
