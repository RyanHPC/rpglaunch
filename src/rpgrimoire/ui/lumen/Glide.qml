import QtQuick

// Scrolling for the library, laid over its Flickable. Wheel events stop here,
// so the view never snaps them to rows nor pulls them back.
//
// Wayland says what moved by the scroll phase: two fingers send Begin, Update
// and End, and no momentum of their own; a wheel sends no phase (and, from
// Qt 6.12, a pixelDelta too, so that cannot tell them apart).
Item {
    id: glide
    property Flickable view
    property bool motion: true
    property real pixel: 1                  // device pixels per scene unit
    property real notch: 110                // distance of one wheel click
    // When the system says the wheel event happened, in ms. QML cannot read it
    // from the event, and our own clock bunches events up after a slow frame.
    property real stamp: 0

    // Fingers down, gliding, or only just stopped: covers passing under a
    // resting pointer must not be picked meanwhile.
    readonly property bool busy: touching || frames.running || rest.running
    property bool touching: false
    signal moved()                          // the person scrolled, not the program

    readonly property int still: 0
    readonly property int fling: 1          // inertia after the fingers lift
    readonly property int chase: 2          // easing towards `target`
    property int mode: still
    property real pos: 0                    // unrounded contentY
    property real target: 0
    property real velocity: 0               // units per second
    property var samples: []
    property bool own: false

    function clamp(y) {
        const first = view.originY
        return Math.max(first, Math.min(first + Math.max(0, view.contentHeight - view.height), y))
    }
    function put(y) {
        pos = clamp(y)
        own = true
        view.contentY = Math.round(pos * pixel) / pixel
        own = false
    }
    function sync() { if (!frames.running && !touching) pos = view.contentY }
    function stop() { frames.stop(); mode = still; velocity = 0 }
    // Where the view is heading.
    function heading() { return mode === chase ? target : view.contentY }

    // Move there, smoothly unless motion is reduced.
    function goTo(y) {
        sync()
        y = clamp(y)
        if (!motion) { stop(); put(y); return }
        if (Math.abs(y - pos) < .5) { stop(); return }
        // A long jump travels only the last screen and a half.
        const far = view.height * 1.5
        if (Math.abs(y - pos) > far) put(y - Math.sign(y - pos) * far)
        target = y
        velocity = 0
        mode = chase
        rest.restart()
        frames.start()
    }
    function jump(y) { stop(); put(y) }

    function begin() {
        stop()
        view.cancelFlick()
        pos = view.contentY
        samples = []
        touching = true
        lost.restart()
    }
    function wheel(pixelY, angleY, phase, now) {
        if (phase === Qt.ScrollBegin) { begin(); return }
        if (phase === Qt.ScrollEnd) {
            const was = touching
            touching = false
            lost.stop()
            if (was) release(now)
            return
        }
        if (phase === Qt.ScrollUpdate) {
            if (!touching) begin()
            lost.restart()
            // Exactly what the fingers did, with no easing in between.
            put(pos - pixelY)
            samples.push({t: now, d: -pixelY})
            while (samples.length && now - samples[0].t > 100) samples.shift()
            rest.restart()
            moved()
            return
        }
        if (phase === Qt.ScrollMomentum) {      // platforms with their own inertia
            stop(); put(view.contentY - pixelY); rest.restart(); moved()
            return
        }
        // A wheel, or a continuous device without phases.
        if (!angleY && !pixelY) return
        const step = angleY ? -angleY / 120 * notch : -pixelY
        sync()
        // Clicks add up, but turning back answers at once.
        const from = mode === chase && (target - pos) * step > 0 ? target : pos
        rest.restart()
        goTo(from + step)
        moved()
    }
    function release(now) {
        if (!motion || !samples.length) return
        // Fingers that stopped before lifting leave the list where it is.
        if (now - samples[samples.length - 1].t > 60) return
        let travel = 0
        for (const s of samples) travel += s.d
        const speed = travel / Math.max(32, now - samples[0].t) * 1000
        samples = []
        if (Math.abs(speed) < 80) return
        velocity = Math.max(-6000, Math.min(6000, speed))
        mode = fling
        frames.start()
    }
    // One frame, `dt` seconds long. Both curves are independent of frame rate.
    function advance(dt) {
        if (mode === fling) {
            const keep = Math.exp(-dt / .325)
            const next = pos + velocity * .325 * (1 - keep)
            velocity *= keep
            put(next)
            if (Math.abs(velocity) < 25 || pos !== next) stop()
        } else if (mode === chase) {
            const goal = clamp(target)
            put(pos + (goal - pos) * (1 - Math.exp(-dt / .065)))
            if (Math.abs(goal - pos) < .5) { put(goal); stop() }
        }
        rest.restart()
    }

    FrameAnimation {
        id: frames
        onTriggered: glide.advance(Math.min(.05, frameTime))
    }
    Timer { id: rest; interval: 140 }
    // Should the End of a gesture never arrive.
    Timer { id: lost; interval: 500; onTriggered: glide.touching = false }
    // Anything else that moves the view (scroll bar, drag, layout) takes over.
    Connections {
        target: glide.view
        function onContentYChanged() {
            if (glide.own) return
            if (frames.running) glide.stop()
            glide.pos = glide.view.contentY
        }
        function onMovementStarted() { glide.stop(); glide.moved() }
    }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.AllButtons
        onWheel: event => glide.wheel(event.pixelDelta.y, event.angleDelta.y, event.phase, glide.stamp || Date.now())
        // A press during a fast glide only stops it; otherwise it goes through.
        onPressed: mouse => {
            const fast = glide.mode === glide.fling && Math.abs(glide.velocity) > 250
            glide.stop()
            mouse.accepted = fast
        }
    }
}
