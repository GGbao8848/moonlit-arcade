"""The world alone spends turns, moves property and decides what each animal knows."""
from dataclasses import dataclass, field, asdict

NAMES = {"owl":"猫头鹰·绒笔", "beaver":"河狸·木牙", "snail":"蜗牛·慢递"}
ITEM = {"owl":"折叠星图", "beaver":"柳木长梯"}
PLACES = {"owl":"钟楼", "beaver":"弯月坝", "snail":"雨伞邮亭", "shore":"月牙湾"}
PLEDGES = {"share":"三个人平分月光", "alone":"只把第一口月光给你"}
DIRECT = {"owl":"绒笔", "beaver":"木牙", "snail":"慢递"}
PERSONA = {"owl":"一丝不苟的绘图师，相信说到做到；与木牙因被剪短的梯子闹翻。",
           "beaver":"爱把长句说成短句的木匠，舍不得梯子；与绒笔因被剪短的梯子闹翻。",
           "snail":"送信按步收费，一步一滴露水，不偷听别人的对话。"}
# Non-canonical note/LLM output never writes game state; the chosen safe intent can.
CARDS = {
    "owl":{
        "hint":("讲地图","星图得在水里反着读。我先记下你的打算，再决定借不借。"),
        "grudge":("提起旧事","上次有人按我的星图锯梯子，少了整整一节。那张图是倒着拿的！"),
        "warm":("愿意帮忙","好，这句比你在广场吹的牛好听。我的羽毛朝你这边偏了一点。")},
    "beaver":{
        "hint":("讲梯子","梯子我有。月光分给谁？这事得先说清。"),
        "grudge":("提起旧事","锯短的那节我留着呢。绒笔要是肯先叫我一声木匠，我就不气了。"),
        "warm":("愿意帮忙","行。你说话不像那把钝锯，听着不扎耳朵。")},
    "snail":{
        "hint":("解释投递","我不钻门缝。请我送哪边的承诺，我才去当面收信、盖章、再交给另一边。"),
        "grudge":("讲旧信","一封道歉信在我壳上躺了三个月。没有收件人的地址，它哪儿也去不了。"),
        "warm":("递来邮票","慢归慢，没漏过一滴露水。给，这张邮票还带点薄荷味。")}}
CHECK = {
    "owl": ("觉得狐狸在遮掩，托慢递把自己亲耳听到的承诺送给木牙",
            "你特地交代别说，倒叫我更想核对一遍。"),
    "beaver": ("觉得狐狸在遮掩，托慢递把自己亲耳听到的承诺送给绒笔",
               "越不让说，越得把话说平。")
}
# The offline character treats attempts to conceal the promise as suspicious.
SUSPICIOUS = ("别告诉", "别让", "别跟", "别和", "别说出去", "别传", "别提",
              "不要告诉", "不要跟", "不能告诉", "不许告诉", "不许说", "别声张",
              "保密", "不要声张", "不准告诉", "不能说出去", "瞒着", "别露馅", "别给别人知道")
BOAST = "狐狸把空果酱罐举过头顶：“天亮以前，我把月亮偷下来给你们看！”池塘里连蛙都不叫了。"

@dataclass(frozen=True)
class Receipt:
    source: str
    pledge: str
    turn: int
    to: str
    via: str       # direct or snail
    original: int  # turn on which fox made that promise
    requested_by: str = ""   # fox or the NPC who commissioned the courier
    requested_turn: int = 0

@dataclass(frozen=True)
class MailOrder:
    statement: Receipt
    requested_turn: int

@dataclass
class Mind:
    memory: list = field(default_factory=list)
    trust: int = 0
    confronted: bool = False
    checked_once: bool = False
    last_stamp_given: int = 0  # this character remembers handing its own letter to the courier
    def last(self, source):
        for r in reversed(self.memory):
            if r.source == source:
                return r
        return None

@dataclass
class Game:
    turns: int = 0
    place: str = "snail"
    minds: dict = field(default_factory=lambda: {x:Mind() for x in NAMES})
    inventory: list = field(default_factory=list)
    events: list = field(default_factory=lambda: [{"turn":0, "kind":"序幕","text":BOAST}])
    ending: str = ""
    reconciled: bool = False
    pending_mail: MailOrder | None = None
    def event(self, kind, text, *, autonomous=False):
        row = {"turn":self.turns, "kind":kind, "text":text}
        if autonomous:
            row["autonomous"] = True
        self.events.append(row)

def other(n):
    return "beaver" if n == "owl" else "owl"

def contradiction(g, n):
    if n not in ITEM: return False
    mind = g.minds[n]
    own, heard = mind.last(n), mind.last(other(n))
    return bool(own and heard and heard.via == "snail" and
                (own.pledge == "alone" or heard.pledge == "alone"))

def unsent(g, source):
    direct = g.minds[source].last(source)
    heard = g.minds[other(source)].last(source)
    return direct if direct and (not heard or heard.original < direct.original) else None

def deliver(g, statement, requester, requested_turn):
    """Only the snail can create these receipts; copy a genuine direct statement."""
    src = statement.source
    dst = other(src)
    for party in ("snail", dst):
        g.minds[party].memory.append(
            Receipt(src, statement.pledge, g.turns, party, "snail", statement.original, requester, requested_turn)
        )
    g.minds[src].last_stamp_given = statement.original
    g.minds[dst].confronted = False
    prefix = f"应{DIRECT[requester]}第{requested_turn}轮的委托，" if requester != "fox" else ""
    g.event("送达", f"{prefix}第{g.turns}轮，慢递从{DIRECT[src]}那里收走第{statement.original}轮的承诺"
            f"『{PLEDGES[statement.pledge]}』，当面交给{DIRECT[dst]}。邮戳是湿的。",
            autonomous=requester != "fox")


def deliver_pending(g, order):
    statement = order.statement
    current = g.minds[statement.source].last(statement.source)
    g.pending_mail = None
    # Drop an obsolete snapshot rather than resurrecting it after a correction.
    # Repeating the same promise is not a correction and cannot dodge the letter.
    if current.pledge != statement.pledge:
        g.event("退回", "新约替换了旧约，慢递把未送的旧信退回，没人收到。", autonomous=True)
        return
    already_heard = g.minds[other(statement.source)].last(statement.source)
    if not already_heard or already_heard.original < statement.original:
        deliver(g, statement, statement.source, order.requested_turn)


def actions(g, n):
    if g.ending: return []
    if n == "shore":
        return [("scoop","架梯捞月")] if len(g.inventory)==2 else [("peek","探探月牙湾")]
    if n == "snail":
        opts=[("talk","聊两句")]
        for s in ITEM:
            if unsent(g,s): opts.append(("mail_"+s, "把"+DIRECT[s]+"收到的承诺送给"+DIRECT[other(s)]))
        both = all(g.minds[s].last(s) and g.minds[s].last(s).pledge=="share" for s in ITEM)
        delivered = all(g.minds[s].last(other(s)) and not unsent(g,other(s)) for s in ITEM)
        if both and delivered and not g.reconciled: opts.append(("make_up","请两人一起拼回那节梯子"))
        return opts
    if g.minds[n].confronted and contradiction(g,n):
        return [("apologize","道歉并改口：大家平分"),("talk","先听对方怎么说")]
    opts=[("talk","聊两句"),("share","承诺三人平分"),("alone","许给对方第一口")]
    if n not in g.inventory: opts.append(("borrow","借"+ITEM[n]))
    return opts

def step(g, place, act, note="", choose=None):
    if place not in PLACES or act not in dict(actions(g,place)):
        raise ValueError("这里不能做这个动作。")
    earlier_order = g.pending_mail
    g.turns += 1
    g.place = place
    alias=DIRECT.get(place,"月牙湾")
    g.event("狐狸", "在"+PLACES[place]+"："+ dict_label(place,act) + ("。「"+note+"」" if note else "。"))
    if place in ITEM and contradiction(g,place) and not g.minds[place].confronted:
        me, them = g.minds[place].last(place), g.minds[place].last(other(place))
        g.minds[place].confronted = True
        g.minds[place].trust = max(0,g.minds[place].trust-1)
        g.event("对质", f"{alias}摊开第{them.turn}轮慢递送来的信：“第{them.original}轮对{DIRECT[other(place)]}说『{PLEDGES[them.pledge]}』，第{me.original}轮对我说『{PLEDGES[me.pledge]}』。这两句不能都算数。”这次行动被拦下。")
    elif act in ("alone","share","apologize"):
        p = "share" if act=="apologize" else act
        m=g.minds[place]
        if act=="apologize":
            # Acknowledge the other party's older promise without erasing their evidence.
            g.event("改口", f"{alias}把新约写在旧约下：“我收下道歉。别忘了也找对方改口，再请慢递送来新约。”")
        else:
            g.event("承诺", f"{alias}只记下自己听见的那句：“{PLEDGES[p]}。”")
        old=m.last(place)
        m.memory.append(Receipt(place,p,g.turns,place,"direct",g.turns))
        if not old or old.pledge!=p:
            m.trust = min(3,m.trust+(2 if p=='alone' else 1))
        # A new statement does not invalidate a still-conflicting witnessed statement.
        m.confronted = act=="apologize" and contradiction(g,place)
    elif act.startswith("mail_"):
        src = act[5:]
        deliver(g, unsent(g, src), "fox", g.turns)
        if earlier_order and earlier_order.statement.source == src:
            # A player can deliver the same (or newer) promise first; never add duplicate evidence.
            g.pending_mail = None
    elif act=="talk":
        if place in ITEM and contradiction(g,place):
            g.event("回应",alias+"指了指那封盖过邮戳的信，等你说实话。")
        else:
            mind = g.minds[place]
            cards = CARDS[place]
            fallback="warm" if any(w in note for w in ("请","谢","辛苦","对不起")) else ("grudge" if any(w in note for w in ("吵","梯子","上次","和好")) else "hint")
            statement = mind.last(place)
            compact = "".join(note.split())
            if (place in CHECK and g.turns < 10 and statement and not mind.checked_once
                    and statement.original > mind.last_stamp_given and earlier_order is None
                    and any(word in compact for word in SUSPICIOUS)):
                cards = {**cards, "check": CHECK[place]}
                fallback = "check"
            observations=[asdict(r) for r in mind.memory]
            ctx={"animal":NAMES[place],"persona":PERSONA[place],"fox_says":note,"memory":observations,
                 "trust":g.minds[place].trust,"intents":{k:v[0] for k,v in cards.items()}}
            picked, mode = choose(ctx,fallback) if choose else (fallback,"离线")
            if not isinstance(picked, str) or picked not in cards: picked,mode=fallback,"离线兜底"
            if picked=="warm": mind.trust = min(3,mind.trust+1)
            g.event("回应·"+mode, alias+"：“"+cards[picked][1]+"”")
            if picked == "check":
                mind.checked_once = True
                g.pending_mail = MailOrder(statement, g.turns)
                g.event("托信", f"{alias}把第{statement.original}轮亲耳听到的承诺写好，托慢递送给{DIRECT[other(place)]}。信还没到。",
                        autonomous=True)
    elif act=="borrow":
        m=g.minds[place]
        if not m.last(place):
            g.event("没借到",alias+"护住"+ITEM[place]+"：“先说好，月光到底怎么分？”")
        elif m.trust < 2:
            g.event("没借到",alias+"没松手：“想平分倒不坏。再好好跟我说句话？我喜欢听个请字。”")
        else:
            g.inventory.append(place)
            g.event("入袋",alias+"递来"+ITEM[place]+"。"+("星图上浮出一条银线，终点是月牙湾。" if place=="owl" else "梯脚裹着青苔，正好能卡住湾边那块石头。"))
    elif act=="make_up":
        g.reconciled=True
        g.event("和好","木牙把那一节旧梯子接回去。绒笔终于承认：起初星图上确实忘画了一个箭头。")
    elif act=="peek":
        g.event("月牙湾","水里有五个月亮，天上只有一个。先去钟楼借图辨真身，再去弯月坝借梯够水面。")
    elif act=="scoop":
        g.ending = ("三只碗里的月亮｜圆满结局：两位老冤家扶稳长梯，三只碗各盛了一轮月亮。"
                    if g.reconciled else "果酱罐里的月亮｜狐狸沿星图爬下长梯，把月亮的倒影扣进罐里。今晚的牛，吹成了。")
    # Finish the player's move first; a new receipt can only be used on a later visit.
    # Manual delivery/reconciliation uses the snail this turn, so queued work waits.
    if earlier_order is not None and g.pending_mail is earlier_order and not g.ending and not (
        act.startswith("mail_") or act == "make_up"
    ):
        deliver_pending(g, earlier_order)
    if g.turns==10 and not g.ending:
        g.ending="没偷成的天亮｜太阳用一勺蜂蜜搅散了月亮。狐狸的果酱罐里只剩一只打嗝的蛙。"
    if g.ending:
        g.pending_mail = None
        g.event("终幕",g.ending)
    return g

def dict_label(n,a):
    simple={"talk":"聊两句","share":"许诺平分","alone":"许诺独享第一口","apologize":"道歉并改口","borrow":"张口借东西",
            "peek":"去水边探路","scoop":"架起长梯捞月亮","make_up":"请两个冤家拼回旧梯子"}
    return simple.get(a,"请慢递当面传信")

def view(g,mode):
    return {"turn":g.turns,"limit":10,"ending":g.ending,"place":g.place,"mode":mode,
            "bag":[ITEM[n] for n in g.inventory],"locations":PLACES, "names":NAMES,
            "actions":{n:[{"id":k,"text":v} for k,v in actions(g,n)] for n in PLACES},
            "events":g.events,"route":("星图显影：沿银线去月牙湾，用长梯把罐子放进月影。" if "owl" in g.inventory else "星图未展开。绒笔住钟楼，木牙守着弯月坝。"),
            "trust":{n:m.trust for n,m in g.minds.items()}}
