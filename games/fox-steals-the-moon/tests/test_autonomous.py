import io
import json
import unittest
from unittest.mock import patch

from foxmoon.provider import Director
from foxmoon.world import Game, actions, contradiction, step, view


class AutonomousCourier(unittest.TestCase):
    def two_pledges(self, first="owl", second="beaver"):
        g=Game()
        step(g,first,"alone")
        step(g,second,"alone")
        return g

    def test_each_npc_can_decide_to_post_and_later_delivery_is_hard_evidence(self):
        for first,second in [("owl","beaver"),("beaver","owl")]:
            with self.subTest(sender=first):
                g=self.two_pledges(first,second)
                step(g,first,"talk","这是我们俩的秘密，别告诉对岸那家伙。")
                self.assertEqual(g.events[-1]["kind"],"托信")
                self.assertFalse(contradiction(g,second))
                self.assertIsNone(g.minds[second].last(first))
                self.assertIsNone(g.minds["snail"].last(first))
                model_context=[]
                def remember(ctx,fallback):
                    model_context.append(ctx)
                    return fallback,"测试"
                step(g,second,"talk","地图是怎么画的？",remember)
                self.assertEqual([r["source"] for r in model_context[0]["memory"]],[second])
                self.assertNotIn("events",model_context[0])
                self.assertEqual(g.events[-1]["kind"],"送达")
                self.assertFalse(any(e["kind"]=="对质" for e in g.events))
                self.assertTrue(contradiction(g,second))
                received=g.minds[second].last(first)
                self.assertEqual((received.source, received.original, received.via, received.to, received.turn,
                                  received.requested_by, received.requested_turn),(first,1,"snail",second,4,first,3))
                self.assertEqual(g.minds["snail"].last(first).pledge,received.pledge)
                self.assertIsNone(g.minds[first].last(second))
                visible=view(g,"离线")
                self.assertNotIn("pending_mail",visible)
                self.assertNotIn("minds",visible)
                step(g,second,"borrow")
                self.assertEqual(g.events[-1]["kind"],"对质")
                self.assertIn("第4轮慢递送来的信",g.events[-1]["text"])
                self.assertFalse(g.inventory)
                self.assertTrue(all(sum(e.get("autonomous",False) for e in g.events if e["turn"]==t)<=1 for t in range(1,6)))

    def test_unprovable_words_and_a_fabricated_intent_cannot_create_mail(self):
        g=Game()
        def forged(ctx,fallback):
            self.assertNotIn("check",ctx["intents"])
            return "check","测试"
        step(g,"owl","talk","别告诉河狸我许了诺",forged)
        self.assertIsNone(g.pending_mail)
        self.assertFalse(g.minds["owl"].memory)
        step(g,"owl","alone")
        step(g,"owl","talk","请问，今晚的月亮圆吗？",forged)
        self.assertIsNone(g.pending_mail)
        self.assertFalse(any(e.get("autonomous") for e in g.events))

    def test_manual_mail_can_preempt_or_defer_but_not_duplicate(self):
        g=self.two_pledges()
        step(g,"owl","talk","先保密")
        step(g,"snail","mail_beaver")
        self.assertIsNotNone(g.pending_mail)
        self.assertIsNotNone(g.minds["owl"].last("beaver"))
        self.assertIsNone(g.minds["beaver"].last("owl"))
        step(g,"snail","mail_owl")
        self.assertIsNone(g.pending_mail)
        step(g,"shore","peek")
        self.assertEqual(sum(r.source=="owl" for r in g.minds["beaver"].memory),1)
        self.assertFalse(any(e["kind"]=="送达" and e.get("autonomous") for e in g.events))

    def test_actor_does_not_repost_a_letter_it_remembers_giving_away(self):
        g=Game()
        step(g,"owl","alone")
        step(g,"snail","mail_owl")
        step(g,"owl","talk","请你保密")
        self.assertIsNone(g.pending_mail)
        self.assertFalse(any(e["kind"]=="托信" for e in g.events))

    def test_changed_promise_can_pull_back_unread_snapshot(self):
        g=self.two_pledges()
        step(g,"owl","talk","先保密")
        step(g,"owl","share")
        self.assertEqual(g.events[-1]["kind"],"退回")
        self.assertIsNone(g.minds["beaver"].last("owl"))
        self.assertIsNone(g.minds["snail"].last("owl"))
        self.assertIsNone(g.pending_mail)
        step(g,"owl","talk","瞒着木牙吧")
        self.assertIsNone(g.pending_mail)  # will not run the autonomous action twice per character
        step(g,"snail","mail_owl")
        self.assertEqual(g.minds["beaver"].last("owl").pledge,"share")

    def test_repeating_same_promise_does_not_dodge_a_queued_letter(self):
        g=self.two_pledges()
        step(g,"owl","talk","先保密")
        step(g,"owl","alone")
        self.assertTrue(contradiction(g,"beaver"))
        self.assertEqual(g.minds["beaver"].last("owl").original,1)

    def test_can_recover_after_autonomous_catch_and_still_win_at_dawn(self):
        g=self.two_pledges()
        for n,a,note in [
            ("owl","talk","请别告诉河狸"),("owl","borrow",""),("beaver","borrow",""),
            ("beaver","apologize",""),("owl","share",""),("snail","mail_owl",""),
            ("beaver","borrow",""),("shore","scoop","")
        ]:
            step(g,n,a,note)
        self.assertEqual(g.turns,10)
        self.assertTrue(g.ending.startswith("果酱罐"))
        self.assertIn("对质",[e["kind"] for e in g.events])
        self.assertFalse(actions(g,"shore"))

    def test_model_can_verify_or_pass_but_can_never_see_other_npc_state(self):
        for intent,expect_post in [("check",True),("grudge",False)]:
            with self.subTest(intent=intent):
                g=self.two_pledges()
                d=Director({"MOON_MODE":"live","MOON_MODEL":"qwen4-35b-a3b"})
                reply=io.BytesIO(json.dumps({"choices":[{"message":{"content":
                    json.dumps({"intent":intent})}}]}).encode())
                with patch.object(d.http,"open",return_value=reply) as call:
                    step(g,"owl","talk","请你替我保密",d)
                req=call.call_args.args[0]
                wire=json.loads(req.data)
                ctx=json.loads(wire["messages"][1]["content"])
                self.assertIn("check",ctx["intents"])
                self.assertEqual([(r["original"],r["source"]) for r in ctx["memory"]],[(1,"owl")])
                self.assertNotIn("events",ctx)
                self.assertNotIn("pending_mail",ctx)
                self.assertNotIn("Authorization",req.headers)
                self.assertEqual(wire["response_format"],{"type":"json_object"})
                self.assertEqual(bool(g.pending_mail),expect_post)
                self.assertIn("回应·内网模型",[e["kind"] for e in g.events])

    def test_final_turn_does_not_open_a_letter_that_will_never_be_delivered(self):
        g=Game()
        step(g,"owl","alone")
        for _ in range(8):
            step(g,"shore","peek")
        step(g,"owl","talk","先保密")
        self.assertTrue(g.ending.startswith("没偷成"))
        self.assertFalse(any(e["kind"]=="托信" for e in g.events))
        self.assertIsNone(g.pending_mail)
