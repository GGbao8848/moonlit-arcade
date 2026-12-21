"use strict";

const $ = id => document.getElementById(id);
const TARGETS = {owl:"去猫头鹰那儿借张地图",beaver:"去河狸那儿借梯子",shore:"去月牙湾捞月亮"};
let game, place = null, busy = false, chatting = false, notice = "";

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, body) {
  const options = body ? {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)} : {};
  const r = await fetch(path,options);
  const result = await r.json();
  if (!r.ok) throw Error(result.error || "这页没翻过去，请刷新再试。");
  return result;
}

function nextPlace() {
  if (game.actions.shore.some(a => a.id === "scoop")) return "shore";
  if (!game.bag.includes("折叠星图")) return "owl";
  return "beaver";
}

// Reconstruct this hint from the player-visible journal, not an NPC's private state.
function hasPromised(destination) {
  const name = game.names[destination]?.split("·").at(-1);
  return Boolean(name && game.events.some(e => (e.kind === "承诺" || e.kind === "改口") && e.text.startsWith(name)));
}

function locationHint() {
  const actions = game.actions[place];
  if (actions.some(a => a.id === "apologize")) return "先听听对方，再决定要不要改口。";
  if (place === "snail") return actions.length > 1 ? "想送哪封信？" : "慢递的邮筒空着。要传话，得先向谁许个诺。";
  if (place === "shore") return actions.some(a => a.id === "scoop") ? "地图和梯子都齐了。" : "水里有好几个月影。还得带上地图和梯子。";
  if (actions.some(a => a.id === "borrow")) {
    if (!hasPromised(place)) return "要借东西，先说好月光怎么分。";
    if (game.trust[place] === 1) return "再说句好话，它也许就肯借了。";
    return "它看起来愿意把东西借给你了。";
  }
  return place === "owl" ? "星图已经装进口袋。" : "梯子已经借到了。";
}

function splitChoices(all) {
  if (place === "shore") return [all, []];
  let wanted;
  if (all.some(a => a.id === "apologize")) wanted = ["apologize","talk"];
  else if (place === "snail") wanted = ["make_up", ...all.filter(a => a.id.startsWith("mail_")).map(a => a.id), "talk"];
  else if (all.some(a => a.id === "borrow") && !hasPromised(place)) wanted = ["share","alone"];
  else if (all.some(a => a.id === "borrow")) wanted = game.trust[place] === 1 ? ["talk","borrow"] : ["borrow","talk"];
  else wanted = ["talk","share"];
  const main = wanted.map(k => all.find(a => a.id === k)).filter(Boolean).slice(0,2);
  if (!main.length) main.push(...all.slice(0,2));
  return [main, all.filter(a => !main.includes(a))];
}

function button(text, primary, fn) {
  const b = el("button",primary ? "gold" : "",text);
  b.type = "button";
  b.disabled = busy;
  b.addEventListener("click", fn);
  return b;
}

function choose(action) {
  if (action !== "talk") return act(action);
  chatting = true;
  render();
  $("note").focus();
}

function go(destination, focusHeading = true) {
  if (!game || busy || game.ending) return;
  place = destination;
  chatting = false;
  notice = "";
  $("note").value = "";
  $("more").open = false;
  render();
  if (focusHeading) $("heading").focus({preventScroll:false});
}

function render() {
  const goal = nextPlace();
  const ended = Boolean(game.ending);
  $("remaining").textContent = game.limit - game.turn;
  $("bag").hidden = game.bag.length === 0;
  $("bag").textContent = game.bag.length ? "已借到：" + game.bag.join("、") : "";
  document.querySelectorAll(".pin").forEach(b => {
    b.setAttribute("aria-pressed",String(b.dataset.place === place));
    b.classList.toggle("suggested",!ended && b.dataset.place === goal && place !== goal);
    b.disabled = busy || ended;
  });
  $("mode").textContent = game.mode;
  $("route").hidden = !game.bag.includes("折叠星图");
  $("route").textContent = game.route;
  $("trust").hidden = !game.names[place];
  $("trust").textContent = game.names[place] ? game.names[place] + "：" +
    ["认得你","愿意多听两句","肯信你","把你当朋友"][game.trust[place]] : "";
  $("events").replaceChildren(...game.events.slice().reverse().map(row => {
    const li = el("li");
    li.append(el("span","stamp",row.turn ? "第 " + row.turn + " 轮 / " + row.kind : "序幕"),el("p","",row.text));
    return li;
  }));
  $("new").disabled = busy;
  $("again").disabled = busy;
  $("again").hidden = !ended;
  $("chat-box").hidden = !chatting || ended;
  $("note").placeholder = place === "owl" ? "比如：请把星图借我，谢谢！" :
    place === "beaver" ? "比如：辛苦了，能借我梯子吗？" : "也可以留空，听它说。";
  $("note").disabled = busy;
  $("chat-box").querySelectorAll("button").forEach(b => { b.disabled = busy; });
  $("buttons").hidden = ended || chatting;
  $("tip").hidden = !notice;
  $("tip").textContent = notice;
  $("hint").hidden = false;
  if (ended) {
    const [title, line] = game.ending.split("｜");
    $("place").textContent = "今夜的结局";
    $("heading").textContent = title;
    $("hint").textContent = line || "";
    $("more").hidden = true;
    return;
  }
  if (!place) {
    $("place").textContent = "第一步";
    $("heading").textContent = "先找猫头鹰";
    $("hint").hidden = true;
    $("buttons").replaceChildren(button(TARGETS[goal],true,() => go(goal)));
    $("more").hidden = true;
    return;
  }
  $("place").textContent = game.locations[place];
  $("heading").textContent = game.names[place]?.split("·")[0] || "月影在等你";
  $("hint").textContent = locationHint();
  $("hint").hidden = Boolean(notice) || chatting;
  const [main, extra] = splitChoices(game.actions[place]);
  $("buttons").replaceChildren(...main.map((a,i) => button(a.text,i === 0,() => choose(a.id))));
  $("other-buttons").replaceChildren(...extra.map(a => button(a.text,false,() => choose(a.id))));
  $("more").hidden = chatting || extra.length === 0;
}

function eventNotice(action) {
  if (game.ending) return "";
  const events = game.events.filter(e => e.turn === game.turn);
  const courier = events.find(e => e.autonomous);
  const lastPlayerBeat = events.filter(e => !e.autonomous).at(-1);
  let line = playerNotice(action, lastPlayerBeat);
  if (courier?.kind === "托信") line += " 它自己托慢递捎了封信，还没送到。";
  if (courier?.kind === "送达") line += " 慢递送到了那封信，回执在狐狸手记里。";
  if (courier?.kind === "退回") line += " 慢递退回了旧信，没人收到。";
  return line.trim();
}

function playerNotice(action, e) {
  if (!e || game.ending) return "";
  if (e.kind === "送达") return "信送到了。原话在狐狸手记里。";
  if (e.kind === "对质") return "被当面问住了。对方拿出的信在狐狸手记里。";
  if (e.kind === "入袋") {
    const got = place === "owl" ? "地图到手了。" : "梯子到手了。";
    const next = {shore:"现在可以去月牙湾。",owl:"还差猫头鹰的地图。",beaver:"接下来找河狸借梯子。"};
    return got + next[nextPlace()];
  }
  if (e.kind === "承诺") return action === "share" ? "它记下了。再聊两句，让它放心把东西借给你。" : "它记下了。现在可以开口借了。";
  if (e.kind === "没借到" || e.kind === "狐狸") return e.kind === "没借到" ? e.text : "";
  return e.text;
}

async function act(action) {
  if (busy || game.ending) return;
  const note = action === "talk" ? $("note").value : "";
  busy = true;
  notice = "等一下……";
  render();
  let focusTarget;
  try {
    game = await api("/api/act",{turn:game.turn,place,action,note});
    notice = eventNotice(action);
    chatting = false;
    $("note").value = "";
    $("more").open = false;
    focusTarget = game.ending ? $("again") : $("heading");
  } catch (e) { notice = e.message; focusTarget = chatting ? $("note") : $("heading"); }
  finally { busy = false; render(); focusTarget?.focus({preventScroll:true}); }
}

async function newGame(ask) {
  if (!game || busy || (ask && !window.confirm("合上这本手记，从第一轮再来？"))) return;
  busy = true;
  notice = "";
  render();
  try {
    game = await api("/api/new",{turn:game.turn});
    place = null;
    chatting = false;
    $("note").value = "";
    $("more").open = false;
    $("journal").open = false;
  } catch (e) { notice = e.message; }
  finally { busy = false; render(); $("buttons").querySelector("button")?.focus({preventScroll:true}); }
}

document.querySelectorAll(".pin").forEach(b => b.addEventListener("click",() => go(b.dataset.place)));
$("chat-box").addEventListener("submit",e => { e.preventDefault(); act("talk"); });
$("cancel-chat").addEventListener("click",() => { chatting = false; render(); $("heading").focus({preventScroll:true}); });
$("new").addEventListener("click",() => newGame(true));
$("again").addEventListener("click",() => newGame(false));
api("/api/game").then(g => { game = g; place = g.turn ? g.place : null; render(); })
  .catch(e => { $("tip").textContent = e.message; });