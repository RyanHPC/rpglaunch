import QtQuick

// The symbol in the corner: the drawn eye, or the user's own symbol.png. While
// live, its signal never stops breaking up. Each frame is a small picture the
// provider builds from the symbol itself. While `direct`, frames are painted by
// SymbolLayer above the scene, so the scene itself is not rendered again.
Item {
    id: mark
    property color accent: '#c5a5ff'
    property real pixel: 1              // device pixels per logical unit
    property real shape: 0              // width/height of the user's picture; 0: the eye
    property bool live: false           // false: stands still on the clean frame
    property bool direct: true          // false while a menu covers the symbol
    readonly property bool layered: direct && frame > 0
    property int frame: 0               // 0 is the untouched symbol
    // Frame numbers only ever grow from a random start, so nothing repeats.
    property int step: Math.floor(Math.random() * 1000000)
    function picture(n) {
        return 'image://lumen/mark/' + Math.round(width*pixel) + 'x' + Math.round(height*pixel)
            + '/' + n + '-' + String(accent).slice(-6)
    }
    onLiveChanged: if(!live)frame=0
    Accessible.role: Accessible.Graphic
    Accessible.name: 'RPGrimoire'
    Image {
        anchors.fill: parent
        smooth: false
        cache: false                    // endless frames must not pile up
        visible: !mark.layered
        // Unchanged while layered: a new source would dirty the whole scene.
        source: mark.width > 0 ? mark.picture(mark.direct ? 0 : mark.frame) : ''
    }
    // About nine pictures a second, unevenly spaced like a bad signal.
    Timer {
        objectName: 'markTick'
        interval: 110; repeat: true
        running: mark.live && mark.visible
        onTriggered: {
            mark.step = mark.step % 2000000000 + 1
            mark.frame = mark.step
            interval = 80 + Math.floor(Math.random()*70)
        }
    }
}
