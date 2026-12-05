"""
Offline conversation through a local Ollama model, and the Linux/macOS
branches of the process helpers. No real model, app, lock or power command
runs: a fake Ollama server answers, and subprocess is stubbed.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from jarvis.core import llm, safe_exec


# ── A fake Ollama ────────────────────────────────────────────────────────────

class _FakeOllama(BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _FakeOllama.requests.append((self.path, body))
        reply = json.dumps({"message": {"role": "assistant", "content": " Paris, sir. "}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args):
        pass


@pytest.fixture
def ollama(monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), _FakeOllama)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    _FakeOllama.requests = []
    monkeypatch.setattr(llm, "LOCAL_LLM_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("JARVIS_LOCAL_LLM", "llama3.2:3b")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    yield _FakeOllama
    server.shutdown()


def test_local_model_is_opt_in(monkeypatch):
    monkeypatch.delenv("JARVIS_LOCAL_LLM", raising=False)
    assert not llm.local_llm_enabled()
    assert llm.ask_local("hello") is None


def test_local_model_answers_without_a_cloud_key(ollama):
    assert llm.any_llm_available()
    assert llm.ask_gemini("capital of france?") == "Paris, sir."
    path, body = ollama.requests[-1]
    assert path == "/api/chat" and body["model"] == "llama3.2:3b" and body["stream"] is False
    assert body["messages"][0]["role"] == "system" and body["messages"][1]["content"] == "capital of france?"


def test_local_model_is_the_fallback_when_the_cloud_fails(ollama, monkeypatch):
    monkeypatch.setattr(llm, "_ask_cloud", lambda *a: None)   # offline / outage / quota
    assert llm.ask_gemini("capital of france?") == "Paris, sir."


def test_cloud_answer_wins_when_available(ollama, monkeypatch):
    monkeypatch.setattr(llm, "_ask_cloud", lambda *a: "From Gemini.")
    assert llm.ask_gemini("hi") == "From Gemini." and not ollama.requests


def test_screen_questions_never_go_to_the_text_only_local_model(ollama, monkeypatch):
    monkeypatch.setattr(llm, "_ask_cloud", lambda *a: None)
    assert llm.ask_gemini("what's on my screen", images=[b"png"]) is None and not ollama.requests


def test_local_model_not_running(monkeypatch):
    monkeypatch.setenv("JARVIS_LOCAL_LLM", "llama3.2:3b")
    monkeypatch.setattr(llm, "LOCAL_LLM_URL", "http://127.0.0.1:9")   # nothing listens there
    assert llm.ask_local("hello") is None


def test_knowledge_layer_uses_the_local_model(ollama, monkeypatch):
    for key in ("GROQ_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    from jarvis.core.knowledge import KnowledgeLayer
    k = KnowledgeLayer.__new__(KnowledgeLayer)
    k.groq_key = k.openrouter_key = k.gemini_key = None
    assert k._generate_response("You are JARVIS.", "capital of france?") == "Paris, sir."


# ── Linux / macOS process helpers ────────────────────────────────────────────

@pytest.fixture
def calls(monkeypatch):
    log = []

    class _Done:
        returncode = 0

    monkeypatch.setattr(safe_exec.subprocess, "Popen", lambda cmd, **k: log.append(cmd))
    monkeypatch.setattr(safe_exec.subprocess, "run", lambda cmd, **k: log.append(cmd) or _Done())
    return log


def _platform(monkeypatch, name):
    monkeypatch.setattr(safe_exec, "IS_WINDOWS", name == "windows")
    monkeypatch.setattr(safe_exec, "IS_MAC", name == "mac")


def test_linux_helpers(monkeypatch, calls):
    _platform(monkeypatch, "linux")
    monkeypatch.setattr(safe_exec.shutil, "which", lambda n: f"/usr/bin/{n}" if n == "firefox" else None)
    safe_exec.start_app("firefox")
    safe_exec.start_app("Visual Studio Code")
    assert safe_exec.kill_process("firefox.exe")
    assert safe_exec.lock_workstation()
    safe_exec.open_path("/home/me/notes.txt")
    assert calls == [["/usr/bin/firefox"], ["gtk-launch", "visual-studio-code"], ["pkill", "-i", "-x", "firefox"],
                     ["loginctl", "lock-session"], ["xdg-open", "/home/me/notes.txt"]]
    assert safe_exec.power_command("sleep") == ["systemctl", "suspend"]
    assert safe_exec.power_command("shutdown") == ["systemctl", "poweroff"]


def test_mac_helpers(monkeypatch, calls):
    _platform(monkeypatch, "mac")
    safe_exec.start_app("Safari")
    safe_exec.open_path("https://example.com")
    assert calls == [["open", "-a", "Safari"], ["open", "https://example.com"]]
    assert safe_exec.power_command("sleep") == ["pmset", "sleepnow"]


def test_unsafe_names_are_refused_on_every_platform(monkeypatch, calls):
    for name in ("linux", "mac", "windows"):
        _platform(monkeypatch, name)
        with pytest.raises(ValueError):
            safe_exec.start_app("chrome; rm -rf ~")
        with pytest.raises(ValueError):
            safe_exec.kill_process("x && y")
    assert calls == []
