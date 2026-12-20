// Appended v1 contract, no game assets or DOM skins. ES5 syntax for MV.
(function (spec) {
    'use strict';
    var p = spec.split(':'), locked = 1, held = false, rate = 1, down = {}, failed = false;
    var toggle = p[5] || 'F6', wand = p[6] || 'F10', visible = p[7] === '1';
    var mode = p[4] === '1' ? p[8] || 'toolbar' : 'off', actor = 0;
    var floating = p[10] === '1', game = floating, lang = p[11] === 'pt-BR' ? 1 : 0;
    var canvas, ctx, page, row = 0, toolIndex = 0, scroll = 0, count = 8, timer, toastTimer;
    var boost, walk = false, note = '', toast = false, query = '', catalog, edit, buffer, field;
    var steps = {gold:1000, other:1}, repeat, started, pending, focusKey;
    var dataPages = ['items','weapons','armors','switches','variables'];
    var groups = {main:['group','level','gold','bag','world','system','speed','numeric'],
        group:['actor','level','heal','stats'], bag:dataPages.slice(0,3), world:['encounter'],
        system:['switches','variables','numeric'], speed:['rate']};
    var BG = '#101A2C', LIGHT = '#EFF6FF', MUTED = '#A6B8D0', MINT = '#5EEAC2';
    var icons = [[0,36,54,63,54,36,0],[17,56,17,2,4,10,16],[0,54,54,54,54,54,0],[119,65,65,0,65,65,119],[0,127,85,107,65,127,0],[0,34,20,8,20,34,0],[24,26,1,60,126,126,0],[8,28,62,8,8,8,8],[28,34,73,73,73,34,28],[28,20,127,65,93,93,127],[28,42,73,127,73,42,28],[18,127,18,0,36,127,36],[65,69,85,85,85,85,127],[0,16,8,4,8,16,0]];
    var labels = {
      "main": ["Cheats", "Cheats"],
      "group": ["Party", "Grupo"],
      "level": ["Level", "Nível"],
      "gold": ["Gold", "Ouro"],
      "bag": ["Items", "Itens"],
      "world": ["World", "Mundo"],
      "system": ["System", "Sistema"],
      "speed": ["Speed", "Velocidade"],
      "numeric": ["Numeric panel", "Painel numérico"],
      "actor": ["Actor", "Personagem"],
      "heal": ["Heal party", "Curar grupo"],
      "stats": ["Attributes", "Atributos"],
      "items": ["Items", "Itens"],
      "weapons": ["Weapons", "Armas"],
      "armors": ["Armor", "Armaduras"],
      "switches": ["Switches", "Switches"],
      "variables": ["Variables", "Variáveis"],
      "encounter": ["Encounters", "Encontros"],
      "pause": ["Resume", "Retomar"],
      "help": ["Shortcuts", "Atalhos"],
      "search": ["Search", "Buscar"],
      "step": ["Step", "Passo"],
      "game": ["Game", "Jogo"],
      "blocked": ["Paused", "Pausado"],
      "empty": ["No results", "Sem resultados"],
      "start": ["Load a game", "Carregue um jogo"],
      "unavailable": ["Unavailable", "Indisponível"],
      "walk": ["Walk through", "Atravessar"],
      "refill": ["Refill HP/MP", "Repor HP/MP"],
      "back": ["Back", "Voltar"],
      "mode": ["Mode", "Modo"]
    };
    function t(k) { return labels[k][lang]; }
    function log(msg) {
        try { process.stderr.write('[rpgl-speed] ' + msg + '\n'); }
        catch (_) { console.warn('[rpgl-speed]', msg); }
    }
    function notice(s) {
        note = s; log(s); clearTimeout(timer);
        timer = setTimeout(function () { note = ''; paint(); },1600);
    }
    function refresh() {
        var old = rate;
        rate = failed ? 1 : held ? parseInt(p[3],10) : locked;
        if (rate === old) return;
        log(rate+'x');
        if (mode === 'toast' || mode === 'both' || (mode === 'toolbar' && !visible)) {
            toast = true; clearTimeout(toastTimer);
            toastTimer = setTimeout(function () { toast = false; paint(); },1000*Number(p[9] || 2));
        }
        paint();
    }
    function cycle() { locked = locked % 4 + 1; refresh(); }
    function stop() { clearTimeout(repeat); focusKey = null; }
    function go(next) {
        stop(); edit = catalog = null; note = query = ''; page = next; row = scroll = 0;
    }
    function show(on, panel) {
        visible = on; game = floating; go(panel); toolIndex = panel ? 1 : 0;
        log(on ? 'opened' : 'closed');
    }
    function back() {
        if (!page || page === 'pause') return show(false);
        var parents = {items:'bag',weapons:'bag',armors:'bag',variables:'system',switches:'system',stats:'group'};
        go(page === 'main' || page === 'help' ? null : parents[page] || 'main');
    }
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
        var members = window.$gameParty.members(), player = window.$gamePlayer;
        if (!members.length) return back();
        if (n < 4) walk = !walk;
        else if (n < 6) actor = (actor + members.length + (n === 4 ? -1 : 1)) % members.length;
        else if (walk) player.setThrough(!player.isThrough());
        else boost = boost === members[actor] ? null : members[actor];
        notice(rows()[Math.floor(n/2)-1].slice(1).join(' '));
    }
    function safe(s) {
        return String(s).replace(/[^ -~\u00a0-\u00ff]/g,function (c) {
            return 'U+' + ('000'+c.charCodeAt(0).toString(16).toUpperCase()).slice(-4);
        });
    }
    function data() {
        if (catalog) return catalog;
        var state = page === 'switches' || page === 'variables';
        var items = state ? window.$dataSystem[page] : window['$data'+page.charAt(0).toUpperCase()+page.slice(1)];
        catalog = [];
        items.forEach(function (obj,id) {
            if (!id || obj == null || (!state && !obj.name)) return;
            var name = state ? obj : obj.name;
            if ((id+' '+name+' '+safe(name)).toLowerCase().indexOf(query.toLowerCase()) >= 0)
                catalog.push([id,id+'  '+safe(name),obj]);
        });
        if (!catalog.length) catalog.push(['back',t('empty')]);
        return catalog;
    }
    function rows() {
        if (!page) return [];
        if (page === 'pause') return [['pause',t('pause')]];
        if (page === 'help') return [['back',toggle+'   /   '+wand],['back',p[1]+'   /   '+p[2]],['back','Insert  '+t('mode')+'   /   Delete  '+(lang ? 'Foco' : 'Focus')]];
        var party = window.$gameParty, members = party && party.members();
        if (!members || !members.length) return [['back',t('start')]];
        actor %= members.length;
        var a = members[actor];
        if (dataPages.indexOf(page) >= 0) return data();
        if (page === 'numeric') return [[3,'2/3  '+t(walk ? 'walk' : 'refill')],[5,'4/5  '+safe(a.name())],
            [6,'6  Status',(walk ? window.$gamePlayer.isThrough() : boost === a) ? 'ON' : 'OFF']];
        if (page === 'stats') return ['MHP','MMP','ATK','DEF','MAT','MDF','AGI','LUK'].map(function (k,i) {
            return [i,k,a.param(i)];
        });
        return groups[page].map(function (k) {
            var value;
            if (k === 'actor') value = safe(a.name());
            if (k === 'level') value = a.level;
            if (k === 'gold') value = party.gold();
            if (k === 'rate') value = rate+'x';
            if (k === 'encounter') value = window.$gameSystem.isEncounterEnabled() ? 'ON' : 'OFF';
            return [k,t(k === 'rate' ? 'speed' : k),value];
        });
    }
    function editable(k) {
        return k !== 'back' && (k === 'level' || k === 'gold' || page === 'stats' ||
            (page !== 'switches' && dataPages.indexOf(page) >= 0));
    }
    function act(entry,dir) {
        var k = entry[0], label = entry[1], item = entry[2], delta = dir*steps[k === 'gold' ? 'gold' : 'other'];
        if (k === 'pause' || k === 'back') return back();
        if (page === 'numeric') return numeric(k);
        if (groups[k] || dataPages.indexOf(k) >= 0 || k === 'stats' || k === 'numeric') return go(k);
        var party = window.$gameParty, members = party.members(), a = members[actor], before, sys = window.$gameSystem;
        if (k === 'actor') {
            actor = (actor + dir + members.length) % members.length;
            return notice(safe(members[actor].name()));
        }
        if (k === 'level') {
            before = a.level;
            a.changeLevel(Math.max(1,Math.min(before+delta,a.maxLevel ? a.maxLevel() : 99)),false);
            delta = a.level - before;
        } else if (k === 'gold') {
            before = party.gold(); party.gainGold(delta); delta = party.gold()-before;
        } else if (k === 'heal') members.forEach(function (m) { m.recoverAll(); });
        else if (k === 'encounter') {
            if (sys.isEncounterEnabled()) sys.disableEncounter(); else sys.enableEncounter();
        } else if (k === 'rate') cycle();
        else if (page === 'stats') { a.addParam(k,delta); delta = a.param(k)-item; }
        else if (page === 'switches') window.$gameSwitches.setValue(k,!window.$gameSwitches.value(k));
        else if (page === 'variables') {
            before = window.$gameVariables.value(k);
            if (typeof before !== 'number') return notice(t('unavailable'));
            window.$gameVariables.setValue(k,before+delta);
        } else {
            before = party.numItems(item); party.gainItem(item,delta,false); delta = party.numItems(item)-before;
        }
        notice((editable(k) ? (delta >= 0 ? '+' : '')+delta : 'OK')+' '+label);
    }
    function tool(i) {
        toolIndex = i; go(null);
        if (i === 0) cycle();
        if (i === 1) go('main');
        if (i === 2) go('pause');
        if (i === 3) window.nw.Window.get().toggleFullscreen();
        if (i === 4) go('help');
        if (i === 5) show(false);
    }
    function box(x,y,w,h,c,r) {
        ctx.fillStyle = c; r = r || 0;
        ctx.fillRect(x+r,y,w-2*r,h);
        for (var i=0; i<r; i++) {
            var dx = r-i-0.5, inset = r-Math.round(Math.sqrt(r*r-dx*dx));
            ctx.fillRect(x+i,y+inset,1,h-2*inset);
            ctx.fillRect(x+w-1-i,y+inset,1,h-2*inset);
        }
    }
    function text(x,y,w,h,str,c,size,align) {
        size = size || 17;
        ctx.font = Math.round(size*0.82)+'px "Noto Sans", "DejaVu Sans", Arial, sans-serif';
        ctx.fillStyle = c || LIGHT; ctx.textBaseline = 'middle';
        ctx.textAlign = ['left','center','right'][align || 0];
        ctx.fillText(String(str).slice(0,Math.floor(w/(size*0.49))),x+w*(align || 0)/2,y+h/2,w);
    }
    function icon(index,x,y,c) {
        icons[index].forEach(function (bits,j) {
            for (var i=0;i<7;i++) if (bits & (64 >> i)) box(x+i*2,y+j*2,2,2,c);
        });
    }
    function panel(list) {
        var n = Math.min(count,list.length), bottom = 104+32*n;
        row = Math.max(0, Math.min(row,list.length-1));
        var target = 32*Math.max(0,Math.min(row-Math.floor(count/2),list.length-n));
        scroll += Math.abs(target-scroll) < 1 ? target-scroll : (target-scroll)*0.32;
        if (scroll !== target && !pending) {
            pending = true; window.requestAnimationFrame(function () { pending = false; paint(); });
        }
        box(0,60,348,bottom-18,BG,10);
        text(16,60,190,44,t(page),LIGHT,21);
        var focus = game ? t('game') : floating ? 'Menu' : t('blocked');
        text(210,60,122,44,focus+'  /  '+(game || floating ? 'Del' : 'Ins'),MINT,15,2);
        var offset = Math.round(scroll), first = Math.floor(offset/32);
        ctx.save(); ctx.beginPath(); ctx.rect(0,104,348,n*32); ctx.clip();
        list.slice(first,first+n+1).forEach(function (entry,i) {
            var j = first+i, k = entry[0], value = entry[2], y = 104+j*32-offset;
            if (y+30 <= 104 || y >= bottom) return;
            var active = j === row && !game, c = active ? MINT : LIGHT;
            if (active) box(9,y,328,30,'#19453F',6);
            var id = {group:6,level:7,gold:8,bag:9,world:10,system:11,speed:0,numeric:12}[k];
            icon(id == null ? 13 : id,19,y+8,active ? MINT : MUTED);
            if (dataPages.indexOf(page) >= 0) value = null;
            if (page === 'switches' && k !== 'back') value = window.$gameSwitches.value(k) ? 'ON' : 'OFF';
            if (page === 'variables' && k !== 'back') value = safe(window.$gameVariables.value(k));
            text(45,y,value != null ? 176 : 258,30,entry[1],c);
            if (value != null) text(222,y,99,30,value,c,16,2);
            else if (k !== 'back') icon(13,310,y+8,MUTED);
        });
        ctx.restore();
        if (list.length > n) {
            var h = Math.max(10,Math.floor(32*n*n/list.length));
            box(341,104+Math.floor(offset*(32*n-h)/(32*(list.length-n))),2,h,MINT);
        }
        box(12,bottom+2,324,1,'#293A51');
        var k = list[row][0], step = steps[k === 'gold' ? 'gold' : 'other'];
        var tip = editable(k) ? 'S '+t('step')+' '+step+'   D #   < >' : 'Enter OK    Esc '+t('back');
        if (dataPages.indexOf(page) >= 0) tip += '   F '+t('search');
        text(12,bottom+4,324,34,edit ? t(edit)+': '+safe(buffer)+'_' : note || tip,note || edit ? MINT : MUTED,15,1);
    }
    function paint() {
        if (!ctx) return;
        canvas.style.display = visible || toast ? 'block' : 'none';
        canvas.style.pointerEvents = visible && !game ? 'auto' : 'none';
        if (!visible && !toast) return;
        ctx.clearRect(0,0,348,420);
        if (visible) {
            box(0,4,348,48,BG,10);
            for (var i=0;i<6;i++) {
                var active = !game && toolIndex === i;
                if (active) box(8+i*56,10,52,36,'#19453F',6);
                var badge = !i && (mode === 'toolbar' || mode === 'both');
                icon(i,(badge ? 13 : 27)+56*i,21,active ? MINT : LIGHT);
                if (badge) text(30,10,28,36,rate+'x',MINT,16);
            }
            if (page) {
                try { panel(rows()); }
                catch (e) { log(e.message); go(null); }
            } else {
                box(74,57,200,25,BG,6);
                text(74,57,200,25,game ? 'Del   Menu' : 'Ins   '+t('mode')+'   /   Del   '+t('game'),MUTED,14,1);
            }
        }
        if (toast && (!visible || mode !== 'toolbar')) {
            box(146,5,56,34,BG,6); text(146,5,56,34,rate+'x',MINT,18,1);
        }
    }
    function move(delta) { row = Math.max(0,Math.min(rows().length-1,row+delta)); }
    function start(k,dir) {
        stop(); move(dir); started = Date.now(); focusKey = k;
        repeat = setTimeout(function again() {
            if (!visible || !page || game || focusKey !== k) return;
            move(dir); paint(); repeat = setTimeout(again,Math.max(35,160/(1+(Date.now()-started)*0.0015)));
        },320);
    }
    function navigate(k) {
        if (edit) {
            if (k === 'Escape') edit = null;
            else if (k === 'Backspace') buffer = buffer.slice(0,-1);
            else if (k === 'Enter') {
                if (edit === 'search') { query = buffer; catalog = null; row = scroll = 0; }
                else if (+buffer > 0) steps[field] = +buffer;
                edit = null;
            } else if (k.length === 1 && (edit === 'search' || /^\d$/.test(k))) buffer = (buffer+k).slice(0,edit === 'search' ? 48 : 7);
            return;
        }
        if (k === 'Escape' || k === 'x') return back();
        var enter = k === 'Enter' || k === 'z', left = k === 'ArrowLeft', right = k === 'ArrowRight';
        if (!page) {
            if (enter) return tool(toolIndex);
            if (left || right) toolIndex = (toolIndex+(left ? 5 : 1))%6;
            return;
        }
        var entry = rows()[row], id = entry[0];
        field = id === 'gold' ? 'gold' : 'other';
        if (page === 'numeric' && /^[2-6]$/.test(k)) return numeric(+k);
        if (k === 'ArrowDown' || k === 'ArrowUp') start(k,k === 'ArrowDown' ? 1 : -1);
        else if (k === 'PageDown' || k === 'PageUp') move(k === 'PageDown' ? count : -count);
        else if (k === 'Home' || k === 'End') move(k === 'Home' ? -Infinity : Infinity);
        else if (k === 'f' && dataPages.indexOf(page) >= 0) { edit = 'search'; buffer = query; stop(); }
        else if (k === 'd' && editable(id)) { edit = 'step'; buffer = ''; stop(); }
        else if (k === 's' && editable(id)) {
            var values = field === 'gold' ? [1,10,100,1000,10000,100000,1000000] : [1,10,100];
            steps[field] = values.filter(function (v) { return v > steps[field]; })[0] || 1;
        } else if (right && page === 'main' && !row) row = 6;
        else if (left && !editable(id) && id !== 'actor') back();
        else if (left || right || enter) act(entry,left ? -1 : 1);
    }
    function key(e) {
        var k = e.key, active = e.type === 'keydown';
        if (!active && !down[k]) return;
        if (active && (e.altKey || e.ctrlKey || e.metaKey)) return;
        if (!down[k] && k !== p[1] && k !== p[2] && k !== toggle && k !== wand &&
            !(visible && (!game || k === 'Insert' || k === 'Delete'))) return;
        e.preventDefault(); e.stopImmediatePropagation();
        if (!!down[k] === active) return;
        down[k] = active;
        if (k === p[2]) { held = active; refresh(); }
        if (!active) { if (focusKey === k) stop(); return; }
        try {
            if (k === p[1]) cycle();
            else if (k === toggle) show(!visible);
            else if (k === wand) show(true,'main');
            else if (k === 'Insert') { floating = !floating; game = floating; edit = null; stop(); }
            else if (k === 'Delete') { if (floating) game = !game; edit = null; stop(); }
            else if (!game) navigate(k.length === 1 ? k.toLowerCase() : k);
        } catch (err) { log(err.message); notice(t('unavailable')); }
        paint();
    }
    function mount() {
        canvas = document.createElement('canvas');
        canvas.width = 348; canvas.height = 420;
        canvas.style.cssText = 'position:fixed;top:0;left:50%;transform:translateX(-50%);z-index:2147483647;width:348px;height:auto;max-width:100vw;margin:0;';
        ctx = canvas.getContext('2d'); document.body.appendChild(canvas);
        function resize() {
            count = Math.min(8,Math.max(2,Math.floor((window.innerHeight-156)/32)));
            paint();
        }
        window.addEventListener('resize',resize); resize();
        ['mousedown','mouseup','pointerdown','pointerup','wheel','click'].forEach(function (type) {
            canvas.addEventListener(type,function (e) {
                if (!visible || game) return;
                e.stopPropagation(); e.preventDefault();
                if (edit) return;
                try {
                    if (page && type === 'wheel') move(e.deltaY > 0 ? 1 : -1);
                    if (type === 'click') {
                        var rect = canvas.getBoundingClientRect(), x = (e.clientX-rect.left)*348/rect.width;
                        var y = (e.clientY-rect.top)*420/rect.height;
                        if (y >= 6 && y < 50 && x >= 6 && x < 342) tool(Math.floor((x-6)/56));
                        else if (page && y >= 104 && y < 104+count*32) {
                            var i = Math.floor((y-104+Math.round(scroll))/32), list = rows();
                            if (list[i]) { row = i; act(list[i],1); }
                        }
                    }
                } catch (err) { log(err.message); notice(t('unavailable')); }
                paint();
            },false);
        });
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
        window.addEventListener('blur', function () { stop(); down = {}; held = false; refresh(); });
        log(spec);
    }
    window.addEventListener('load', install, {once:true});
})
