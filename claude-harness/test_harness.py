"""Unit tests for harness.py: no model, Docker or Claude Code needed."""

import asyncio
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import harness


class Session:
  workdir = "/task"

  def __init__(self, servers=()):
    self.directory = tempfile.mkdtemp(prefix="ple-engineering-", dir="/tmp")
    self.mcp_servers = list(servers)
    self.final_message = ""
    self.logs = []

  def time_left(self):
    return 3600

  async def exec(self, command):
    return {"exit_code": 0, "output": self.directory + "\n"}

  async def write_file(self, path, content):
    Path(path).write_bytes(content)

  async def log(self, message):
    self.logs.append(message)


class Relay:
  url = "http://127.0.0.1:1/token"

  def mcp_url(self, name):
    return f"{self.url}/mcp/{name}/"


def run_events(events):
  session = Session()
  run = harness.Run(session)

  async def feed():
    for event in events:
      await run.on_event(event)

  asyncio.run(feed())
  shutil.rmtree(session.directory)
  return session, run


def assistant(content, model="claude-opus-5-5", mid="m1", usage=None):
  return {
      "type": "assistant",
      "session_id": "s1",
      "message": {
          "id": mid,
          "model": model,
          "content": content,
          "usage": usage or {},
      },
  }


class RunTests(unittest.TestCase):

  def test_result_is_final_answer_and_usage(self):
    usage = {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_read_input_tokens": 100,
        "cache_creation_input_tokens": 20,
    }
    session, run = run_events([
        assistant([{"type": "tool_use", "name": "mcp__task__shell",
                    "input": {"command": "ls"}}]),
        assistant([{"type": "text", "text": "draft"}], mid="m2"),
        {"type": "result", "subtype": "success", "is_error": False,
         "result": "Wrote /task/out.md", "usage": usage, "session_id": "s1"},
    ])
    self.assertEqual(session.final_message, "Wrote /task/out.md")
    self.assertFalse(run.failed())
    self.assertEqual(run.session_id, "s1")
    self.assertEqual(run.tools["mcp__task__shell"], 1)
    self.assertEqual(run.totals()["cache_read_input_tokens"], 100)

  def test_synthetic_error_is_not_an_answer(self):
    session, run = run_events([
        assistant([{"type": "text", "text": "API Error: 429"}],
                  model="<synthetic>"),
        {"type": "result", "subtype": "success", "is_error": True,
         "result": "API Error: 429", "usage": {}},
    ])
    self.assertEqual(session.final_message, "")
    self.assertEqual(run.replies, 0)
    self.assertTrue(run.failed())

  def test_stopped_run_keeps_latest_text_and_sums_message_usage(self):
    session, run = run_events([
        assistant([{"type": "text", "text": "first"}], mid="a",
                  usage={"input_tokens": 1, "output_tokens": 2}),
        assistant([{"type": "text", "text": "second"}], mid="b",
                  usage={"input_tokens": 3, "output_tokens": 4}),
    ])
    self.assertEqual(session.final_message, "second")
    self.assertTrue(run.failed())
    self.assertEqual(run.totals(), {"input_tokens": 4, "output_tokens": 6})


class ConfigTests(unittest.TestCase):

  def test_task_servers_are_proxied_and_bridge_name_is_free(self):
    session = Session([
        {"name": "task", "url": "http://127.0.0.1:8000/mcp/"},
        {"name": "cad.v2", "url": "http://127.0.0.1:8001/mcp/"},
    ])
    self.addCleanup(shutil.rmtree, session.directory)

    async def count(_session, _url):
      return 7

    with mock.patch.object(harness, "tool_count", count):
      config, bridge, apps = asyncio.run(harness.mcp_config(session, Relay()))
    servers = config["mcpServers"]
    self.assertEqual(bridge, "task2")
    self.assertEqual(servers["task2"]["type"], "stdio")
    self.assertEqual(servers["task"]["url"], Relay().mcp_url("task"))
    self.assertEqual(servers["cad_v2"]["url"], Relay().mcp_url("cad.v2"))
    self.assertEqual(len(apps), 2)

  def test_argv_turns_off_builtin_tools(self):
    args = harness.argv("claude-opus-5-5", Path("/x/mcp.json"), "prompt")
    self.assertEqual(args[args.index("--tools") + 1], "")
    self.assertIn("--strict-mcp-config", args)
    self.assertNotIn("--resume", args)
    resumed = harness.argv("m", Path("/x"), "p", resume="s1")
    self.assertEqual(resumed[-2:], ["--resume", "s1"])

  def test_every_model_slot_is_the_declared_model(self):
    with mock.patch.dict(os.environ, {"MODEL_NAME": "claude-opus-5-5",
                                      "ANTHROPIC_BASE_URL": "http://gw"}):
      env = harness.model_env()
    self.assertEqual(set(env.values()), {"claude-opus-5-5"})

  def test_prompt_names_bridge_tools_and_workflow_helper(self):
    session = Session()
    self.addCleanup(shutil.rmtree, session.directory)
    path = asyncio.run(harness.install_workflow(session))
    self.assertTrue(Path(path).is_file())
    prompt = harness.system_prompt(session, "task", [], path)
    self.assertIn("mcp__task__shell", prompt)
    self.assertIn(path, prompt)
    self.assertIn("Do not consult", prompt)


if __name__ == "__main__":
  unittest.main()
