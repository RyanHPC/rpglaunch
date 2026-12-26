// Appended v1 contract, no game assets or DOM skins. ES5 syntax for MV.
(function (spec) {
    'use strict';
    var p = spec.split(':'), locked = 1, held = false, rate = 1, down = {}, failed = false;
    var toggle = p[5] || 'F6', wand = p[6] || 'F10', visible = false;
    var mode = p[4] === '1' ? p[8] || 'toolbar' : 'off';
    var floating = p[10] === '1', game = floating;
    var page, row = 0, toolIndex = 0, bar, shade, toastBox, generic, toastTimer, toast;
    var autoMode = p[12] || 'double', delay = Number(p[13] || 100), keep = p[14] === '1';
    var parent, saved, amount, cap, item, message, digits, focusKey, repeat, auto, last, at, started;
    var win, owner, token, fallback, opacity = 0.78, list = [];
    var pages = ['level','gold','items','weapons','armors'];
    var main = ['Level Up','Gain Gold','Get Items','Get Weapons','Get Armors','Cancel'];
    var levels = ['1 Level','5 Level','10 Level','100 Level','Level Down','Custom','Cancel'];
    var gold = ['100 G','1K G','10K G','100K G','1M G','Custom','Cancel'];
    var paths = [
        'M4 4L20 20M4 20L20 4',
        'M21 10A9 9 0 1 0 20 16M14 15H21V22',
        'M2 9H6L11 5V19L6 15H2ZM15 8Q19 12 15 16M19 4Q26 12 19 20',
        'M2 6H22V18H2ZM6 10h.1M10 10h.1M14 10h.1M18 10h.1M6 14h.1M10 14h8',
        'M2 4L10 12L2 20ZM13 4L21 12L13 20Z',
        'M2 18L17 3L21 7L6 22ZM13 7L17 11M6 2V8M3 5H9M19 14V20M16 17H22',
        'M10 2H14L15 5L18 6L21 5L23 9L20 12L23 15L21 19L18 18L15 19L14 22H10L9 19L6 18L3 19L1 15L4 12L1 9L3 5L6 6L9 5ZM15.5 12A3.5 3.5 0 1 0 8.5 12A3.5 3.5 0 1 0 15.5 12'
    ];
    function log(msg) {
        try { process.stderr.write('[rpgrimoire-speed] ' + msg + '\n'); }
        catch (_) { console.warn('[rpgrimoire-speed]', msg); }
    }
    function refresh() {
        var old = rate;
        rate = failed ? 1 : held ? parseInt(p[3],10) : locked;
        if (rate === old) return;
        log(rate+'x');
        if (mode !== 'off') {
            toast = true; clearTimeout(toastTimer);
            toastTimer = setTimeout(function () { toast = false; paint(); },1000*Number(p[9] || 2));
        }
        paint();
    }
    function cycle() { locked = locked % 4 + 1; refresh(); }
    function stop() {
        clearTimeout(repeat); auto = false; focusKey = null;
    }
    function go(next, index) {
        stop(); last = null; page = next; row = index || 0; digits = ''; token = null;
        if (page) game = false;
        var data = {items:window.$dataItems,weapons:window.$dataWeapons,armors:window.$dataArmors}[page];
        list = data ? data.filter(function (v) { return v && v.name; }) : ({
            main:main, level:levels, gold:gold, quit:[p[11]==='pt-BR'?'Sair do jogo?':'Quit game?', 'Cancel'],
            help:[toggle+' Toolbar',wand+' Menu',p[1]+' Speed',p[2]+' Turbo','Insert / Delete','Cancel'],
            volume:['Volume + ('+level()+'%)','Volume -','Cancel'],
            settings:['Speed '+locked+'x','Volume '+level()+'%', 'Opacity '+Math.round(opacity*100)+'%',
                'Scroll '+autoMode, 'Delay '+delay+' ms','Keep '+keep,'Switches','Variables','Cancel']
        }[page] || []);
        if (page==='switches' || page==='variables') {
            var values = page==='switches' ? window.$gameSwitches : window.$gameVariables;
            if (values && window.$dataSystem) list = window.$dataSystem[page].slice(1).map(function(s,i){return (i+1)+' '+s+'  '+values.value(i+1);});
            if (!list.length) list=['Cancel'];
        }
        if (!list.length && pages.indexOf(page)>=2) list = ['Cancel'];
    }
    function show(on, panel) {
        visible = on; game = floating; go(panel); toolIndex = panel ? 5 : 0;
    }
    function back() {
        if (page === 'message') return confirm();
        if (page==='switches'||page==='variables') return go('settings',page==='switches'?6:7);
        if (page === 'number' || page === 'custom') return go(parent,saved);
        if (pages.indexOf(page) >= 0) return go('main',pages.indexOf(page));
        show(!!page);
    }
    function tool(i) {
        toolIndex = i;
        if (i === 0) go('quit',1);
        if (i === 1) window.location.reload();
        if (i === 2) go('volume');
        if (i === 3) go('help');
        if (i === 4) cycle();
        if (i === 5) go('main');
        if (i === 6) go('settings');
    }
    // The player's own volume options are the starting point: each channel
    // moves by the same step, so "Volume -" can never make the game louder.
    function level() {
        var m = window.AudioManager;
        if (!m) return 100;
        return Math.max.apply(null,['bgmVolume','bgsVolume','meVolume','seVolume'].map(function(k){
            return typeof m[k]==='number' ? m[k] : 100;
        }));
    }
    function sound(delta) {
        var m = window.AudioManager;
        if (!m) return log('volume unavailable');
        ['bgmVolume','bgsVolume','meVolume','seVolume'].forEach(function(k){
            m[k]=Math.max(0,Math.min((typeof m[k]==='number' ? m[k] : 100)+delta,100));
        });
    }
    // A variable can hold text. Number('abc')+1 is NaN, which saves as null.
    function bump(id, delta) {
        var value = window.$gameVariables.value(id);
        if (typeof value === 'number' && isFinite(value)) window.$gameVariables.setValue(id, value + delta);
        else log('variable '+id+' is not a number; left unchanged');
    }
    function confirm() {
        var party = window.$gameParty, n, a, before;
        if (list[row] === 'Cancel') return back();
        switch (page) {
        case 'quit': return window.close();
        case 'help': return back();
        case 'volume': sound(row ? -10 : 10); return go(page,row);
        case 'settings':
            if (row === 0) cycle();
            if (row === 1) sound(level()>=100 ? -100 : 10);
            if (row === 2) opacity = opacity >= 0.95 ? 0.45 : opacity+0.1;
            if (row === 3) autoMode = {double:'single',single:'off',off:'double'}[autoMode];
            if (row === 4) delay = delay>=200 ? 50 : delay+50;
            if (row === 5) keep = !keep;
            if (row === 6) return go('switches');
            if (row === 7) return go('variables');
            return go(page,row);
        case 'switches':
            window.$gameSwitches.setValue(row+1,!window.$gameSwitches.value(row+1));return go(page,row);
        case 'variables':
            bump(row+1,1);return go(page,row);
        case 'main': return go(pages[row]);
        case 'message': return keep ? go(parent,saved) : show(false);
        case 'items': case 'weapons': case 'armors':
            item = list[row]; amount = 1;
            cap = party.maxItems(item)-party.numItems(item);
            if (cap<1) return;
            parent = page; saved = row; return go('number');
        case 'level': case 'gold':
            parent = page; saved = row;
            if (row === 5) return go('custom');
            n = (page === 'level' ? [1,5,10,100,-1] : [100,1000,10000,100000,1000000])[row]; break;
        case 'custom': n = Number(digits); if (!n) return; break;
        case 'number': n = amount; break;
        default: return;
        }
        if (parent === 'level') {
            a = party.members()[0]; if (!a) return;
            a.changeLevel(Math.max(1,a.level+n),false);
            message = (a.name() || 'Player')+' is Level '+a.level+' now.';
        } else if (parent === 'gold') {
            before = party.gold(); party.gainGold(n); message = (party.gold()-before)+' G obtained';
        } else {
            before = party.numItems(item); party.gainItem(item,n);
            message = item.name+' x'+(party.numItems(item)-before)+' obtained';
        }
        go('message');
    }
    function step(k,tap) {
        var delta, old = row, count = list.length;
        if (page === 'number') {
            delta = {ArrowRight:1,ArrowLeft:-1,ArrowUp:10,ArrowDown:-10}[k] || 0;
            old = amount; amount = Math.max(1,Math.min(cap,amount+delta)); return old!==amount;
        }
        delta = {Home:-count,End:count,PageUp:-10,PageDown:10,ArrowUp:-1,ArrowDown:1}[k];
        if (!count || !delta) return false;
        row = tap && Math.abs(delta)===1 ? (row+delta+count)%count : Math.max(0,Math.min(count-1,row+delta));
        return old!==row;
    }
    function navigate(k) {
        stop();
        if (k==='Escape'||k==='x') return back();
        if (k==='Enter'||k==='z') return page ? confirm() : tool(toolIndex);
        if (!page) {
            toolIndex = (toolIndex+7+(k==='ArrowLeft'?-1:k==='ArrowRight'?1:0))%7; return;
        }
        if (page==='variables' && list[row]!=='Cancel' && (k==='ArrowLeft'||k==='ArrowRight')) {
            bump(row+1,k==='ArrowLeft'?-1:1);return go(page,row);
        }
        if (page==='custom') {
            if (/^\d$/.test(k) && digits.length<7) digits+=k;
            if (k==='Backspace') digits=digits.slice(0,-1);
            return;
        }
        started = Date.now();
        auto = page!=='number' && /^Arrow(Up|Down)$/.test(k) && (autoMode==='single'||(autoMode==='double'&&last===k&&started-at<260));
        last = k; at = started;
        if (!step(k,!auto) || !/^Arrow/.test(k)) return stop();
        focusKey = k;
        repeat = setTimeout(function again(){
            if (!step(k,false)) return stop();
            paint(); repeat = setTimeout(again,auto?delay:Math.max(35,160/(1+(Date.now()-started)/650)));
        },auto?delay:320);
    }
    function removeWindow() {
        if (win && owner) {
            owner.removeChild(win);
            if (win.destroy) win.destroy({children:true,texture:false,baseTexture:false});
        }
        win = owner = token = null;
    }
    function nativeWindow() {
        var g = window.Graphics, scene = window.SceneManager._scene;
        if (!scene || !g) return false;
        var mz = window.Utils && window.Utils.RPGMAKER_NAME==='MZ';
        var width = g.boxWidth, height = g.boxHeight, w = Math.round(width*0.47), h = Math.floor(height/3);
        var offset = (page==='switches'||page==='variables') ? Math.floor(row/10)*10 : 0;
        var key = page+digits+':'+offset;
        if (token!==key || owner!==scene) {
            removeWindow();
            var labels = page==='custom' ? [digits+'|'] : list.slice(offset,offset+10);
            var rect = function(x,y,w,h){return new window.Rectangle(x,y,w,h);};
            if (page==='number') {
                var Shop = window.Window_ShopNumber;
                function NumberWindow(){this.initialize.apply(this,arguments);}
                NumberWindow.prototype = Object.create(Shop.prototype);
                NumberWindow.prototype.windowWidth = function(){return w;};
                win = mz ? new NumberWindow(rect(0,height-h,w,h)) : new NumberWindow(0,height-h,h);
                win.setup(item,cap,0);
                if (win.setCurrencyUnit) win.setCurrencyUnit(window.TextManager.currencyUnit);
            } else if (page==='message') {
                var Message = window.Window_Message;
                win = mz ? new Message(rect(0,height-h,width,h)) : new Message();
                win.y = height-win.height; win.openness = 255;
                // Keep the game's pending events intact; use a private message queue.
                var queue = new window.Game_Message(); queue.add(message);
                win.drawTextEx(queue.allText(),0,0,width-48);
            } else if (typeof list[0]==='object') {
                var Items = window.Window_ItemList;
                win = mz ? new Items(rect(0,0,w,2*h)) : new Items(0,0,w,2*h);
                win.makeItemList = function(){this._data=list;};
                win.maxCols = function(){return 1;};
                win.isEnabled = function(){return true;};
                win.refresh();
            } else {
                var Command = window.Window_Command;
                function Menu(){this.initialize.apply(this,arguments);}
                Menu.prototype = Object.create(Command.prototype);
                w = Math.min(width,Math.max(Math.floor(width/4),Math.max.apply(null,labels.map(function(s){return s.length;}))*14+42));
                Menu.prototype.windowWidth = function(){return w;};
                Menu.prototype.makeCommandList = function(){var self=this;labels.forEach(function(s){self.addCommand(s,'rpgrimoire');});};
                win = mz ? new Menu(rect(0,0,w,scene.calcWindowHeight(labels.length,true))) : new Menu(0,0);
            }
            scene.addChild(win); owner = scene; token = key;
        }
        if (page==='number') { win._number=amount; win.refresh(); }
        else if (page!=='message') {
            if (win.forceSelect) win.forceSelect(row-offset); else win.select(row-offset);
            if (win.updateArrows) win.updateArrows();
        }
        return true;
    }
    function paint() {
        if (!bar) return;
        var g = window.Graphics, base = g && g._canvas, bounds = base && base.getBoundingClientRect();
        var width = bounds ? bounds.width : window.innerWidth, height = bounds ? bounds.height : window.innerHeight;
        var left = bounds ? bounds.left : 0, top = bounds ? bounds.top : 0;
        var size = width*0.06;
        bar.style.display = visible?'flex':'none';
        bar.style.left = left+width/2+'px'; bar.style.top = top+(page?0:height*0.11)+'px';
        Array.prototype.forEach.call(bar.children,function(button,i){
            button.style.cssText = 'box-sizing:border-box;padding:0.5%;display:grid;place-items:center;border:none;border-radius:8%;margin:0 '+width*0.009+'px;width:'+size+'px;height:'+size+'px;background:rgba(39,39,44,'+opacity+');color:'+(i===4&&rate>1&&(mode==='toolbar'||mode==='both')?'#15f047':'white')+';cursor:pointer;outline:'+(!page&&!game&&toolIndex===i?'1px solid white':'none');
        });
        toastBox.textContent = toast && !(mode==='toolbar' && visible) ? rate+'x' : '';
        generic.style.display='none'; shade.style.display='none';
        if (!page || !visible) { if (shade._layer) shade._layer.visible=false; removeWindow(); return; }
        // Put the shade behind native windows, never over the text.
        var scene = window.SceneManager._scene;
        if (shade._layer) { shade._layer.visible=false; }
        try {
            if (scene && window.PIXI && page!=='message') {
                if (!shade._layer || shade._layer.parent!==scene) {
                    shade._layer = new window.PIXI.Graphics();
                    shade._layer.beginFill(0,0.5); shade._layer.drawRect(0,0,g.width,g.height); shade._layer.endFill();
                    scene.addChild(shade._layer);
                }
                shade._layer.visible=true;
            }
            if (nativeWindow()) return;
        } catch (e) { log('generic: '+e.message); removeWindow(); }
        if (!fallback) log('generic window'); fallback=true;
        if (!shade._layer && page!=='message') shade.style.display='block';
        var lower = page==='message'||page==='number';
        generic.style.cssText = 'position:fixed;z-index:2147483645;color:white;background:#12182b;border:3px double white;font: '+Math.floor(width/35)+'px/1.35 monospace;padding:8px;box-sizing:border-box;left:'+left+'px;top:'+(lower?top+height*0.68:top)+'px;width:'+width*(page==='message'?1:0.47)+'px;';
        if (page==='main'||page==='level'||page==='gold') {
            generic.style.width=width*0.25+'px';
            generic.style.fontSize=width/39+'px';
        }
        generic.textContent='';
        // Read only already-loaded assets. The top-right quadrant is the frame.
        var skin;
        try { skin = window.ImageManager && window.ImageManager.loadSystem('Window'); }
        catch (err) { log('skin: '+err.message); }
        if (skin && skin.isReady() && skin.width === 192) {
            var url = 'url("img/system/Window.png")';
            generic.style.imageRendering='pixelated';
            generic.style.fontFamily=mzFont();
            generic.style.border='none';
            generic.style.padding='16px';
            var slice = function(parent,x,y,size,pad){
                var step=size-2*pad;
                for(var j=0;j<3;j++)for(var i=0;i<3;i++){
                    if(size===96 && i===1 && j===1)continue;
                    var tile=document.createElement('div');
                    var a=i===1?step:pad,b=j===1?step:pad;
                    tile.style.cssText='position:absolute;pointer-events:none;'+(i===2?'right:0':'left:'+i*pad+'px')+';'+(j===2?'bottom:0':'top:'+j*pad+'px')+';width:'+(i===1?'calc(100% - '+2*pad+'px)':pad+'px')+';height:'+(j===1?'calc(100% - '+2*pad+'px)':pad+'px');
                    tile.style.backgroundImage=url;
                    tile.style.backgroundSize=(19200/a)+'% '+(19200/b)+'%';
                    tile.style.backgroundPosition=(100*(x+[0,pad,pad+step][i])/(192-a))+'% '+(100*(y+[0,pad,pad+step][j])/(192-b))+'%';
                    parent.appendChild(tile);
                }
            };
            slice(generic,96,0,96,16);
        }
        function mzFont(){return window.$gameSystem && window.$gameSystem.mainFontFace ? window.$gameSystem.mainFontFace() : 'GameFont, monospace';}
        var rows = page==='message'?[message]:page==='number'?[item.name+' × '+amount,'0 G']:page==='custom'?[digits+'|']:list;
        var first = Math.max(row-9,0);
        rows.slice(first,first+10).forEach(function(v,i){
            var line=document.createElement('div');
            line.textContent = typeof v==='string'?v:v.name+'  '+window.$gameParty.numItems(v);
            if (!lower && i+first===row) {
                line.style.position='relative';
                if (typeof slice==='function') slice(line,96,96,48,4);
                else line.style.background='#485671';
            }
            generic.appendChild(line);
        });
    }
    function mount() {
        function element(css){var el=document.createElement('div');el.style.cssText=css;document.body.appendChild(el);return el;}
        bar=element('position:fixed;z-index:2147483647;transform:translateX(-50%);');
        toastBox=element('position:fixed;bottom:5%;left:50%;color:white;font:bold 20px sans-serif;text-shadow:0 1px 3px black;pointer-events:none;z-index:2147483646');
        shade=element('position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:2147483644');
        generic=element('');
        paths.forEach(function(path,i){
            var b=document.createElement('button'); b.tabIndex=-1;
            b.title=['Close','Reset','Volume','Shortcuts','Speed','Cheats','Settings'][i];
            b.innerHTML='<svg width="82%" height="82%" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><path d="'+path+'"/></svg>';
            b.onclick=function(){tool(i);paint();};bar.appendChild(b);
        });
        window.addEventListener('resize',paint);
        window.addEventListener('wheel',function(e){if(page){e.preventDefault();stop();step(e.deltaY>0?'ArrowDown':'ArrowUp',false);paint();}},{passive:false});
        paint();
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
        if (!active) { if (focusKey === k && !auto) stop(); return; }
        try {
            if (auto) {stop();return;}
            if (k === p[1]) cycle();
            else if (k === toggle) show(!visible);
            else if (k === wand) show(true,'main');
            else if (k === 'Insert' && !page) { floating = !floating; game = floating; stop(); }
            else if (k === 'Delete' && !page) { if (floating) game = !game; stop(); }
            else if (!game) navigate(k.length === 1 ? k.toLowerCase() : k);
        } catch (err) { log(err.message); show(false); }
        paint();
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
            for (var i=1; i<rate && scene && this._scene === scene; i++) {
                try {
                    if (!(this._sceneStarted || (typeof scene.isStarted === 'function' && scene.isStarted())) || this._nextScene || typeof this.updateInputData !== 'function') break;
                    this.updateInputData();
                    original.apply(this, arguments);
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
