import QtQuick

// The large cover. A new signal dissolves over the previous one while a soft
// band sweeps down and two strips of the picture tear sideways and settle.
// Every change restarts from what is on screen, so quick changes cannot queue.
Item {
    id: cover
    property color accent: '#c5a5ff'
    property real pixel: 1              // device pixels per scene unit
    readonly property bool tuning: dissolve.running || scan.running

    // Another game: `animate` false just swaps the picture.
    function show(url, w, h, animate) {
        const rapid = dissolve.running
        if (animate) {
            old.source = front.source
            old.width = front.width; old.height = front.height
        }
        fit(url, w, h)
        dissolve.stop()
        if (!animate) { settle(); return }
        old.opacity = 1
        // Flicking through games: the newest one leads at once.
        front.opacity = rapid ? .6 : 0
        dissolve.restart()
        // The sweep is not restarted halfway: that would strobe.
        if (!scan.running) scan.restart()
    }
    // The same game at another size.
    function fit(url, w, h) {
        front.width = w; front.height = h
        front.source = url
    }
    function settle() {
        dissolve.stop(); scan.stop()
        front.opacity = 1
        old.source = ''; old.opacity = 0
        band.opacity = 0; tears.force = 0
    }
    function centred(room, size) { return Math.round((room - size) / 2 * pixel) / pixel }

    Item {
        anchors.fill: parent
        clip: true                      // the frame may still be changing size
        Image {
            id: old; objectName: 'coverOld'
            x: cover.centred(parent.width, width); y: cover.centred(parent.height, height)
            smooth: false; opacity: 0; visible: opacity > 0
        }
        Image {
            id: front; objectName: 'coverFront'
            x: cover.centred(parent.width, width); y: cover.centred(parent.height, height)
            smooth: false
        }
        Item {
            id: tears
            property real force: 0
            anchors.fill: parent
            visible: force > .01
            Repeater {
                model: [[.27, .045, 1], [.68, .025, -1]]    // top, height, direction
                Item {
                    y: Math.round(cover.height * modelData[0]); width: cover.width
                    height: Math.round(cover.height * modelData[1]); clip: true
                    opacity: front.opacity
                    Image {
                        source: front.source; smooth: false
                        width: front.width; height: front.height
                        x: front.x + Math.round(18 * tears.force * modelData[2])
                        y: front.y - parent.y
                    }
                    Rectangle {width: parent.width; height: 1; color: cover.accent; opacity: tears.force * .7}
                }
            }
        }
        Rectangle {
            id: band
            width: parent.width; height: Math.round(parent.height * .24); opacity: 0
            visible: opacity > 0
            gradient: Gradient {
                GradientStop {position: 0; color: 'transparent'}
                GradientStop {position: .98; color: Qt.rgba(cover.accent.r, cover.accent.g, cover.accent.b, .26)}
                GradientStop {position: 1; color: Qt.rgba(cover.accent.r, cover.accent.g, cover.accent.b, .85)}
            }
        }
    }

    ParallelAnimation {
        id: dissolve
        NumberAnimation {target: front; property: 'opacity'; to: 1; duration: 240; easing.type: Easing.OutSine}
        SequentialAnimation {
            PauseAnimation {duration: 110}
            NumberAnimation {target: old; property: 'opacity'; to: 0; duration: 200; easing.type: Easing.InOutSine}
        }
        NumberAnimation {target: tears; property: 'force'; from: 1; to: 0; duration: 230; easing.type: Easing.OutCubic}
        onFinished: old.source = ''
    }
    ParallelAnimation {
        id: scan
        NumberAnimation {target: band; property: 'y'; from: -band.height; to: cover.height; duration: 440; easing.type: Easing.InOutSine}
        SequentialAnimation {
            NumberAnimation {target: band; property: 'opacity'; from: 0; to: .9; duration: 90}
            PauseAnimation {duration: 180}
            NumberAnimation {target: band; property: 'opacity'; to: 0; duration: 170}
        }
    }
}
