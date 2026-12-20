// Appended contract, injected by the temporary NW package. ES5 for old MV.
(function (spec) {
    'use strict';
    var p = spec.split(':'), locked = 1, held = false, rate = 1, down = {}, failed = false;
    var toggle = p[5] || 'F6', wand = p[6] || 'F10', visible = p[7] === '1';
    var mode = p[4] === '1' ? p[8] || 'toolbar' : 'off', timer, actor = 0;
    var ui, bar, badge, menu, toast, counter, buttons = [], page, index = 0, offset = 0;
    var floating = p[10] === '1', game = floating;
    function syncFocus() {
        if (!ui) return;
        badge.textContent = game ? 'Delete: Menu' : floating ? 'Delete: Game' : 'Insert: Float';
        ui.style.visibility = visible ? 'visible' : 'hidden';
        toast.style.visibility = 'visible';
        bar.style.pointerEvents = menu.style.pointerEvents = game ? 'none' : 'auto';
        if (game || !visible) {
            if (ui.contains(document.activeElement)) document.activeElement.blur();
        } else focus(index);
    }
    function log(msg) {
        try { process.stderr.write('[rpgl-speed] ' + msg + '\n'); }
        catch (_) { console.warn('[rpgl-speed]', msg); }
    }
    function notice(msg) {
        if (!toast) return;
        clearTimeout(timer);
        toast.textContent = msg;
        toast.hidden = false;
        timer = setTimeout(function () { toast.hidden = true; }, 1000 * Number(p[9] || 2));
    }
    function refresh() {
        var old = rate;
        rate = failed ? 1 : held ? parseInt(p[3], 10) : locked;
        if (counter) counter.textContent = mode === 'toolbar' || mode === 'both' ? rate + 'x' : '';
        if (rate === old) return;
        log(rate + 'x');
        if (mode === 'toast' || mode === 'both' || (mode === 'toolbar' && !visible)) notice(rate + 'x');
    }
    function cycle() { locked = locked % 4 + 1; refresh(); }
    function element(parent, tag, css) {
        var el = document.createElement(tag);
        el.style.cssText = 'box-sizing:border-box;color:white;font:16px sans-serif;' + css;
        parent.appendChild(el);
        return el;
    }
    function button(parent, name, action, row) {
        var b = element(parent, 'button', 'background:#29253e;border:0;border-radius:6px;cursor:pointer;margin:2px;' +
            (row ? 'display:block;width:100%;text-align:left;padding:9px' : 'min-width:42px;height:42px;vertical-align:middle'));
        b.title = name;
        b.setAttribute('aria-label', name);
        b.onclick = function () {
            try { action(); log('toolbar action'); }
            catch (e) { log(e.message); notice('Unavailable'); }
        };
        if (row) b.textContent = name;
        return b;
    }
    function focus(i) {
        var a = page ? menu.querySelectorAll('button') : buttons;
        if (!a.length) return;
        index = (i + a.length) % a.length;
        a[index].focus();
        for (var j=0; j<a.length; j++) a[j].style.background = j === index ? '#6943ce' : '#29253e';
        if (page) a[index].scrollIntoView(false);
    }
    function show(on, panel) {
        if (!visible || !on) game = floating;
        visible = on;
        page = panel;
        if (!ui) return;
        index = 0;
        bar.hidden = !on;
        menu.hidden = !panel;
        menu.textContent = '';
        if (panel) draw(panel);
        syncFocus();
        log(on ? panel || 'opened' : 'closed');
    }
    function back() { show(!!page, page && page.indexOf('data') === 0 ? 'Cheat' : null); }
    var boost, walk = false;
    function replenish() {
        if (!boost) return;
        try {
            if (!window.$gameParty || window.$gameParty.members().indexOf(boost) < 0) { boost = null; return; }
            if (boost.hp > 0) {
                if (boost.hp < boost.mhp) boost.setHp(boost.mhp);
                if (boost.mp < boost.mmp) boost.setMp(boost.mmp);
            }
        } catch (e) { boost = null; log(e.message); }
    }
    function numeric(n) {
        try {
            var members = window.$gameParty.members(), player = window.$gamePlayer;
            if (!members.length) return back();
            if (n < 4) walk = !walk;
            else if (n < 6) actor = (actor + members.length + (n === 4 ? -1 : 1)) % members.length;
            else if (walk) player.setThrough(!player.isThrough());
            else boost = boost === members[actor] ? null : members[actor];
            show(true, 'Numeric');
        } catch (e) { log(e.message); notice('Unavailable'); }
    }
    function draw(panel) {
        function add(label, action) { button(menu, label, action, true); }
        function heading(label) { element(menu, 'div', 'padding:8px;font-weight:bold').textContent = label; }
        heading(panel);
        if (panel === 'Shortcuts') {
            heading(toggle + ' Toolbar / ' + wand + ' Cheat');
            heading(p[1] + ' Speed / ' + p[2] + ' Turbo');
        } else if (panel !== 'Pause') {
            var party = window.$gameParty, members = party && party.members();
            if (!members || !members.length) heading('Start a game first');
            else if (panel === 'Numeric') {
                var on = walk ? window.$gamePlayer.isThrough() : boost === members[actor];
                add('[2] '+(walk ? 'Walk through' : 'Refill HP/MP')+' [3]',function () { numeric(3); });
                add('[4] Actor: '+members[actor].name()+' [5]',function () { numeric(5); });
                add('[6] Status: '+(on ? 'ON' : 'OFF'),function () { numeric(6); });
            } else if (panel === 'Cheat') {
                add('Numeric panel', function () { show(true,'Numeric'); });
                actor %= members.length;
                var target = members[actor];
                add('Actor: ' + target.name() + ' >', function () { actor++; show(true, panel); });
                add('Level Up', function () { target.changeLevel(target.level + 1, false); notice('Level ' + target.level); });
                add('Gain Gold +1000', function () { party.gainGold(1000); notice(String(party.gold())); });
                ['Items','Weapons','Armors','Switches','Variables'].forEach(function (type) {
                    add('Get / Edit ' + type, function () { offset = 0; show(true, 'data' + type); });
                });
                add('Heal Party', function () { members.forEach(function (m) { m.recoverAll(); }); notice('OK'); });
                var sys = window.$gameSystem;
                if (sys && sys.isEncounterEnabled) add('Encounters: ' + sys.isEncounterEnabled(), function () {
                    if (sys.isEncounterEnabled()) sys.disableEncounter(); else sys.enableEncounter();
                    show(true, panel);
                });
            } else {
                var key = panel.slice(4).toLowerCase(), state = key === 'variables' || key === 'switches';
                var data = state ? window.$dataSystem[key] : window['$' + panel];
                var store = state && window['$game' + panel.slice(4)];
                if (offset) add('< Previous', function () { offset -= 20; show(true, panel); });
                data.slice(offset+1, offset+21).forEach(function (item, i) {
                    var id = offset+i+1;
                    if (state) add(id+' '+item+' : '+store.value(id), function () {
                        var value = window.prompt(key + ' #' + id + (key === 'switches' ? ' (0/1)' : ' (integer)'));
                        if (value === null || !/^-?\d{1,9}$/.test(value)) return;
                        if (key === 'switches' && !/^[01]$/.test(value)) return;
                        store.setValue(id, key === 'switches' ? value === '1' : Number(value));
                        show(true, panel);
                    });
                    else if (item && item.name) add(id+' '+item.name+' +1', function () {
                        party.gainItem(item,1,false); notice(item.name+' : '+party.numItems(item));
                    });
                });
                if (data.length > offset+21) add('Next >', function () { offset += 20; show(true, panel); });
            }
        }
        add('Cancel', back);
    }
    function mount() {
        ui = element(document.body, 'div', 'position:fixed;top:0;left:50%;transform:translateX(-50%);z-index:2147483647;text-align:center;pointer-events:none');
        var style = 'pointer-events:auto;background:rgba(17,15,34,.96);padding:6px;border-radius:10px;';
        bar = element(ui,'div',style+'white-space:nowrap');
        menu = element(ui,'div',style+'width:300px;max-height:68vh;overflow:auto;margin:6px auto');
        badge = element(ui,'div',style+'pointer-events:none');
        toast = element(ui,'div', 'background:#231f3a;padding:8px;border-radius:8px;width:fit-content;margin:8px auto');
        toast.hidden = true;
        function icon(b,path) {
            b.innerHTML = '<svg width="21" height="20" viewBox="0 0 24 24" style="vertical-align:middle"><path fill="none" stroke="white" stroke-width="2" stroke-linejoin="round" d="'+path+'"/></svg>';
        }
        function tool(label,path,action) {
            var b = button(bar,label,action);
            icon(b,path); buttons.push(b); return b;
        }
        counter = element(tool('Speed','M3 5L11 12 3 19Z M12 5L20 12 12 19Z',cycle),'span','padding-left:3px');
        tool('Cheat','M3 18L16 5 19 8 6 21Z M12 9L15 12 M6 2V8 M3 5H9 M19 14V20 M16 17H22',function () { show(true,'Cheat'); });
        tool('Pause','M8 4V20 M16 4V20',function () { game = false; show(true,'Pause'); });
        tool('Fullscreen','M3 9V3H9 M15 3H21V9 M21 15V21H15 M9 21H3V15',function () { window.nw.Window.get().toggleFullscreen(); });
        tool('Shortcuts','M2 5H22V19H2Z M5 9H7 M9 9H11 M13 9H15 M17 9H19 M7 15H17',function () { show(true,'Shortcuts'); });
        tool('Hide','M4 16L12 8 20 16',function () { show(false); });
        ['mousedown','mouseup','pointerdown','pointerup','wheel','click'].forEach(function (k) {
            ui.addEventListener(k,function (e) { e.stopPropagation(); });
        });
        refresh(); show(visible);
    }
    function key(e) {
        var k = e.key, active = e.type === 'keydown';
        if (!active && !down[k]) return;
        if (active && (e.altKey || e.ctrlKey || e.metaKey)) return;
        var number = !game && page === 'Numeric' && /^[2-6]$/.test(k);
        if (!number && k !== p[1] && k !== p[2] && k !== toggle && k !== wand &&
            !(visible && (k === 'Insert' || k === 'Delete')) && !(visible && !game && /^(Arrow(Left|Up|Right|Down)|Enter|Escape|[zZxX])$/.test(k)) && !down[k]) return;
        e.preventDefault(); e.stopImmediatePropagation();
        if (!!down[k] === active) return;
        down[k] = active;
        if (k === p[2]) { held = active; refresh(); }
        else if (active) {
            if (k === 'Insert') { floating = !floating; game = floating; syncFocus(); }
            else if (k === 'Delete') { if (floating) game = !game; syncFocus(); }
            else if (number) numeric(Number(k));
            else if (k === p[1]) cycle();
            else if (k === toggle) show(!visible);
            else if (k === wand) show(true,'Cheat');
            else if (/^(Escape|x|X)$/.test(k)) back();
            else if (/^(Enter|z|Z)$/.test(k)) document.activeElement.click();
            else focus(index + (/Left|Up/.test(k) ? -1 : 1));
        }
    }
    var attempts = 0;
    function install() {
        var manager = window.SceneManager;
        if (!manager || typeof manager.updateScene !== 'function' || !window.Input) {
            if (++attempts < 200) return window.setTimeout(install, 50);
            return log('SceneManager or Input unavailable');
        }
        if (typeof document !== 'undefined') mount();
        var original = manager.updateScene;
        manager.updateScene = function () {
            if (visible && !game) return;
            var scene = this._scene, value = original.apply(this, arguments);
            replenish();
            for (var i=1; i<rate && scene && this._scene === scene; i++) {
                try {
                    if (!(this._sceneStarted || (typeof scene.isStarted === 'function' && scene.isStarted())) || this._nextScene || typeof this.updateInputData !== 'function') break;
                    this.updateInputData();
                    original.apply(this, arguments);
                    replenish();
                } catch (e) {
                    failed = true; refresh(); log('disabled 1x: '+e.message); break;
                }
            }
            return value;
        };
        window.addEventListener('keydown', key, true);
        window.addEventListener('keyup', key, true);
        window.addEventListener('blur', function () { down = {}; held = false; refresh(); });
        log(spec);
    }
    window.addEventListener('load', install, {once:true});
})
