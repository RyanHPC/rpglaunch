const fs=require('fs'),vm=require('vm'),assert=require('assert');
const script=fs.readFileSync(require.resolve('../src/rpgrimoire/speed.js'),'utf8');
for(const version of ['MV','MZ']) {
    const h={}, nodes=[], calls=[];
    let flag=false, val=8;
    let active, count=0, gold=0, amount=0;
    function el(){return {children:[],style:{},appendChild(n){this.children.push(n)}};}
    const document={createElement:el,body:el()};
    class Base {
        constructor(...args){this.initialize(...args);}
        initialize(...args){
            this.height=120;
            if(version==='MZ') assert(args[0] instanceof Rectangle);
            else assert(!(args[0] instanceof Rectangle));
            if(this.makeCommandList) {this.rows=[];this.makeCommandList();}
        }
        select(i){this.index=i;}
        refresh(){if(this.makeItemList)this.makeItemList();}
    }
    class Rectangle{}
    const hero={level:1,name(){return 'Player'},changeLevel(n){this.level=n}};
    const window={$gameSwitches:{value(){return flag},setValue(i,x){flag=x}},$gameVariables:{value(){return val},setValue(i,x){val=x}},$dataSystem:{switches:[null,'Door'],variables:[null,'Count']},Input:{},Utils:{RPGMAKER_NAME:version},Rectangle,Graphics:{boxWidth:816,boxHeight:624},
        innerWidth:816,innerHeight:624, addEventListener(k,f){h[k]=f;},
        SceneManager:{updateScene(){count++;},_scene:{addChild(w){active=w;},removeChild(){active=null;},calcWindowHeight(n){return n*36+24;}}},
        Window_Command:class extends Base {addCommand(s){this.rows.push(s);}},Window_ItemList:class extends Base {},
        Window_ShopNumber:class extends Base {setup(i,c,p){this.item=i;this.cap=c;}},
        Window_Message:class extends Base {drawTextEx(text){this.text=text;}},Game_Message:class {add(s){this.s=s;} allText(){return this.s;}},
        $gameParty:{members(){return [hero]},gainGold(n){gold+=n},gold(){return gold},maxItems(){return 17},numItems(){return amount},gainItem(i,n){amount+=n}},
        $dataItems:Array.from({length:80},(_,i)=>({name:'Potion '+(i+1)}))};
    vm.runInNewContext(script+"('v1:F7:F8:4x:1')",{window,document,process,setTimeout(){},clearTimeout(){}});
    h.load();
    function tap(...keys){for(const key of keys) for(const type of ['keydown','keyup']) h[type]({key,type,preventDefault(){},stopImmediatePropagation(){}});}
    assert.equal(document.body.children[0].style.display,'none');
    tap('F10'); window.SceneManager.updateScene();assert.equal(count,0);
    assert.equal(active.rows.join(','),'Level Up,Gain Gold,Get Items,Get Weapons,Get Armors,Cancel');
    if(process.env.CAPTURE && version==='MV')console.log(JSON.stringify(active.rows));
    tap('Enter','Enter'); assert.equal(active.text,'Player is Level 2 now.');
    tap('Enter','F10','ArrowDown','Enter','ArrowDown','Enter'); assert.equal(gold,1000);
    tap('Enter','F10','ArrowDown','Enter','Escape','ArrowDown','Enter','End');assert.equal(active.index,79);
    tap('Enter','ArrowUp','ArrowRight','ArrowLeft');assert.equal(active._number,11);
    tap('ArrowDown','ArrowDown');assert.equal(active._number,1);
    tap('ArrowUp','ArrowUp','Enter');assert.equal(active.text,'Potion 80 x17 obtained');
    tap('Enter');window.SceneManager.updateScene();assert.equal(count,1);
    tap('F6','ArrowLeft','Enter','End','ArrowUp','Enter','ArrowLeft');assert.equal(val,7);
    tap('Escape','ArrowUp','Enter','Enter');assert(flag);
}
