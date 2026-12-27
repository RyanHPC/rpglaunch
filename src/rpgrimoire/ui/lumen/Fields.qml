import QtQuick
import QtQuick.Controls
import QtQuick.Window

// Settings and Properties. Python owns the draft; this file only draws rows
// and reports what the person did.
Rectangle {
    id: pane
    color: '#090811'
    property var pages: []              // {id, level, title, intro, ids}
    property var values: ({})           // row id -> what to draw
    property var terms: ({})            // row id -> searchable text
    property var words: ({})
    property string page: ''
    property string heading: ''
    property string caption: ''
    property bool global: true
    property bool dirty: false
    property bool motion: true
    property bool contrast: false
    property color accent: '#c5a5ff'
    property bool leaving: false
    property bool ready: false
    property string problem: ''
    property var question: ({})
    property string report: ''
    property string reportTitle: ''
    property string added: ''
    property string recording: ''
    property var choosing: null         // {row, title, options, index}
    property Item opener: null
    signal act(string row, string command, string value)

    readonly property color ink: '#f5f0ff'
    readonly property color muted: contrast ? '#e6e0f5' : '#bdb3d6'
    readonly property color line: contrast ? '#b9a8e0' : '#3a2e58'
    readonly property bool narrow: width < 800
    readonly property bool modal: !!question.title || !!report || choosing !== null
    readonly property var current: pages.find(p => p.id === page) || null
    readonly property var shown: {
        const q = search.text.trim().toLowerCase()
        if (!q) return current ? current.ids : []
        const found = []
        for (const p of pages)
            for (const id of p.ids)
                if ((terms[id] || '').includes(q) && !found.includes(id)) found.push(id)
        return found
    }
    readonly property Item focusItem: Window.activeFocusItem
    onFocusItemChanged: if (!modal && focusItem && focusItem !== pane) opener = focusItem

    function send(row, command, value) { problem = ''; act(row, command, value === undefined ? '' : String(value)) }
    // For buttons that disappear with the edit they cause.
    function later(row, command, value) { Qt.callLater(function () { pane.send(row, command, value) }) }
    function flush() { for (let i = 0; i < rows.count; i++) { const item = rows.itemAt(i); if (item) item.flush() } }
    function save() { flush(); send('', 'save') }
    function cancel() { flush(); send('', 'cancel') }
    function show(id) {
        flush()
        recording = ''
        search.text = ''
        page = id
    }
    onPageChanged: { flick.contentY = 0; if (motion && ready) turn.restart() }
    function turnPage(delta) {
        if (!pages.length) return
        const i = pages.findIndex(p => p.id === page)
        show(pages[(i + delta + pages.length) % pages.length].id)
    }
    function focusNavigation() {
        if (narrow) pageButton.forceActiveFocus()
        else navigation.forceActiveFocus()
    }
    function appear() { ready = true; focusNavigation() }
    // Show the whole row when it fits; a tall row follows the focused control.
    function reveal(row, control) {
        const target = control && row.height + 16 > flick.height ? control : row
        const top = target.mapToItem(column, 0, 0).y
        const limit = Math.max(0, column.height - flick.height)
        const room = 8
        if (top - room < flick.contentY) flick.contentY = Math.max(0, Math.min(limit, top - room))
        else if (top + target.height + room > flick.contentY + flick.height)
            flick.contentY = Math.max(0, Math.min(limit, top + target.height + room - flick.height))
    }
    function restore() {
        Qt.callLater(function () {
            if (pane.modal) return
            if (pane.opener && pane.opener.visible) pane.opener.forceActiveFocus()
            else pane.focusNavigation()
        })
    }
    function choose(row, title, options, index) { choosing = {row: row, title: title, options: options, index: index} }
    function choosePage() {
        choose('', heading, pages.map(p => (p.level === 'basic' ? words.basic : words.advanced) + '  ·  ' + p.title),
               Math.max(0, pages.findIndex(p => p.id === page)))
    }
    function picked(i) {
        const was = choosing
        choosing = null
        if (!was.row) { show(pages[i].id); restore(); return }
        send(was.row, 'pick', i)
        Qt.callLater(function () {
            for (let n = 0; n < rows.count; n++) {
                const item = rows.itemAt(n)
                if (item && item.rowId === was.row) item.focusMain()
            }
        })
    }
    function back() {
        if (recording) recording = ''
        else if (choosing) { choosing = null; restore() }
        else if (question.title) send('', 'answer', 'keep')
        else if (report) report = ''
        else if (search.text) { search.text = ''; focusNavigation() }
        else cancel()
    }
    // The last answer changes nothing: it starts focused.
    function focusAnswer() { if (question.title && answers.count) answers.itemAt(answers.count - 1).forceActiveFocus() }
    onQuestionChanged: if (question.title) Qt.callLater(focusAnswer); else restore()
    onReportChanged: if (!report) restore()
    Keys.onEscapePressed: back()
    Keys.onPressed: event => {
        if (modal || !(event.modifiers & Qt.ControlModifier)) return
        event.accepted = true
        if (event.key === Qt.Key_F) { search.focusInput(); search.input.selectAll() }
        else if (event.key === Qt.Key_S) save()
        else if (event.key === Qt.Key_PageDown || event.key === Qt.Key_Tab) turnPage(1)
        else if (event.key === Qt.Key_PageUp || event.key === Qt.Key_Backtab) turnPage(-1)
        else event.accepted = false
    }

    FontLoader { id: runes; source: 'Jersey.ttf' }
    Signal { anchors.fill: parent; opacity: .12 }

    component Copy: Text {
        color: pane.ink; font.family: 'DejaVu Sans'; font.pixelSize: 15; textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Btn: Press {
        property Item line: null
        accent: pane.accent; family: runes.name; framed: true; size: 14; unit: 1; takesFocus: true
        implicitHeight: 36
        onActiveFocusChanged: if (activeFocus && line) pane.reveal(line, this)
    }

    Item {
        id: content
        width: parent.width
        height: parent.height
        enabled: !pane.modal && !pane.leaving
        opacity: pane.leaving ? 0 : pane.ready || !pane.motion ? 1 : 0
        y: pane.motion && (pane.leaving || !pane.ready) ? 8 : 0
        Behavior on opacity { enabled: pane.motion; NumberAnimation { duration: pane.leaving ? 90 : 150 } }
        Behavior on y { enabled: pane.motion; NumberAnimation { duration: pane.leaving ? 90 : 150; easing.type: Easing.OutCubic } }

        // ---- title and search --------------------------------------------
        Rectangle {
            id: header
            // A short window gives the space to the options.
            readonly property bool low: pane.height < 540
            width: parent.width; height: low ? 62 : 88; color: '#d9120e20'
            readonly property real searchWidth: Math.max(150, Math.min(320, width * .32))
            Copy { x: 24; y: 10; width: parent.width - header.searchWidth - 64; text: pane.caption; color: pane.muted
                   font.pixelSize: 12; elide: Text.ElideRight; maximumLineCount: 1; visible: !header.low }
            Copy { objectName: 'screenTitle'; x: 24; y: header.low ? 8 : 30; width: parent.width - header.searchWidth - 64; height: 46
                   text: pane.heading; color: pane.accent; font.family: runes.name; font.pixelSize: 38
                   fontSizeMode: Text.Fit; minimumPixelSize: 24; elide: Text.ElideRight; maximumLineCount: 1
                   wrapMode: Text.NoWrap; verticalAlignment: Text.AlignVCenter }
            Field {
                id: search
                anchors.right: parent.right; anchors.rightMargin: 24; y: header.low ? 13 : 30
                width: header.searchWidth; accent: pane.accent
                placeholder: (pane.words.search || '') + '  (Ctrl+F)'
                onTextChanged: flick.contentY = 0
                Keys.onDownPressed: if (rows.count) rows.itemAt(0).focusMain()
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: pane.line }
        }

        // ---- pages ---------------------------------------------------------
        Btn {
            id: pageButton
            visible: pane.narrow
            x: 24; y: header.height + 10; width: parent.width - 48
            label: (pane.current ? (pane.current.level === 'basic' ? pane.words.basic : pane.words.advanced)
                    + '  ·  ' + pane.current.title : '') + '  ▾'
            onFired: pane.choosePage()
        }
        Flickable {
            id: side
            visible: !pane.narrow
            x: 12; y: header.height + 8; width: 222; height: footer.y - y - 8
            clip: true; contentHeight: navigation.height; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            // One Tab stop: arrows walk the pages, Right or Return goes to the options.
            Column {
                id: navigation
                width: side.width - 10
                activeFocusOnTab: !pane.narrow
                function enter() { if (rows.count) rows.itemAt(0).focusMain() }
                function follow(item) {
                    if (item.y < side.contentY) side.contentY = item.y
                    else if (item.y + item.height > side.contentY + side.height) side.contentY = item.y + item.height - side.height
                }
                Keys.onUpPressed: pane.turnPage(-1)
                Keys.onDownPressed: pane.turnPage(1)
                Keys.onRightPressed: enter()
                Keys.onReturnPressed: enter()
                Keys.onEnterPressed: enter()
                Repeater {
                    model: {
                        const out = []
                        for (const level of ['basic', 'advanced']) {
                            out.push({id: '', title: pane.words[level] || ''})
                            for (const p of pane.pages) if (p.level === level) out.push(p)
                        }
                        return out
                    }
                    Rectangle {
                        id: entry
                        required property var modelData
                        readonly property string pageId: modelData.id
                        readonly property bool selected: pageId && pane.page === pageId && !search.text
                        width: navigation.width; height: pageId ? 32 : 30
                        color: selected ? '#352552' : over.containsMouse && pageId ? '#22193a' : 'transparent'
                        border.width: 2; border.color: selected && navigation.activeFocus ? '#ffffff' : 'transparent'
                        onSelectedChanged: if (selected) navigation.follow(entry)
                        Rectangle { visible: entry.selected; width: 3; height: parent.height; color: pane.accent }
                        Copy {
                            x: 12; width: parent.width - 16; height: parent.height; verticalAlignment: Text.AlignVCenter
                            text: entry.pageId ? entry.modelData.title : entry.modelData.title.toUpperCase()
                            color: entry.pageId ? pane.ink : pane.accent
                            font.pixelSize: entry.pageId ? 14 : 11; font.bold: !entry.pageId || entry.selected
                            elide: Text.ElideRight; maximumLineCount: 1; wrapMode: Text.NoWrap
                        }
                        MouseArea {
                            id: over; anchors.fill: parent; hoverEnabled: true; enabled: !!entry.pageId
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { pane.show(entry.pageId); navigation.forceActiveFocus() }
                        }
                    }
                }
            }
        }

        // ---- options -------------------------------------------------------
        Flickable {
            id: flick
            x: pane.narrow ? 24 : 246
            y: header.height + (pane.narrow ? 56 : 8)
            width: parent.width - x - 14
            height: footer.y - y - 8
            clip: true; contentHeight: column.height; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: flick.contentHeight > flick.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
            NumberAnimation on opacity { id: turn; running: false; from: .15; to: 1; duration: 160; easing.type: Easing.OutCubic }
            Column {
                id: column
                width: flick.width - 14
                spacing: 6
                Column {
                    width: parent.width; spacing: 2; bottomPadding: 4
                    Copy { width: parent.width; color: pane.accent; font.family: runes.name; font.pixelSize: 28
                           text: search.text ? pane.words.search || '' : pane.current ? pane.current.title : '' }
                    Copy { width: parent.width; color: pane.muted; font.pixelSize: 13; visible: !!text
                           text: search.text ? (pane.shown.length ? '' : pane.words.none || '') : pane.current ? pane.current.intro : '' }
                }
                Repeater {
                    id: rows
                    model: pane.shown
                    Rectangle {
                        id: row
                        required property string modelData
                        readonly property string rowId: modelData
                        readonly property var d: pane.values[rowId] || ({kind: '', label: '', help: '', value: '', text: '',
                            placeholder: '', options: [], items: [], buttons: [], error: '', auto: true, index: 0})
                        readonly property bool stacked: width < 600 || d.kind === 'info' || d.kind === 'env'
                                                        || d.kind === 'folder' || d.kind === 'folders' || d.kind === 'list'
                        readonly property real controlWidth: stacked ? width - 32 : Math.min(330, Math.round(width * .46))
                        width: column.width
                        height: (stacked ? info.height + 8 + control.height : Math.max(info.height, control.height)) + 26
                        color: '#ee151022'; border.width: 1; border.color: pane.line
                        function has(id) { return d.buttons.find(b => b.id === id) || null }
                        function focusMain() { if (body.item) body.item.focusMain() }
                        function flush() { if (body.item && body.item.flush) body.item.flush() }

                        Column {
                            id: info
                            x: 16; y: 13; spacing: 4
                            width: row.stacked ? row.width - 32 : row.width - row.controlWidth - 48
                            Copy { width: parent.width; text: row.d.label; font.pixelSize: 16; font.bold: true }
                            Copy { width: parent.width; text: row.d.help; color: pane.muted; font.pixelSize: 13; visible: !!text }
                            Copy { width: parent.width; text: row.d.error; color: '#ffb0b8'; font.pixelSize: 13; visible: !!text }
                        }
                        Column {
                            id: control
                            x: row.stacked ? 16 : row.width - width - 16
                            y: row.stacked ? info.y + info.height + 8 : 13
                            width: row.controlWidth
                            spacing: 6
                            Loader {
                                id: body
                                width: parent.width
                                sourceComponent: ({choice: choiceBody, custom: textBody, text: textBody, file: textBody,
                                                   folder: textBody, program: textBody, number: numberBody, key: keyBody,
                                                   info: infoBody, action: actionBody, folders: listBody, list: listBody,
                                                   env: listBody})[row.d.kind] || null
                            }
                            Flow {
                                width: parent.width; spacing: 6
                                layoutDirection: row.stacked ? Qt.LeftToRight : Qt.RightToLeft
                                visible: row.d.buttons.length > 0
                                // Fixed set, so a focused button survives an edit.
                                Repeater {
                                    model: ['reset', 'list', 'blank', 'detect', 'browse', 'open']
                                    Btn {
                                        required property string modelData
                                        line: row
                                        visible: !!row.has(modelData)
                                        label: row.has(modelData) ? row.has(modelData).label : ''
                                        size: 13; implicitHeight: 30
                                        onFired: {
                                            if (modelData === 'reset' || modelData === 'list' || modelData === 'blank') {
                                                row.focusMain()
                                                pane.later(row.rowId, modelData)
                                            } else pane.send(row.rowId, modelData)
                                        }
                                    }
                                }
                            }
                        }

                        Component {
                            id: choiceBody
                            Btn {
                                line: row
                                width: body.width
                                label: row.d.value + '  ▾'
                                lit: !row.d.auto; ghost: true
                                Accessible.name: row.d.label
                                function focusMain() { forceActiveFocus() }
                                onFired: { forceActiveFocus(); pane.choose(row.rowId, row.d.label, row.d.options, row.d.index) }
                            }
                        }
                        Component {
                            id: textBody
                            Field {
                                id: textField
                                width: body.width; accent: pane.accent
                                placeholder: row.d.placeholder
                                // The box follows the stored value, except while the
                                // change comes from the typing itself.
                                property bool typing: false
                                readonly property string stored: row.d.text
                                onStoredChanged: if (!typing && text !== stored) text = stored
                                Component.onCompleted: text = stored
                                function focusMain() { focusInput() }
                                onEdited: value => { typing = true; pane.send(row.rowId, 'write', value); typing = false }
                                input.onActiveFocusChanged: if (input.activeFocus) pane.reveal(row, textField)
                                // A browsed or detected path replaces what is shown.
                                Connections {
                                    target: pane
                                    function onValuesChanged() { if (!input.activeFocus && text !== row.d.text) text = row.d.text }
                                }
                            }
                        }
                        Component {
                            id: numberBody
                            Column {
                                width: body.width; spacing: 4
                                function focusMain() { number.focusInput() }
                                Row {
                                    anchors.right: row.stacked ? undefined : parent.right
                                    spacing: 6
                                    Btn { line: row; label: '−'; size: 18; width: 40; onFired: pane.send(row.rowId, 'step', -1) }
                                    Field {
                                        id: number
                                        width: 110; accent: pane.accent
                                        property bool typing: false
                                        readonly property string stored: row.d.text
                                        onStoredChanged: if (!typing) text = stored
                                        Component.onCompleted: text = stored
                                        input.horizontalAlignment: TextInput.AlignHCenter
                                        input.onActiveFocusChanged: if (input.activeFocus) pane.reveal(row, number); else text = stored
                                        onEdited: value => { typing = true; pane.send(row.rowId, 'write', value); typing = false }
                                    }
                                    Btn { line: row; label: '+'; size: 18; width: 40; onFired: pane.send(row.rowId, 'step', 1) }
                                }
                                Copy {
                                    width: parent.width; horizontalAlignment: row.stacked ? Text.AlignLeft : Text.AlignRight
                                    text: row.d.value; color: row.d.auto ? pane.muted : pane.accent; font.pixelSize: 12
                                }
                                Connections {
                                    target: pane
                                    function onValuesChanged() { if (!number.input.activeFocus && number.text !== row.d.text) number.text = row.d.text }
                                }
                            }
                        }
                        Component {
                            id: keyBody
                            Rectangle {
                                id: recorder
                                readonly property bool active: pane.recording === row.rowId
                                readonly property string label: active ? pane.words.press : row.d.value
                                width: body.width; height: 36
                                activeFocusOnTab: true
                                color: active ? '#533880' : activeFocus || tap.containsMouse ? '#38275a' : '#181329'
                                border.width: activeFocus ? 2 : 1; border.color: activeFocus ? '#ffffff' : '#5d4b80'
                                function focusMain() { forceActiveFocus() }
                                function mine(k) { return k === Qt.Key_Return || k === Qt.Key_Enter || k === Qt.Key_Space }
                                onActiveFocusChanged: if (activeFocus) pane.reveal(row, recorder); else if (active) pane.recording = ''
                                Keys.onShortcutOverride: event => event.accepted = active || mine(event.key)
                                Keys.onPressed: event => {
                                    if (!active) {
                                        if (mine(event.key) && !(event.modifiers & ~Qt.KeypadModifier)) { event.accepted = true; pane.recording = row.rowId }
                                        return
                                    }
                                    event.accepted = true
                                    if (event.key === Qt.Key_Escape) pane.recording = ''
                                    else if (![Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Control, Qt.Key_Meta, Qt.Key_AltGr].includes(event.key)) {
                                        pane.recording = ''
                                        pane.send(row.rowId, 'key', event.key + ':' + event.modifiers)
                                    }
                                }
                                Copy {
                                    anchors.fill: parent; anchors.margins: 4
                                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                    text: recorder.label; color: row.d.auto ? pane.ink : pane.accent; font.pixelSize: 14
                                    elide: Text.ElideRight; maximumLineCount: 1
                                }
                                MouseArea {
                                    id: tap; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: { recorder.forceActiveFocus(); pane.recording = row.rowId }
                                }
                            }
                        }
                        Component {
                            id: infoBody
                            Copy {
                                width: body.width; text: row.d.value; color: pane.ink
                                wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                function focusMain() {}
                            }
                        }
                        Component {
                            id: actionBody
                            Item {
                                width: body.width; height: 36
                                function focusMain() { go.forceActiveFocus() }
                                Btn {
                                    id: go; line: row
                                    anchors.right: row.stacked ? undefined : parent.right
                                    width: Math.min(parent.width, Math.max(150, implicitWidth))
                                    label: row.d.value
                                    onFired: { forceActiveFocus(); pane.send(row.rowId, 'run') }
                                }
                            }
                        }
                        Component {
                            id: listBody
                            Column {
                                id: list
                                width: body.width; spacing: 6
                                readonly property bool env: row.d.kind === 'env'
                                function focusMain() { entryName.focusInput() }
                                function pending() {
                                    if (env) return entryName.text || entryValue.text ? entryName.text + '=' + entryValue.text : ''
                                    return entryName.text
                                }
                                function addNow() { if (pending()) pane.send(row.rowId, 'add', pending()) }
                                function flush() { addNow() }
                                Connections {
                                    target: pane
                                    function onAddedChanged() {
                                        if (pane.added.split('#')[0] === row.rowId) { entryName.text = ''; entryValue.text = '' }
                                    }
                                }
                                Copy {
                                    width: parent.width; visible: !!row.d.value; text: row.d.value; color: pane.muted; font.pixelSize: 13
                                    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                }
                                Repeater {
                                    model: row.d.items
                                    Rectangle {
                                        required property string modelData
                                        required property int index
                                        width: list.width; height: 36; color: '#1d1630'
                                        Copy {
                                            x: 10; width: parent.width - 56; height: parent.height; text: modelData
                                            verticalAlignment: Text.AlignVCenter; elide: Text.ElideMiddle; maximumLineCount: 1
                                            wrapMode: Text.NoWrap; font.pixelSize: 14
                                        }
                                        Btn {
                                            line: row
                                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                            label: '×'; size: 18; implicitHeight: 32; width: 36
                                            Accessible.name: (pane.words.remove || '') + ' ' + modelData
                                            onFired: { list.focusMain(); pane.later(row.rowId, 'remove', index) }
                                        }
                                    }
                                }
                                Row {
                                    width: parent.width; spacing: 6
                                    Field {
                                        id: entryName
                                        accent: pane.accent
                                        width: list.env ? Math.round((parent.width - addButton.width - 12) * .4)
                                                        : parent.width - addButton.width - 6
                                        placeholder: list.env ? pane.words.name : pane.words.typed
                                        input.onActiveFocusChanged: if (input.activeFocus) pane.reveal(row, entryName)
                                        onEntered: if (list.env) entryValue.focusInput(); else list.addNow()
                                    }
                                    Field {
                                        id: entryValue
                                        visible: list.env; accent: pane.accent
                                        width: list.env ? parent.width - entryName.width - addButton.width - 12 : 0
                                        placeholder: pane.words.value
                                        input.activeFocusOnTab: list.env
                                        input.onActiveFocusChanged: if (input.activeFocus) pane.reveal(row, entryValue)
                                        onEntered: list.addNow()
                                    }
                                    Btn { id: addButton; line: row; label: pane.words.add || ''; onFired: list.addNow() }
                                }
                                Btn {
                                    visible: row.d.kind === 'folders'; line: row
                                    label: pane.words.add_folder || ''
                                    onFired: pane.send(row.rowId, 'browse')
                                }
                            }
                        }
                    }
                }
            }
        }

        // ---- save and cancel ------------------------------------------------
        Rectangle {
            id: footer
            y: parent.height - height
            width: parent.width
            // Longer words or a narrow window: the reset buttons take their own line.
            readonly property bool twoRows: pane.global && resets.width + actions.width + 60 > width
            height: (twoRows ? 106 : 64) + (pane.problem ? trouble.height + 8 : 0)
            color: '#f2120e20'
            Rectangle { width: parent.width; height: 1; color: pane.line }
            Copy { id: trouble; x: 24; y: 8; width: parent.width - 48; text: pane.problem; visible: !!text; color: '#ffb0b8'; font.pixelSize: 13 }
            Row {
                id: resets
                x: 24; y: parent.height - (footer.twoRows ? 92 : 50); spacing: 8
                visible: pane.global
                Btn { label: pane.words.reset_page || ''; enabled: !search.text && pane.page !== 'tools'; opacity: enabled ? 1 : .45
                      onFired: pane.send('', 'reset_page', pane.page) }
                Btn { label: pane.words.reset_all || ''; onFired: pane.send('', 'reset_all') }
            }
            Row {
                id: actions
                anchors.right: parent.right; anchors.rightMargin: 24; y: parent.height - 50; spacing: 10
                Copy {
                    visible: pane.dirty && pane.width >= 800; height: 36; verticalAlignment: Text.AlignVCenter
                    text: '●  ' + (pane.words.unsaved || ''); color: pane.accent; font.pixelSize: 13; rightPadding: 6
                }
                Btn { label: pane.words.cancel || ''; size: 16; width: Math.max(96, implicitWidth); onFired: pane.cancel() }
                Btn { label: pane.words.save || ''; size: 16; lit: true; width: Math.max(96, implicitWidth); onFired: pane.save() }
            }
        }
    }

    // ---- pop-up lists, questions and reports -----------------------------
    Rectangle {
        id: veil
        anchors.fill: parent; color: '#d607050e'
        visible: pane.modal || opacity > 0; opacity: pane.modal ? 1 : 0; enabled: pane.modal && !pane.leaving
        Behavior on opacity { enabled: pane.motion; NumberAnimation { duration: 120 } }
        MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: if (pane.choosing) pane.back(); onWheel: wheel => wheel.accepted = true }

        Rectangle {
            id: picker
            visible: pane.choosing !== null
            anchors.centerIn: parent
            width: Math.min(440, parent.width - 40)
            height: Math.min(parent.height - 40, pickTitle.height + list.count * 36 + 36)
            color: '#fa0f0c1b'; border.width: 1; border.color: pane.accent
            scale: pane.choosing || !pane.motion ? 1 : .97
            Behavior on scale { enabled: pane.motion; NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
            MouseArea { anchors.fill: parent }
            Copy { id: pickTitle; x: 18; y: 12; width: parent.width - 36; text: pane.choosing ? pane.choosing.title : ''
                   color: pane.accent; font.family: runes.name; font.pixelSize: 24 }
            ListView {
                id: list
                x: 10; y: pickTitle.y + pickTitle.height + 10; width: parent.width - 20; height: parent.height - y - 10
                clip: true; boundsBehavior: Flickable.StopAtBounds; keyNavigationWraps: true
                model: pane.choosing ? pane.choosing.options : []
                onModelChanged: if (pane.choosing) {
                    currentIndex = pane.choosing.index
                    forceActiveFocus()
                    Qt.callLater(function () { list.positionViewAtIndex(list.currentIndex, ListView.Contain) })
                }
                ScrollBar.vertical: ScrollBar {}
                Keys.onReturnPressed: pane.picked(currentIndex)
                Keys.onEnterPressed: pane.picked(currentIndex)
                Keys.onSpacePressed: pane.picked(currentIndex)
                Keys.onTabPressed: incrementCurrentIndex()
                Keys.onBacktabPressed: decrementCurrentIndex()
                delegate: Rectangle {
                    required property string modelData
                    required property int index
                    width: list.width; height: 36
                    color: list.currentIndex === index ? '#352552' : 'transparent'
                    border.width: list.currentIndex === index ? 2 : 0; border.color: '#ffffff'
                    Copy { x: 12; width: parent.width - 44; height: parent.height; text: modelData; verticalAlignment: Text.AlignVCenter
                           elide: Text.ElideRight; maximumLineCount: 1; wrapMode: Text.NoWrap }
                    Copy { anchors.right: parent.right; anchors.rightMargin: 12; height: parent.height; verticalAlignment: Text.AlignVCenter
                           text: pane.choosing && pane.choosing.index === index ? '✓' : ''; color: pane.accent }
                    MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onPositionChanged: list.currentIndex = index; onClicked: pane.picked(index) }
                }
            }
        }

        Rectangle {
            visible: !!pane.question.title
            anchors.centerIn: parent
            width: Math.min(480, parent.width - 40); height: asked.height + 36
            color: '#fa0f0c1b'; border.width: 1; border.color: pane.accent
            MouseArea { anchors.fill: parent }
            Column {
                id: asked
                x: 20; y: 18; width: parent.width - 40; spacing: 14
                Copy { width: parent.width; text: pane.question.title || ''; color: pane.accent; font.family: runes.name; font.pixelSize: 28 }
                Copy { width: parent.width; text: pane.question.text || '' }
                Flow {
                    width: parent.width; spacing: 10
                    Repeater {
                        id: answers
                        model: pane.question.buttons || []
                        Btn {
                            required property var modelData
                            required property int index
                            label: modelData.label; lit: modelData.primary; size: 16
                            onFired: pane.later('', 'answer', modelData.id)
                            Keys.onLeftPressed: answers.itemAt((index + answers.count - 1) % answers.count).forceActiveFocus()
                            Keys.onRightPressed: answers.itemAt((index + 1) % answers.count).forceActiveFocus()
                        }
                    }
                }
            }
        }

        Rectangle {
            visible: !!pane.report
            anchors.fill: parent; anchors.margins: 28
            color: '#fc100d1d'; border.width: 1; border.color: pane.accent
            MouseArea { anchors.fill: parent }
            Copy { x: 20; y: 14; width: parent.width - 40; text: pane.reportTitle; color: pane.accent; font.family: runes.name; font.pixelSize: 28 }
            Flickable {
                id: reading
                x: 20; y: 60; width: parent.width - 40; height: parent.height - 120
                contentHeight: reportText.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar {}
                TextEdit { id: reportText; width: parent.width - 12; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
                           text: pane.report; color: pane.ink; readOnly: true; selectByMouse: true
                           font.family: 'DejaVu Sans Mono'; font.pixelSize: 13 }
            }
            Btn {
                id: closeReport
                anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 48
                label: pane.words.close || ''
                onVisibleChanged: if (visible) Qt.callLater(function () { closeReport.forceActiveFocus() })
                onFired: pane.report = ''
                Keys.onUpPressed: reading.contentY = Math.max(0, reading.contentY - 60)
                Keys.onDownPressed: reading.contentY = Math.max(0, Math.min(reading.contentHeight - reading.height, reading.contentY + 60))
            }
        }
    }
}
