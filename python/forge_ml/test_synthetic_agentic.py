"""Tests del sintético agéntico de Forge30XX (fase 2, dataset v2)."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

import pytest

from forge_ml.synthetic_agentic import generate_agentic
from forge_ml.toolcall_format import Example, is_grammar_safe

_RF08 = Path(__file__).resolve().parents[2] / "orchestrator" / "tests" / "rf08_tool_calls.rs"
_ALLOW = {"ls", "cat", "grep", "find", "git", "cargo", "npm", "python"}
_EN_USER = ("Open ", "Look at ", "Change ", "In ", "Check ", "Run ")
_ES_USER = ("Revisa ", "Mira ", "En ", "Abre ", "Ejecuta ", "Cambia ")
_EN_FINAL = (
    "I reviewed ",
    " contains ",
    "The file ",
    "Changed ",
    "Done: ",
    "Confirmed: ",
    " did not exist",
    " was missing",
    "I created ",
    "The full suite",
    "The failure",
)
_ES_FINAL = (
    "He revisado ",
    " contiene ",
    "El archivo ",
    "He cambiado ",
    "Listo: ",
    "Confirmado: ",
    "No existía ",
    " no existía",
    "Creé ",
    "La suite",
    "El fallo",
)


def _rf08_prompts() -> list[str]:
    block = _RF08.read_text(encoding="utf-8").split("const PROMPTS")[1].split("];")[0]
    return [json.loads(f'"{m}"') for m in re.findall(r'^\s*"((?:[^"\\]|\\.)*)",', block, re.M)]


def _tool_calls(example: Example) -> list[dict[str, object]]:
    calls: list[dict[str, object]] = []
    for message in example.messages:
        if message["role"] != "assistant":
            continue
        try:
            parsed = json.loads(message["content"])
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and set(parsed) == {"name", "arguments"}:
            calls.append(parsed)
    return calls


def test_agentic_is_deterministic_and_unique() -> None:
    a = generate_agentic(200, random.Random(7))
    b = generate_agentic(200, random.Random(7))
    assert a == b
    assert len({e.messages[1]["content"] for e in a}) == 200
    assert {e.source for e in a} == {"synthetic_multiturn", "synthetic_recovery"}


def test_agentic_keeps_an_exact_half_split() -> None:
    examples = generate_agentic(1000, random.Random(5))
    multiturn = sum(e.source == "synthetic_multiturn" for e in examples)
    recovery = sum(e.source == "synthetic_recovery" for e in examples)
    assert (multiturn, recovery) == (500, 500)


def test_agentic_has_tool_results_and_final_prose() -> None:
    for example in generate_agentic(200, random.Random(1)):
        roles = [m["role"] for m in example.messages]
        assert roles[:2] == ["system", "user"]
        assert "tool" in roles
        assert roles[-1] == "assistant"
        assert _tool_calls(example)
        with pytest.raises(json.JSONDecodeError):
            json.loads(example.messages[-1]["content"])


def test_agentic_final_prose_matches_user_language() -> None:
    checked = {"synthetic_multiturn": 0, "synthetic_recovery": 0}
    for example in generate_agentic(400, random.Random(11)):
        user = example.messages[1]["content"]
        final = example.messages[-1]["content"]
        if user.startswith(_EN_USER):
            assert any(m in final for m in _EN_FINAL), (user, final)
            checked[example.source] += 1
        elif user.startswith(_ES_USER) or "sustituye" in user:
            assert any(m in final for m in _ES_FINAL), (user, final)
            checked[example.source] += 1
        else:
            pytest.fail(f"prompt sin idioma reconocido: {user}")
    assert all(count > 0 for count in checked.values()), checked


def test_agentic_tool_calls_are_grammar_safe_and_shell_allowed() -> None:
    for example in generate_agentic(300, random.Random(2)):
        for call in _tool_calls(example):
            name = str(call["name"])
            arguments = call["arguments"]
            assert isinstance(arguments, dict)
            assert is_grammar_safe(name, arguments)
            if name == "run_shell":
                command = arguments["command"]
                assert isinstance(command, str)
                assert command.split()[0] in _ALLOW


def test_agentic_never_contains_rf08_eval_prompts() -> None:
    prompts = _rf08_prompts()
    assert len(prompts) == 30
    generated = {e.messages[1]["content"] for e in generate_agentic(2000, random.Random(3))}
    assert generated.isdisjoint(prompts)
