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
                        "call_human",
                        "human_status",
                        "wait_for_human",
                        "return_to_human",
                        "cancel_call",
                    },
                )

                async def tool(name, **kw):
                    result = await session.call_tool(name, kw)
                    self.assertFalse(result.isError, result.content)
                    return json.loads(result.content[0].text)

                self.assertTrue((await tool("human_ready"))["inbox_recently_seen"])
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
