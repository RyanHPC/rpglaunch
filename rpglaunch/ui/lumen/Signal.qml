import QtQuick

// Low-resolution, deterministic skyline; no timer or per-frame painting.
Canvas {
    canvasSize: Qt.size(width, height)
    smooth: false
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        const p=getContext('2d')
        p.reset();p.scale(width/720,height/420)
        const sky=p.createLinearGradient(0,0,0,360)
        sky.addColorStop(0,'#14142e');sky.addColorStop(.57,'#8461bf')
        sky.addColorStop(.79,'#ed99a8');sky.addColorStop(1,'#29203b')
        p.fillStyle=sky;p.fillRect(0,0,720,420)
        let seed=329
        function rand(){seed=(seed*16807)%2147483647;return seed/2147483647}
        function box(x,y,w,h,c){p.fillStyle=c;p.fillRect(Math.floor(x),Math.floor(y),w,h)}
        for(let i=0;i<1650;i++)box(rand()*720,rand()*320,1,1,'#32ffffff')
        for(let k=0;k<3;k++)for(let x=0;x<720;x+=23){
            let y=218+35*k+Math.floor(rand()*69)
            box(x,y,24,220,['#61426b','#372849','#15132a'][k]);box(x+10,y-14,1,15,'#392541')
            for(let j=0;j<12;j++)if(rand()>.4)box(x+3+j%4*5,y+5+Math.floor(j/4)*8,2,3,rand()>.5?'#ed889d':'#988cc9')
        }
        const ink='#100f20'
        function pole(x,y,s){
            box(x-5*s,y,10*s,420,ink)
            for(let i=0;i<3;i++){
                let a=y+(16+i*26)*s
                box(x-36*s,a,72*s,4*s,ink)
                for(let j=-3;j<=3;j+=2)box(x+j*10*s,a-6*s,3*s,8*s,ink)
            }
            box(x-22*s,y+80*s,16*s,38*s,ink);box(x+6*s,y+73*s,14*s,29*s,ink)
            box(x-2,y-3,4,4,'#ff506a')
        }
        pole(566,40,1);pole(318,165,.48)
        p.strokeStyle=ink
        for(let i=0;i<13;i++){
            let x=536+(i%4)*20,y=51+Math.floor(i/4)*26
            p.lineWidth=i%4===0?3:1;p.beginPath();p.moveTo(-5,i*9)
            p.quadraticCurveTo(130,230+i*6,318,170+i*3)
            p.quadraticCurveTo(420,167+i*7,x,y)
            p.quadraticCurveTo(649,105+i*10,735,i*15-75);p.stroke()
        }
    }
}
