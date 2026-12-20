const assert = require('assert'), fs = require('fs'), vm = require('vm');
const h = {}, paint = [], rgb = s => s.slice(1).match(/../g).map(v=>parseInt(v,16));
const ctx = {
    save(){}, beginPath(){}, rect(){}, clip(){}, restore(){},
    clearRect(){ paint.length = 0; },
    fillRect(x,y,w,height){paint.push(['b',x,y,w,height,rgb(this.fillStyle)]);},
    fillText(msg,x,y,w){paint.push(['t',x,y,w,msg,rgb(this.fillStyle)]);}
};
const canvas = {style:{}, getContext(){return ctx;},addEventListener(k,f){h[k]=f;}};
const document = {createElement(){return canvas;},body:{appendChild(){}}};
let gold = 1250, item, amount = 0, value = 2;
const hero = {name(){return '勇者';},level:12,changeLevel(v){this.level=v;}};
const window = {Input:{},addEventListener(k,f){h[k]=f;},innerHeight:416,requestAnimationFrame(f){f();},
    SceneManager:{updateScene(){}}, $gameParty:{members(){return [hero];},gold(){return gold;},gainGold(n){gold+=n;},
        numItems(){return amount;}, gainItem(obj,n){item=obj;amount+=n;}},
    $dataItems:Array.from({length:81},(_,id)=>({id,name:'Potion '+id})),
    $dataSystem:{variables:[null,'Count']},$gameVariables:{value(){return value;},setValue(i,n){value=n;}}};
const script = fs.readFileSync(require.resolve('../rpglaunch/speed.js'),'utf8');
vm.runInNewContext(script+"('v1:F7:F8:4x:1:F6:F10:0:toolbar:2:0:pt-BR')",{window,document,process,setTimeout(){},clearTimeout(){}});
h.load();
function tap(...keys){for(const key of keys) for(const type of ['keydown','keyup'])
    h[type]({key,type,preventDefault(){},stopImmediatePropagation(){}});}
assert.equal(canvas.style.display,'none');
tap('F10');
if (process.env.CAPTURE) console.log(JSON.stringify(paint));
assert(paint.some(a=>a[4]==='Grupo'));
tap('ArrowDown','ArrowLeft','s','ArrowRight');assert.equal(hero.level,21);
tap('ArrowDown','d','1','2','3','4','Enter','ArrowRight');assert.equal(gold,2484);
tap('ArrowDown','Enter','Enter','End');
h.wheel({deltaY:-1,preventDefault(){},stopPropagation(){}});tap('Enter');assert.equal(item.id,79);
tap('f',...'potion 62','Enter','Enter');assert.equal(item.id,62);assert.equal(amount,20);
tap('F10','Home','ArrowDown','ArrowDown','ArrowDown','ArrowDown','ArrowDown','Enter','ArrowDown','Enter','ArrowLeft');
assert.equal(value,-8);
