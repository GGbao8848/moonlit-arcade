"use strict";
const $=id=>document.getElementById(id);
const descriptions={owl:"绒笔把星图卷在左翅下。她跟木牙吵了一架，现在谁也不肯先开口。",beaver:"木牙守着一架柳木梯，最短的那一节就插在他帽子上。",snail:"慢递背着邮筒，雨伞比它还高。只有托它送出的一封信，才会让两边知道对方的说法。",shore:"水里有五片月影，岸上有一只空罐。借齐折叠星图和柳木长梯，就能在这里捞月。"};
let game,place="snail",busy=false;
function el(tag,cls,s){let e=document.createElement(tag);if(cls)e.className=cls;if(s!==undefined)e.textContent=s;return e;}
async function api(path,body){const opts=body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{};const r=await fetch(path,opts);const x=await r.json();if(!r.ok)throw Error(x.error||"故事机没接稳，请刷新。");return x;}
function render(){
  $("mode").textContent=game.mode;$("remaining").textContent=game.limit-game.turn;
  $("ticks").replaceChildren(...Array.from({length:10},(_,i)=>el("i",i<game.turn?"used":"")));
  $("route").textContent=game.route;$("bag").textContent="布口袋："+["空果酱罐",...game.bag].join("、");
  document.querySelectorAll(".pin").forEach(b=>{b.setAttribute("aria-pressed",String(b.dataset.place===place));b.disabled=busy;});
  $("place").textContent=game.locations[place]+(game.names[place]?" · "+game.names[place]:"");
  $("desc").textContent=descriptions[place];
  $("trust").textContent=place==="shore"?"":"亲近："+["认得你","想听你再说说","肯信你","把你当朋友"][game.trust[place]];
  const hasTalk=game.actions[place].some(a=>a.id==="talk");
  $("note").disabled=busy||!hasTalk;$("note").parentElement.querySelector("label").hidden=!hasTalk;$("note").hidden=!hasTalk;
  $("buttons").replaceChildren(...game.actions[place].map(a=>{const b=el("button",a.id==="scoop"||a.id==="borrow"?"gold":"",a.text);b.disabled=busy;b.addEventListener("click",()=>act(a.id));return b;}));
  $("events").replaceChildren(...game.events.slice().reverse().map(row=>{const li=el("li");li.append(el("span","stamp",row.turn===0?"序幕":"第 "+row.turn+" 轮 / "+row.kind),el("p","",row.text));return li;}));
  $("new").disabled=busy;
  $("ending").hidden=!game.ending;
  if(game.ending){const [head,body]=game.ending.split("｜");$("ending").replaceChildren(el("span","eyebrow","今夜的结局"),el("h2","",head),el("p","",body));}
}
async function act(action){
 if(busy||game.ending)return;busy=true;render();$("tip").textContent="翻开下一页……";
 try{game=await api("/api/act",{turn:game.turn,place,action,note:action==="talk"?$("note").value:""});if(action==="talk")$("note").value="";const last=game.events[game.events.length-1];$("tip").textContent=last.text;}
 catch(e){$("tip").textContent=e.message;}finally{busy=false;render();}
}
document.querySelectorAll(".pin").forEach(b=>b.addEventListener("click",()=>{if(game&&!busy){place=b.dataset.place;$("note").value="";$("tip").textContent="只看地点不花回合。";render();}}));
$("new").addEventListener("click",async()=>{if(!game||busy||!window.confirm("把今晚的手记合上，从第一轮重新来？"))return;busy=true;render();
 try{game=await api("/api/new",{turn:game.turn});place=game.place;$("note").value="";$("tip").textContent="新的一夜开始了。";}catch(e){$("tip").textContent=e.message;}finally{busy=false;render();}
});
api("/api/game").then(g=>{game=g;place=g.place;render();}).catch(e=>{$("tip").textContent=e.message;});
