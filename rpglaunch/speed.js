// Launcher appends the v1 argument. No changes to requestAnimationFrame or audio.
(function (spec) {
    'use strict';
    var parts = spec.split(':'), locked = 1, held = false, rate = 1, hud;
    var down = Object.create(null);
    function log(msg) {
        try { process.stderr.write('[rpgl-speed] ' + msg + '\n'); }
        catch (_) { console.warn('[rpgl-speed]', msg); }
    }
    function refresh() {
        rate = held ? parseInt(parts[3], 10) : locked;
        log(rate + 'x');
        if (parts[4] !== '1') return;
        try {
            if (!hud) {
                hud = document.createElement('div');
                hud.style.cssText = 'position:fixed;top:8px;left:8px;z-index:2147483647;color:white;background:#211b36;padding:6px 12px;border-radius:6px;font:bold 18px sans-serif;pointer-events:none';
                document.body.appendChild(hud);
            }
            hud.textContent = rate + 'x';
            hud.hidden = rate === 1;
        } catch (e) { log(e.message); }
    }
    function key(e) {
        var k = e.key;
        if (k !== parts[1] && k !== parts[2]) return;
        if (e.type === 'keydown' && (e.altKey || e.ctrlKey || e.metaKey)) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        var active = e.type === 'keydown';
        if (!!down[k] === active) return;
        down[k] = active;
        if (k === parts[2]) held = active;
        else if (active) locked = locked % 4 + 1;
        refresh();
    }
    var attempts = 0;
    function install() {
        var manager = window.SceneManager;
        if (!manager || typeof manager.updateScene !== 'function' || !window.Input) {
            if (++attempts < 200) return window.setTimeout(install, 50);
            return log('SceneManager or Input unavailable');
        }
        var original = manager.updateScene;
        manager.updateScene = function () {
            var scene = this._scene, value = original.apply(this, arguments);
            // Do not repeat one-shot keys, transitions or loading screens.
            for (var i = 1; i < rate && scene && this._scene === scene; i++) {
                if (!(this._sceneStarted || (typeof scene.isStarted === 'function' && scene.isStarted())) || this._nextScene || typeof this.updateInputData !== 'function') break;
                try {
                    this.updateInputData();
                    original.apply(this, arguments);
                } catch (e) {
                    locked = 1; held = false; refresh(); log(e.message); break;
                }
            }
            return value;
        };
        window.addEventListener('keydown', key, true);
        window.addEventListener('keyup', key, true);
        window.addEventListener('blur', function () {
            down = Object.create(null); held = false; refresh();
        });
        log(spec);
    }
    window.addEventListener('load', install, {once: true});
})
