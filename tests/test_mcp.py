"""Exercise the real stdio path using the official client and a separate server process."""

import asyncio
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from humanbell.core import Store


@unittest.skipUnless(importlib.util.find_spec("mcp"), "Install the mcp extra for SDK tests")
class ProtocolTests(unittest.TestCase):
    def test_stdio_handoff(self):
        asyncio.run(self.converse())

    async def converse(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with TemporaryDirectory() as folder:
            store = Store(Path(folder))
            store.snapshot(pulse=True)
            binary = os.environ.get("HUMANBELL_TEST_EXE")
            server = StdioServerParameters(
                command=binary or sys.executable,
                args=["mcp"] if binary else ["-m", "humanbell", "mcp"],
                env={"HUMANBELL_HOME": folder, "PYTHONUTF8": "1"},
            )
            async with stdio_client(server) as streams, ClientSession(*streams) as session:
                await session.initialize()
                names = {tool.name for tool in (await session.list_tools()).tools}
                self.assertEqual(
                    names,
                    {
                        "human_ready",
                        "humancall",
                        "support_human",
                        "call_human",
                        "human_status",
                        "wait_for_human",
                        "return_to_human",
                        "cancel_call",
                        "start_project",
                        "project_status",
                        "record_step",
                        "cancel_project",
                    },
                )

                async def tool(tool_name, **kw):
                    result = await session.call_tool(tool_name, kw)
                    self.assertFalse(result.isError, result.content)
                    return json.loads(result.content[0].text)

                self.assertTrue((await tool("human_ready"))["inbox_recently_seen"])
                visit = await tool(
                    "humancall",
                    action="与场地方谈档期和报价",
                    why="需要本人谈判",
                    brief="先问全包价格，再问可否试场。",
                    expect="可用日期、总价和附加费用",
                    next_step="按真实报价重算预算。",
                    pocket="总价、档期、试场",
                    request_key="talk",
                )
                aid = visit["id"]
                self.assertEqual(visit["kind"], "activity")
                store.act(aid, 1, "waiting", "对接人明天回电")
                state = await tool("wait_for_human", call_id=aid, timeout=3, after_revision=1)
                self.assertEqual(state["phase"], "waiting_external")
                self.assertFalse(state["terminal"])
                store.act(aid, state["revision"], "question", "报价不含音响，该追问什么？")
                state = await tool("human_status", call_id=aid)
                help_reply = await tool(
                    "support_human",
                    call_id=aid,
                    question_id=state["question_id"],
                    advice="请对方分别列出设备租金和技术服务费。",
                )
                self.assertEqual(help_reply["phase"], "assisted")
                self.assertIsNone(help_reply["human_reply"])
                store.act(
                    aid,
                    help_reply["revision"],
                    "reply",
                    "周六场租 800，设备另加 100，技术服务已含。",
                )
                result = await tool("human_status", call_id=aid)
                self.assertIn("设备另加", result["human_reply"])
                self.assertEqual(len(result["updates"]), 3)
                result = await tool("return_to_human", call_id=aid, result="已更新场地预算为 900。")
                self.assertEqual(result["phase"], "returned")
                req = {
                    "action": "试试这盏灯有几种光色",
                    "why": "文案里只写真实观察",
                    "expect": "看到了哪几种光？",
                    "next_step": "我来写文案",
                    "seconds": 30,
                    "tiny_action": "只按一下开关",
                    "tiny_expect": "亮了吗？",
                    "tiny_options": ["亮了", "没亮"],
                    "request_key": "stdio-lamp",
                }
                result = await tool("call_human", **req)
                cid = result["id"]
                self.assertTrue(result["created"])
                self.assertFalse((await tool("call_human", **req))["created"])
                self.assertFalse((await tool("human_status", call_id=cid))["terminal"])

                async def respond():
                    await asyncio.sleep(0.25)
                    smaller = store.act(cid, 1, "shrink")
                    store.act(cid, smaller["revision"], "reply", "亮了，暖黄光")

                reply, _ = await asyncio.gather(
                    tool("wait_for_human", call_id=cid, timeout=5), respond()
                )
                self.assertEqual(reply["mode"], "tiny")
                self.assertEqual(reply["human_reply"], "亮了，暖黄光")
                await tool("return_to_human", call_id=cid, result="能亮，其他档位还没试。")
                self.assertEqual(store.get(cid)["receipt"], "能亮，其他档位还没试。")
                second = await tool("call_human", **(req | {"request_key": "another-lamp"}))
                self.assertEqual(
                    (await tool("cancel_call", call_id=second["id"]))["status"], "cancelled"
                )
                # A dependency graph, two calls, work while waiting, and resuming by ID.
                nodes = [
                    {"id": i, "owner": who, "title": i, "after": after}
                    for i, who, after in (
                        ("prep", "ai", []),
                        ("choose", "human", ["prep"]),
                        ("parallel", "ai", ["prep"]),
                        ("edit", "ai", ["choose"]),
                        ("review", "human", ["edit"]),
                        ("final", "ai", ["parallel", "review"]),
                    )
                ]
                project = await tool(
                    "start_project",
                    name="短片交付",
                    goal="按真实反馈推进",
                    steps=nodes,
                    project_key="proof",
                )
                pid = project["id"]
                await tool("record_step", project_id=pid, step_id="prep", result="有两个开场。")
                first = await tool(
                    "call_human",
                    action="看两句开场白",
                    expect="A 还是 B？",
                    why="了解你的说话习惯。",
                    next_step="我调整开场。",
                    project_id=pid,
                    step_id="choose",
                    context="两版都准备好了。",
                    request_key="proof-choice",
                    options=["A", "B"],
                )
                self.assertEqual(first["project_name"], "短片交付")
                self.assertEqual(first["context"], "两版都准备好了。")
                await tool(
                    "record_step", project_id=pid, step_id="parallel", result="字幕检查通过。"
                )
                not_ready = await session.call_tool(
                    "record_step", {"project_id": pid, "step_id": "edit", "result": "猜测选项"}
                )
                self.assertTrue(not_ready.isError)
                store.act(first["id"], 1, "reply", "B")
                state = await tool("project_status", project_id=pid)
                self.assertEqual(state["needs_follow_up"], ["choose"])
                self.assertEqual(state["steps"][1]["human_reply"], "B")
                self.assertTrue(store.get(first["id"])["read_by_agent_at"])
                await tool("return_to_human", call_id=first["id"], result="已采用 B。")
                await tool("record_step", project_id=pid, step_id="edit", result="片头 B 已导出。")
                last = await tool(
                    "call_human",
                    action="听片头",
                    expect="能不能听清？",
                    why="真实回放才知道。",
                    next_step="我准备发布包。",
                    project_id=pid,
                    step_id="review",
                    request_key="proof-review",
                )
                store.act(last["id"], 1, "block", "现场无法播放")
                read = await tool("wait_for_human", call_id=last["id"], timeout=1)
                self.assertEqual(read["status"], "blocked")
                self.assertTrue(read["read_by_agent_at"])
                await tool("return_to_human", call_id=last["id"], result="我先准备无声版。")
                await tool(
                    "record_step",
                    project_id=pid,
                    step_id="review",
                    result="听感待确认。",
                    adapted=True,
                )
                out = await tool(
                    "record_step", project_id=pid, step_id="final", result="无声版交付。"
                )
                self.assertEqual(out["status"], "completed_with_gaps")
                draft = await tool("start_project", name="待撤回", goal="草稿", steps=nodes)
                self.assertEqual(
                    (await tool("cancel_project", project_id=draft["id"]))["status"], "cancelled"
                )
