/* A river crossing. Original, schematic pen-and-ink landscape, not geographic data. */
(() => {
  'use strict';
  const canvas = document.getElementById('relief');
  if (!canvas || !canvas.getContext('2d')) return;
  const W = 900, H = 612;
  const ink = '#103d43', dark = '#0b3439', paper = '#f6f5ef', red = '#dc492f';
  const {sin, cos, abs, min, max, PI} = Math;
  const mix = (a,b,t) => a+(b-a)*t;
  function shore(points) {
    return y => {
      let i=1;
      while(i<points.length-3 && y>points[i+1][0]) i++;
      const a=points[i-1],b=points[i],c=points[i+1],d=points[i+2];
      const h=c[0]-b[0], t=(y-b[0])/h, u=1-t;
      return b[1]*u*u*(1+2*t) + c[1]*t*t*(1+2*u)
        + t*u*h*(u*(c[1]-a[1])/(c[0]-a[0])-t*(d[1]-b[1])/(d[0]-b[0]));
    };
  }
  const banks = [
    shore([[109,501],[140,537],[165,606],[182,538],[203,367],[257,174],[304,155],[384,230],[450,242],[516,194],[633,50],[751,-90]]),
    shore([[109,408],[140,577],[162,744],[185,699],[215,477],[258,405],[315,523],[405,739],[463,787],[528,803],[633,777],[751,740]])
  ];
  const rough = (x,k=0) => sin(.101*x+k)+.47*sin(.28*x+k*3)+.21*cos(.73*x+k)+.13*sin(1.1*x+1.9*k);
  const shoreX=(j,y)=>banks[j](y)+rough(y,j)*min(3,y*.004);
  const ground=x=>577-.418*x, floor=x=>474-.317*x, scale=x=>1.15-.00095*x;
  const spans=[111,208,382,529,649,747,807];
  function etch(c) {
    let seed=90347;
    const random=()=>(seed=(1664525*seed+1013904223)>>>0)/4294967296;
    const R=(a,b)=>mix(a,b,random());
    function path(p,fill,color,width=.6) {
      c.beginPath(); c.moveTo(p[0],p[1]);
      for(let i=2;i<p.length;i+=2) c.lineTo(p[i],p[i+1]);
      if(fill){c.closePath();c.fillStyle=fill;c.fill();}
      if(color){c.strokeStyle=color;c.lineWidth=width;c.stroke();}
    }
    const line=(x,y,u,v,col=ink,w=.6)=>path([x,y,u,v],null,col,w);
    function disc(x,y,r,fill,col,w=.6) {
      c.beginPath();c.arc(x,y,r,0,2*PI);
      if(fill){c.fillStyle=fill;c.fill();}
      if(col){c.strokeStyle=col;c.lineWidth=w;c.stroke();}
    }
    function box(x,y,w,h,fill) {c.fillStyle=fill;c.fillRect(x,y,w,h);}
    function sky() {
      box(0,0,W,H,paper);
      const x=646,y=98;
      // Concentric drafting circles above the floodplain
      for(const r of [45,51,82,129,209])disc(x,y,r,null,'#46777950',.52);
      for(let i=0;i<60;i++) {
        const a=i*PI/30,r=i%5?78:73;
        line(x+r*cos(a),y+r*sin(a),x+82*cos(a),y+82*sin(a),'#43686480',i%5?.4:.9);
      }
      disc(x,y,34,red);
      for(let i=0;i<72;i++) {
        const u=R(-40,950),v=R(25,150);
        for(let j=0;j<5;j++){
          const a=u+R(-50,20), b=v+R(-4,4);
          line(a,b,a+R(12,86),b,'#3f767826',R(.35,.8));
        }
      }
      for(let j=0;j<5;j++) {
        const a=R(595,644), b=R(110,133);
        line(a,b,a+R(61,138),b,paper,R(.4,1.3));
      }
      // Disappearing ridge lines. Each pass buries the lower edge of the previous one.
      for(let j=0;j<4;j++) {
        const rim=x=>70+j*25+sin(x*.018+j*1.6)*7+15*sin(x*.006+j*.4-1)
          + 32*sin(x*.003+j*.3-.4)+rough(x*.44,j)*3.1+rough(x,j)*1.5+rough(x*4,j)*.56;
        const p=[-2,230];
        for(let x=-2;x<W+3;x+=1)p.push(x,rim(x));
        p.push(W+2,230);
        path(p,['#e2e8e4','#d2dfd9','#bed2c9','#94b3aa'][j],'#3e726f7c',.68);
        c.save();c.clip();
        for (let k=0;k<40;k++){
          const pts=[];
          for(let x=-8;x<W+10;x+=4)pts.push(x,rim(x+k*2)+k*1.67+sin(x*.03+k*.23)*2);
          path(pts,null,'#3a666633',.61);
        }
        for(let x=-2;x<920;x+=R(.8,2.4)) {
          const y=rim(x)+R(0,3);
          line(x,y,x+R(-15,20),y+R(4,17),'#2d615c42',.58);
        }
        c.restore();
      }
    }
    function water() {
      const area=[];
      for(let y=147;y<=H+10;y++)area.push(shoreX(0,y),y);
      for(let y=H+10;y>=147;y--)area.push(shoreX(1,y),y);
      const wash=c.createLinearGradient(0,142,0,H);
      wash.addColorStop(0,'#eef2ea');wash.addColorStop(.51,'#abd4cc');wash.addColorStop(1,'#67aaa6');
      path(area,wash,ink,.68);
      c.save();c.clip();
      // Reflections of the banks and bridge.
      for(const j of [0,1]) {
        for(let k=0;k<25;k++) {
          const p=[];
          for(let y=138;y<H+10;y+=2) p.push(shoreX(j,y)+(j?-1:1)*(.9+.002*y)*k+rough(y+k,4)*2+R(-4,4),y);
          path(p,null,'#164f5140',1.25);
        }
      }
      for (let y=148;y<H;y+=R(.8,2.1)){
        const a=shoreX(0,y),b=shoreX(1,y);
        for(let x=a-R(3,25);x<=b;x+=R(11,45)){
          const d=abs(x-586-sin(y*.018)*38);
          const light=d<R(16,190) || random()>.76;
          const yy=y+R(-.7,.7);
          line(x,yy,x+R(6,76),yy+R(-.5,.5),light?'#f3f5e9ba':'#0e555861',R(.35,1.25));
        }
      }
      // Shoreline cutting through the current.
      for (let j=0;j<2;j++) for(let i=0;i<6;i++) {
        const p=[];
        for (let y=153;y<H+5;y++)p.push(shoreX(j,y)+(j?-1:1)*(i*i*.93+1.8)+rough(y*2,i)*1.5,y);
        path(p,null,i%2?'#f3f4e3bf':'#24585a9a',i<3?1.1:.7);
      }
      for(let x=149;x<783;x+=.92) {
        const s=scale(x),y=ground(x);
        line(x,y,x-30*s+R(-12,10),y+31*s,'#073c4455',R(.8,2));
        if(random()>.24)line(x,y+72*s,x+R(-9,9),y+72*s+R(1,11),'#19464b63',R(.6,2.2));
      }
      for(const x of spans){
        const s=scale(x);
        for(let v=1;v<116*s;v+=R(.6,2.2)){
          const y=ground(x)+v;
          line(x-23*s+R(-8,9),y,x+19*s+R(-8,8),y,'#15484d79',R(.6,1.6));
          if(v<57*s)line(x+v*1.7,y,x+v*1.7+R(5,27),y,'#ffffefd9',1);
        }
      }
      c.restore();
    }
    function land(j) {
      const edge=j?W+5:-5;
      const p=[edge,H+8,edge,147];
      for(let y=147;y<=H+8;y++)p.push(shoreX(j,y),y);
      path(p,'#e1e4d7',ink,.85);
      c.save();c.clip();
      const cut=(x,y)=>{
        const k=min(1,max(0,abs(banks[j](y)-x)*.011))*min(1,(y-142)*.033);
        return y+k*(10*sin(x*.023+y*.017)+17*cos(x*.012-y*.028)+3*sin(x*.064+y*.03)+rough(x*.54,y*.09)*2.1);
      };
      for(let y=148;y<650;y+=2.6){
        const pts=[];
        const edge=banks[j](y)+32*(j?-1:1);
        for(let x=j?edge:-5;x<=(j?907:edge);x+=6)pts.push(x,cut(x,y));
        path(pts,null,(y%59)<29?'#24534f88':'#50726970',R(.35,.97));
      }
      // The strips follow a common furrow as they recede into the distance.
      function row(t,u){
        const y=142+490*t*t, x=mix(442,442+u,t)+53*t*sin(t*8+j);
        const b=cut(x,y);
        return [x,b+(j?1:-1)*t*.11*(x-(j?782:137))];
      }
      for(let v=0;v<11;v++){
        for(let i=0,u=-2100;u<2100;i++) {
          const width=R(48,185);
          const point=(a,b)=>row((v+b)/11,u+a*width);
          u+=width;
          const center=point(.5,.5);
          if((j?center[0] < banks[j](center[1])-150 : center[0] > banks[j](center[1])+150)||center[0]<-100||center[0]>1000)continue;
          const f=[];
          for(let a=0;a<=1.01;a+=.1)f.push(...point(a,0));
          for(let a=1;a>=-.01;a-=.1)f.push(...point(a,1));
          path(f,['#cfddc57d','#95b3a5ab','#f2f1e4ba','#afc6afce','#93aea486'][i%5],'#395d55a8',.5);
          for(let a=0;a<1;a+=3.8/width){
            const pts=[];
            for(let b=0;b<=1.01;b+=.25)pts.push(...point(a,b));
            path(pts,null,i%3?'#1f534f88':'#41685c75',i%3?.55:1);
          }
        }
      }
      c.restore();
    }
    function tree(x,y,h,tall){
      const w=h*(tall?.12:.35);
      line(x,y,x-w*1.6,y+h*.06,'#2b595580',w*.42);
      line(x,y,x,y-h*.69,ink,h*.061);
      const points=[];
      for(let i=0;i<18;i++){
        const a=i/18*PI*2,r=R(.68,1.21);
        points.push(x+cos(a)*r*w,y-h*.61+sin(a)*r*h*.44);
      }
      path(points,h<8?'#557973':ink,'#204b4d',.5);
      if(h>6){
        c.save();c.clip();
        for(let i=0;i<6;i++) {
          const v=x+R(-w*.1,w*.89),b=y-h*R(.25,.97);
          line(v,b,v+w*R(.09,.77),b-h*.24,'#c7dac6',R(.3,.86));
        }
        c.restore();
      }
    }
    function house(x,y,s,spire=false){
      c.save();c.translate(x,y);c.scale(s,s);
      const w=R(8,21),h=R(6,12),d=R(5,9),u=R(2,5);
      path([0,0,-w,-u,-w-11,-u+3.1,-11,3.1],'#0a383956');
      path([0,0,-w,-u,-w,-h-u,0,-h-u],ink,ink);
      path([0,0,d,-d*.38,d,-h-d*.38,0,-h],paper,dark);
      path([0,-h,d,-h-d*.38,d*.5,-h-6],paper,dark);
      path([0,-h,-w,-h-u,-w+d*.5,-h-u-6,d*.5,-h-6],'#658581',ink,.76);
      for(let i=0;i<w;i+=3)line(-i,-h-u*i/w,-i+d*.5,-h-6-u*i/w,paper,.55);
      line(d*.5,-2,d*.5,-5,ink,1.5);
      for(let i=2;i<w;i+=4)line(-i,-5-u*i/w,-i,-3-u*i/w,paper,1.3);
      if(spire){
        path([0,-h,0,-h-17,7,-h-19,7,-h-2],paper,ink,.88);
        path([0,-h,0,-h-17,-5,-h-19,-5,-h-2],ink,ink);
        path([-7,-h-18,1,-h-37,9,-h-19],ink,dark);
        line(1,-h-37,1,-h-40,ink,1);
        line(3.5,-h-14,3.5,-h-9,ink,2);
      }
      c.restore();
    }
    function landscape(){
      // Soft atmospheric recession
      const haze=c.createLinearGradient(0,142,0,320);
      haze.addColorStop(0,'#e1e9e46f');haze.addColorStop(1,'#e1e9e400');
      box(0,141,W,189,haze);
      // Clusters on higher ground
      for(const [x,y,s] of [[145,168,.38],[840,184,.38],[68,218,.61],[673,244,.56],[78,349,.91],[814,362,.79],[882,454,1.1]]) {
        const buildings=[];
        for(let i=0;i<34;i++)buildings.push([x+R(-94,107)*s,y+R(-24,17)*s,s*R(.68,1.36),i===2]);
        buildings.sort((a,b)=>a[1]-b[1]);
        for(const [u,v,z,t] of buildings){
          if((u<400 && u>shoreX(0,v)-12)||(u>=400 && u<shoreX(1,v)+20))continue;
          if(random()<.44&&!t)tree(u,v,19*z,random()>.56);
          else house(u,v,z,t);
        }
      }
      for(let j=0;j<2;j++) {
        const edge=[];
        for(let y=155;y<H+12;y+=R(1.3,4)){
          const x=shoreX(j,y);
          edge.push(x,y);
          if(y<191)continue;
          const z=(y-99)*.048;
          for(let i=0;i<3;i++){
            const t=R(.41,1.39)*z,x1=x+(j?1:-1)*(R(.4,4)+i)*z;
            if(abs(y-floor(x1))<26 || abs(y-ground(x1))<16)continue;
            if(sin(y*.068)+sin(y*.19+j)+R(-.66,.47)<-.5)continue;
            tree(x1,y,t,random()<.31);
          }
        }
        path(edge,null,ink,1.6);
      }
      for(let y=540;y<630;y+=2)for(let i=0;i<3;i++){
        const x=R(-4,121);
        if(x>shoreX(0,y)-5)continue;
        tree(x,y,R(10,32),random()<.24);
      }
    }
    function approaches(){
      function road(x){
        const y=floor(x)+.00085*max(0,111-x)**2+.001*max(0,x-807)**2,s=scale(x);
        return [x,y,s];
      }
      for (const [a,b] of [[-60,112],[805,957]]){
        const vertices=[];
        for(let i=a;i<=b;i++){
          const [x,y,s]=road(i);
          vertices.push(x-17*s,y-9*s);
        }
        for(let i=b;i>=a;i--){
          const [x,y,s]=road(i);
          vertices.push(x+17*s,y+9*s);
          const z=ground(x)-y;
          if(z>0){
            const t=max(0,1-abs(x-(a<0?111:807))*.009);
            const dx=(x+107)%66-33, opening=Math.sqrt(max(0,26**2-dx**2));
            const depth=a<0?min(ground(x)-y-6,43-opening):z*t;
            line(x+17*s,y+8*s,x+17*s,y+9*s+depth,'#24474b',1.7);
            if(i%3===0)line(x+17*s,y+8*s,x+17*s,y+9*s+depth,'#93b7ad',.67);
            if(a<0){
              if(abs(dx)>26)line(x+17*s,y+8*s,x+17*s,y+9*s+z-16,ink,1.56);
              else line(x+17*s,y+8*s+depth,x+17*s-5,y+13*s+depth,ink,1.54);
              line(x+17*s,y+5*s+depth,x+17*s,y+7*s+depth,paper,1.07);
              line(x+17*s,y+13*s,x+17*s,y+14*s,paper,1.07);
            }
          }
        }
        path(vertices,'#eeeeda',ink,1);
        for(let i=a;i<b;i+=8){
          const [x,y,s]=road(i);line(x,y,x+5*s,y-1.6*s,ink,.7*s);
          if((i-a)%16===0)tree(x-21*s,y-13*s,21*s,true);
        }
      }
    }
    function traffic(){
      function boat(x,y,s,heading) {
        c.save();c.translate(x,y);c.scale(heading*s,s);
        // Stern wake in several interrupted ripple bands
        for(let i=0;i<125;i++){
          const a=R(18,114),b=R(-6,6),u=R(.13,.45);
          line(-a,-a*u+b,-a-R(2,15),-a*u+b-R(.1,2.1),'#f7f7e7c9',R(.4,1.51));
        }
        for(let i=0;i<63;i++){
          const a=R(-25,29),b=a*.3+R(3,14);
          line(a,b,a+R(2,17),b,'#0e404177',1.25);
        }
        path([-26,-6,32,8,35,3,33,10,26,13,-25,-2],ink,dark,1.3);
        path([-26,-6,-19,-10,28,2,35,3,26,9],paper,dark,.8);
        path([-14,-5,18,3,24,1,-9,-8],'#6a9590',ink,.87);
        for(let i=-13;i<17;i+=4)line(i,i*.25-2,i+4,i*.25-5,ink,.8);
        path([-24,-6,-24,-13,-18,-16,-7,-13,-7,-6,-13,-3],paper,ink,.8);
        path([-24,-13,-18,-17,-7,-14,-13,-10],ink,dark);
        path([-24,-12,-14,-9,-14,-4,-24,-6],paper,ink);
        for(let i=0;i<3;i++)line(-23+3*i,-10+i,-23+3*i,-8+i,ink,1.8);
        line(-16,-13,-16,-26,ink,1.05);
        line(-16,-24,-22,-25,red,2);
        line(24,7,24,2,ink,.8);
        c.restore();
      }
      boat(548,508,1.16,1);
      boat(294,271,.5,-1);
    }
    function distance(){
      const mist=c.createLinearGradient(0,142,0,410);
      mist.addColorStop(0,'#e1e9e4f0');mist.addColorStop(.15,'#e1e9e47a');
      mist.addColorStop(.4,'#e1e9e426');mist.addColorStop(1,'#e1e9e400');
      box(0,141,W,269,mist);
      for(let x=-5;x<W;x+=1.17){
        const y=147.5+rough(x*.21)*2.6+rough(x)*.94;
        line(x,y,x,150,'#4780797a',1.4);
      }
      for(let i=0;i<244;i++){
        const x=R(-10,900),y=R(141,168);
        line(x,y,x+R(6,87),y,'#fbfff177',R(.25,.82));
      }
    }
    function register(){
      c.save();
      for(let i=0;i<8;i++){
        const x=64+112*i;
        line(x,0,x,H,'#0a3c4226',.55);
        for(let y=42;y<H;y+=106){
          if(y>206) {
            line(x-4,y,x+4,y,'#faf9eec7',1.8);
            line(x,y-4,x,y+4,'#faf9eec7',1.8);
          }
          line(x-4,y,x+4,y,ink,.68);
          line(x,y-4,x,y+4,ink,.68);
        }
      }
      for(let y=42;y<H;y+=106)line(0,y,W,y,'#0a3c4226',.55);
      for (let x=10;x<W;x+=10){
        const h=x%50?3:7;
        line(x,H-h,x,H,'#fefdecaa',.9);
      }
      for(let y=10;y<H;y+=10){
        const w=y%50?3:7;
        line(W-w,y,W,y,y<171?'#0c444688':'#fefdecaa',.9);
      }
      c.restore();
    }
    function bridge(){
      const girder='#315857';
      // Paired cutwaters in running bond, with an ashlar pier on each head.
      for (const x of spans){
        const y=ground(x),s=scale(x),f=floor(x);
        c.save();c.translate(x,y);c.scale(s,s);
        const h=(f-y)/s;
        function block(b,t,w,d){
          path([-w-12,b-7, w-12,b-12,w+14,b+5,10,b+12,-4,b+8,-w-12,b-7],dark,dark,1);
          path([-w-12,b-7,-w-11,t-7,-w+1,t,10,t+9,10,b+12,-4,b+8],ink,dark,1);
          path([10,b+12,10,t+9, w+12,t+4,w+14,b+5],d,dark,1);
          for(let a=t+3;a<b;a+=4.5){
            line(-w-12,a-7,10,a+9,'#a8b8a7',.56);
            line(10,a+9,w+12,a+4,ink,.56);
          }
          path([-w-11,t-7,w-12,t-12,w+12,t+4,10,t+9],paper,dark,1);
        }
        block(0,-11,15,'#99b3a5');
        block(-12,h+18,10,'#d7e3d3');
        block(h+18,h+11,13,paper);
        for(let i=0;i<5;i++)line(-17+i*7,h+14,-17+i*7,h+3,ink,3.8);
        c.restore();
      }
      // The road and lower deck converge towards the far bank.
      function point(x,k=0,v=0) {
        const s=scale(x);
        return [x+17*s*k,floor(x)+(9*k-v)*s];
      }
      function beam(a,b,w=1.5,col=dark) {line(...a,...b,col,w);}
      function rail(a,b,k=0,v=0,t=0,h=0,fill=dark) {
        path([...point(a,k,v),...point(b,k,v),...point(b,t,h),...point(a,t,h)],fill,dark,.72);
      }
      function truss(a,b,k) {
        const num=b-a>105?12:8;
        const height=(b-a>105?52:24);
        const at=i=>mix(a,b,i/num);
        const top=i=>height*(.18+.82*(1-(2*i/num-1)**2));
        const count=i=>scale(at(i));
        const pt=(i,h)=>point(at(i),k,h),T=i=>pt(i,top(i));
        for(let i=0;i<num;i++){
          const s=count(i),v=top(i);
          const main=k>0?dark:girder;
          beam(pt(i,0),pt(i+1,top(i+1)),1.6*s,main);
          beam(pt(i,v),pt(i+1,0),1.7*s,main);
          beam(pt(i,v),pt(i+1,top(i+1)),4*s,main);
          beam(pt(i,v+.7),pt(i+1,top(i+1)+.7),.8*s,paper);
          beam(pt(i,0),pt(i,v),2.9*s,main);
          beam(pt(i+.04,0),pt(i+.04,v),.65*s,paper);
          beam(pt(i,-11),pt(i+1,0),1.7*s,main);
          beam(pt(i,0),pt(i+1,-11),1.7*s,main);
          beam(pt(i,-11),pt(i,0),1.7*s,main);
          if(k<0){
            beam(T(i),point(at(i),1,v),2*s,girder);
            beam(T(i),point(at(i+1),1,top(i+1)),1*s,girder);
            beam(T(i+1),point(at(i),1,v),1*s,girder);
          }
          disc(...T(i),1.9*s,main);
          disc(...T(i),.65*s,paper);
        }
        beam(pt(num,0),T(num),2*count(num));
      }
      const a=spans[0], b=spans.at(-1);
      const intervals=spans.slice(1).map((x,i)=>[spans[i],x]);
      for(const [a,b] of intervals)truss(a,b,-1);
      rail(a,b,-1,0,1,0,'#e1e4d7');
      rail(a,b,1,-1,1,-4,dark);
      rail(a,b,1,-10,1,-13,dark);
      rail(a,b,-1,-11,1,-11,'#406360');
      for(let x=a;x<b-8;x+=10*scale(x))beam(point(x),point(x+5*scale(x)),.72*scale(x));
      // Small traffic seen through the ironwork
      for (const x of [165,278,413,534,584,712,741]){
        const s=scale(x),k=x%2?.4:-.4,len=x%3?16:27;
        const hood=point(x,k,1),t=point(x+len*s,k,1);
        path([...hood,...t,...point(x+len*s,k,8),...point(x,k,8)],x===278||x===584?red:paper,ink,.9*s);
        path([...hood,...point(x,k,8),...point(x,k-.43,8),...point(x,k-.43,1)],ink,ink,.6*s);
        for(const z of [x+3*s,x+(len-4)*s])disc(...point(z,k,1),1.9*s,dark);
      }
      for(const [a,b] of intervals)truss(a,b,1);
      for(const v of [-10,-2,1,4])beam(point(a,1,v),point(b,1,v),v===-2?1:.8,v<0?paper:dark);
      for(let x=a;x<b;x+=5*scale(x))beam(point(x,1,0),point(x,1,4),.84*scale(x));
      for(const x of spans)for(const k of [-1,1]){
        const s=scale(x);
        beam(point(x,k,-9),point(x,k,21),5*s,dark);
        beam(point(x+1.5*s,k,-9),point(x+1.5*s,k,21),.9*s,paper);
        disc(...point(x,k,22),2*s,ink);
      }
      // Limestone gateposts flank the two approaches.
      for(const x of [a-12,b+3])for(const k of [-1,1]){
        const s=scale(x);
        c.save();c.translate(...point(x,k*1.1,0));c.scale(s,s);
        line(-4,1,-5,-47,dark,5.5);
        path([-8,-1,-8,-43,-4,-41,-3,1],ink,dark,1.1);
        path([-3,1,-4,-41,3,-43,5,-2],paper,dark,1);
        for(let i=0;i<6;i++)line(-4,-6*i-1,4,-6*i-4,ink,.61);
        for(const [v,w,h] of [[1,8,7],[-40,7,5],[-45,5,4]]) {
          path([-w,v-4,-w,v-h-4,0,v-h,w,v-h-3,w,v-3,0,v],ink,dark,.72);
          path([0,v-h,w,v-h-3,w,v-3,0,v],paper,dark,.72);
          path([-w,v-h-4,-1,v-h-6,w,v-h-3,0,v-h],'#dee2d4',dark,.68);
        }
        disc(-1,-55,4,ink,dark,.7);disc(0,-56,2,'#d7e1d3');
        c.restore();
      }
    }
    sky();land(0);land(1);water();landscape();distance();traffic();approaches();bridge();register();
  }
  const plate=document.createElement('canvas');
  let layer=0, timer, painted=false;
  function render() {
    const ctx=canvas.getContext('2d');
    ctx.drawImage(plate,0,0);
    ctx.save();
    ctx.setTransform(canvas.width/W,0,0,canvas.height/H,0,0);
    function ring(x,y,r,colour,w) {
      ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.strokeStyle=colour;ctx.lineWidth=w;ctx.stroke();
    }
    function marker(x,y){
      ring(x,y,11,'#ffffffcd',2.8);
      ring(x,y,11,red,1.25);
      ring(x,y,5.1,paper,3.8);
      ctx.beginPath();ctx.arc(x,y,5,0,Math.PI*2);ctx.fillStyle=red;ctx.fill();
    }
    function lens(x,y,r){
      ring(x,y,r,'#ffffffce',3.3);ring(x,y,r,red,1.45);
      ctx.setLineDash([1.5,4]);
      ring(x,y,r+6,'#fdfcf3e0',1.8);
      ctx.setLineDash([]);
      marker(x+r*.707,y-r*.707);
    }
    if(layer===0){
      const a=208,b=649;
      ctx.beginPath();ctx.moveTo(a,floor(a));ctx.lineTo(b,floor(b));
      ctx.lineWidth=1.2;ctx.strokeStyle=paper;ctx.stroke();
      ctx.setLineDash([6,3]);ctx.lineWidth=1.85;ctx.strokeStyle=red;ctx.stroke();
      ctx.setLineDash([]);
      marker(a,floor(a));marker(b,floor(b));
    } else {
      const centres=layer===1?[[548,507,55],[294,270,33]]:[[78,343,65],[781,348,69]];
      ctx.beginPath();ctx.rect(0,0,W,H);
      for(const [x,y,r] of centres){
        ctx.moveTo(x+r,y);ctx.arc(x,y,r,0,PI*2);
      }
      ctx.fillStyle='#f6f5ef47';ctx.fill('evenodd');
      for(const [x,y,r] of centres)lens(x,y,r);
    }
    ctx.restore();

  }
  function resize(){
    const r=canvas.getBoundingClientRect();
    const d=min(3,window.devicePixelRatio || 1,1980/r.width,1450/r.height);
    const w=Math.round(r.width*d),h=Math.round(r.height*d);
    if(!w || !h || (painted && w===plate.width && h===plate.height))return;
    canvas.width=plate.width=w;canvas.height=plate.height=h;
    const ctx=plate.getContext('2d');
    ctx.setTransform(w/W,0,0,h/H,0,0);
    etch(ctx);painted=true;render();
  }
  // The engraving is static. Changing the focus only redraws the overlay.
  canvas.addEventListener('layer',e=>{
    if([0,1,2].includes(e.detail) && layer!==e.detail){
      layer=e.detail;
      if(painted)render();
    }
  });
  function settle(){
    clearTimeout(timer);
    timer=setTimeout(resize,150);
  }
  resize();
  if (typeof ResizeObserver==='function')new ResizeObserver(settle).observe(canvas);
  else window.addEventListener('resize',settle);
})();
