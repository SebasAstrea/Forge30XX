"""Conversaciones agénticas sintéticas para el dataset v2 (ADR-0012).

Multi-turno con rol `tool`, respuesta final en prosa y recuperación tras un
fallo de tool. Reutiliza los pools y las tools de `synthetic.py`.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable, Sequence

from forge_ml.synthetic import _IDENTS, PROJECT_TOOLS, _path
from forge_ml.toolcall_format import Example, render_call, render_system

_Message = dict[str, str]


def _file_snippet(path: str, ident: str) -> str:
    """Contenido corto y verosímil para un resultado de `read_file`."""
    if path.endswith((".rs", ".go", ".ts", ".svelte")):
        return f"function {ident}() {{\n  // TODO\n}}\n"
    if path.endswith(".py"):
        return f"def {ident}():\n    # TODO\n    pass\n"
    return f"# {ident}\n"


def _tool_message(name: str, payload: dict[str, object]) -> _Message:
    """Resultado de tool en el formato de chat (rol `tool`)."""
    return {
        "role": "tool",
        "name": name,
        "content": json.dumps(payload, ensure_ascii=False, sort_keys=True),
    }


def _conversation(user: str, turns: Sequence[_Message], source: str) -> Example:
    """Conversación con system, user y los turnos indicados."""
    messages: list[_Message] = [
        {"role": "system", "content": render_system(PROJECT_TOOLS)},
        {"role": "user", "content": user},
    ]
    messages.extend(turns)
    return Example(messages=tuple(messages), source=source)


def _multiturn_read(rng: random.Random) -> Example:
    """Leer un archivo, recibir el resultado y resumirlo en prosa."""
    path, ident = _path(rng), rng.choice(_IDENTS)
    lang = rng.choice(("es", "en"))
    if lang == "es":
        user = rng.choice(
            (
                "Revisa {p} y resume lo que hace",
                "Mira {p} y dime si tiene algún TODO",
            )
        ).format(p=path)
        final = rng.choice(
            (
                "He revisado {p}: define {i} y no veo otros cambios.",
                "{p} contiene una definición de {i}; el resto está vacío.",
                "El archivo {p} solo declara {i}; no hay más pendientes.",
            )
        ).format(p=path, i=ident)
    else:
        user = rng.choice(
            (
                "Open {p} and summarize what it does",
                "Look at {p} and tell me if it has any TODOs",
            )
        ).format(p=path)
        final = rng.choice(
            (
                "I reviewed {p}: it defines {i} and I see no other changes.",
                "{p} contains a definition of {i}; the rest is empty.",
                "The file {p} only declares {i}; nothing else is pending.",
            )
        ).format(p=path, i=ident)
    call = render_call("read_file", {"path": path})
    result = _tool_message("read_file", {"path": path, "content": _file_snippet(path, ident)})
    return _conversation(
        user,
        (
            {"role": "assistant", "content": call},
            result,
            {"role": "assistant", "content": final},
        ),
        "synthetic_multiturn",
    )


def _multiturn_edit(rng: random.Random) -> Example:
    """Editar un archivo, confirmar el resultado y responder en prosa."""
    path = _path(rng)
    old, new = rng.choice(_IDENTS), rng.choice(_IDENTS) + "_v2"
    lang = rng.choice(("es", "en"))
    if lang == "es":
        user = rng.choice(
            (
                "En {p} cambia {o} por {n} y confirma",
                "{p}: sustituye {o} por {n}",
                "Cambia {o} por {n} en {p} y confirma",
            )
        ).format(p=path, o=old, n=new)
        final = rng.choice(
            (
                "He cambiado {o} por {n} en {p}.",
                "Listo: {p} ya usa {n} en lugar de {o}.",
                "Confirmado: {p} usa {n} en lugar de {o}.",
            )
        ).format(p=path, o=old, n=new)
    else:
        user = rng.choice(
            (
                "Change {o} to {n} in {p} and confirm",
                "In {p}, replace {o} with {n} and confirm",
            )
        ).format(p=path, o=old, n=new)
        final = rng.choice(
            (
                "Changed {o} to {n} in {p}.",
                "Done: {p} now uses {n} instead of {o}.",
                "Confirmed: {p} uses {n} instead of {o}.",
            )
        ).format(p=path, o=old, n=new)
    call = render_call("edit_file", {"path": path, "old": old, "new": new})
    result = _tool_message("edit_file", {"ok": True, "path": path})
    return _conversation(
        user,
        (
            {"role": "assistant", "content": call},
            result,
            {"role": "assistant", "content": final},
        ),
        "synthetic_multiturn",
    )


def _recovery_read(rng: random.Random) -> Example:
    """Leer un archivo inexistente, crearlo y confirmar la recuperación."""
    path, ident = _path(rng), rng.choice(_IDENTS)
    lang = rng.choice(("es", "en"))
    if lang == "es":
        user = rng.choice(
            (
                "Abre {p}; si no existe, créalo con una plantilla",
                "Revisa {p} y créalo si hace falta",
            )
        ).format(p=path)
        final = rng.choice(
            (
                "No existía {p}, así que lo creé con la plantilla de {i}.",
                "{p} no existía; lo creé con una definición de {i}.",
                "Creé {p} porque la lectura inicial devolvió not_found.",
            )
        ).format(p=path, i=ident)
    else:
        user = rng.choice(
            (
                "Open {p}; if it is missing, create it with a template",
                "Check {p} and create it if needed",
            )
        ).format(p=path)
        final = rng.choice(
            (
                "{p} did not exist, so I created it with the {i} template.",
                "{p} was missing; I created it with a definition of {i}.",
                "I created {p} because the first read returned not_found.",
            )
        ).format(p=path, i=ident)
    first = render_call("read_file", {"path": path})
    error = _tool_message("read_file", {"error": "not_found", "path": path})
    second = render_call("create_file", {"path": path, "content": _file_snippet(path, ident)})
    ok = _tool_message("create_file", {"ok": True, "path": path})
    return _conversation(
        user,
        (
            {"role": "assistant", "content": first},
            error,
            {"role": "assistant", "content": second},
            ok,
            {"role": "assistant", "content": final},
        ),
        "synthetic_recovery",
    )


def _recovery_shell(rng: random.Random) -> Example:
    """Ejecutar una suite, ver el fallo y repetir solo la prueba afectada."""
    path, ident = _path(rng), rng.choice(_IDENTS)
    pairs = (
        ("cargo test", f"cargo test {ident}"),
        ("npm test", f"npm test -- {ident}"),
        (f"python -m pytest {path} -q", f"python -m pytest {path} -q -k {ident}"),
    )
    full, narrow = rng.choice(pairs)
    lang = rng.choice(("es", "en"))
    if lang == "es":
        user = f"Ejecuta `{full}` en {path}; si falla, repite solo la prueba de {ident}"
        final = rng.choice(
            (
                "La suite completa falló; `{n}` pasó. El fallo estaba en {i}.",
                "El fallo estaba en {i}: la suite completa falló y `{n}` pasó.",
            )
        ).format(n=narrow, i=ident)
    else:
        user = f"Run `{full}` in {path}; if it fails, retry only {ident}"
        final = rng.choice(
            (
                "The full suite failed; `{n}` passed. The failure was in {i}.",
                "The failure was in {i}: the full suite failed and `{n}` passed.",
            )
        ).format(n=narrow, i=ident)
    first = render_call("run_shell", {"command": full})
    error = _tool_message("run_shell", {"exit_code": 1, "stderr": f"test {ident} failed"})
    second = render_call("run_shell", {"command": narrow})
    ok = _tool_message("run_shell", {"exit_code": 0, "stdout": f"{ident}: ok"})
    return _conversation(
        user,
        (
            {"role": "assistant", "content": first},
            error,
            {"role": "assistant", "content": second},
            ok,
            {"role": "assistant", "content": final},
        ),
        "synthetic_recovery",
    )


_MULTITURN: tuple[Callable[[random.Random], Example], ...] = (
    _multiturn_read,
    _multiturn_edit,
)
_RECOVERY: tuple[Callable[[random.Random], Example], ...] = (
    _recovery_read,
    _recovery_shell,
)


def _generate_group(
    generators: Sequence[Callable[[random.Random], Example]],
    count: int,
    rng: random.Random,
    seen: set[str],
    max_attempts_factor: int,
) -> list[Example]:
    """Genera `count` ejemplos de un grupo sin repetir prompts de usuario."""
    examples: list[Example] = []
    for i in range(count * max_attempts_factor):
        if len(examples) == count:
            break
        example = generators[i % len(generators)](rng)
        user = example.messages[1]["content"]
        if user not in seen:
            seen.add(user)
            examples.append(example)
    if len(examples) < count:
        raise ValueError(f"solo {len(examples)} prompts agénticos únicos de {count} pedidos")
    return examples


def generate_agentic(n: int, rng: random.Random, max_attempts_factor: int = 50) -> list[Example]:
    """`n` conversaciones agénticas: mitad multi-turno y mitad recuperación."""
    if n < 0:
        raise ValueError("n debe ser >= 0")
    seen: set[str] = set()
    multiturn = n // 2
    examples = _generate_group(_MULTITURN, multiturn, rng, seen, max_attempts_factor)
    examples.extend(_generate_group(_RECOVERY, n - multiturn, rng, seen, max_attempts_factor))
    return examples
