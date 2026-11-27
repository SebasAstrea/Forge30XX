# Datasets de tool-calling v1 y v2: composición, evaluación y límites

Documento de referencia de `forge-tool-calling-dataset-v1` (publicado) y
`artifacts/dataset-v2` (local, no publicado; su adaptador sí está en HF). Cubre RF-03,
RF-08 y ADR-0012: qué contiene cada corpus, cómo se reproduce, qué se puede
medir y qué no.

**Alcance:** solo corpus propio. No se evalúa ni se usa ningún corpus externo.

**Estado:** v1 está publicado y es el que usa el adaptador A por defecto. v2 se
generó y se entrenó localmente el 2026-11-27; el dataset **no se ha publicado**,
pero el adaptador v2 sí está en
[`SebasAstreaYah/qwen3.5-4b-forge-lora-v2`](https://huggingface.co/SebasAstreaYah/qwen3.5-4b-forge-lora-v2).

## 1. Resumen

| Dimensión | v1 (publicado) | v2 (dataset local; adaptador publicado) |
|---|---|---|
| Filas | 9 000 | 12 000 |
| Split | 8 550 train / 450 eval | 11 400 train / 600 eval |
| Semilla | 42 | 42 |
| Glaive v2 | 6 000 | 6 000 |
| Sintético básico | 3 000 | 3 000 |
| Sintético agéntico | — | 3 000 (1 500 multi-turno + 1 500 recuperación) |
| Formato | `messages` + `source` | `messages` + `source`, con rol `tool` |
| Licencia | Apache-2.0 | Apache-2.0 |
| Manifest | `artifacts/dataset-v1/manifest.json` | `artifacts/dataset-v2/manifest.json` |
| Publicación | `SebasAstreaYah/forge-tool-calling-dataset-v1` | No publicada |

## 2. Composición de v1

| Origen | Filas | Notas |
|---|---:|---|
| [Glaive Function Calling v2](https://huggingface.co/datasets/glaiveai/glaive-function-calling-v2) | 6 000 | Muestreo con semilla 42; licencia Apache-2.0 |
| Sintético de Forge30XX | 3 000 | Plantillas de tools y argumentos; semilla 42 |
| **Total** | **9 000** | 8 550 train / 450 eval |

Cada fila tiene este esquema:

```json
{
  "messages": [
    {"role": "system", "content": "Eres un agente de codificación..."},
    {"role": "user", "content": "Lee src/main.rs y dime qué hace main"},
    {"role": "assistant", "content": "{\"name\": \"read_file\", \"arguments\": {\"path\": \"src/main.rs\"}}"}
  ],
  "source": "synthetic"
}
```

El *system prompt* incluye las tools disponibles como JSON (nombre, descripción
y parámetros). En v1 el asistente responde **solo** con un tool-call JSON; no
hay turnos de respuesta final en prosa.

## 3. Tamaño y diversidad de v1

Medición sobre `train.jsonl` + `eval.jsonl` (9 000 registros). Los tokens son
una estimación `caracteres / 4`, no un conteo de tokenizer:

| Métrica | Valor |
|---|---:|
| Caracteres totales | 8 818 976 |
| Tokens estimados | ~2 204 744 |
| System | 7 428 626 chars (~1 857 156 tok, **84.2%**) |
| User | 575 002 chars (~143 750 tok) |
| Assistant | 815 348 chars (~203 837 tok) |
| Sin system | 1 390 350 chars (~347 588 tok) |
| System prompts únicos | 4 072 |
| User prompts únicos | 5 062 |
| Tool-calls únicas | 4 365 |

Lectura: el 84.2% de los tokens es *system prompt*. El corpus tiene 9 000 filas,
pero solo 5 062 prompts de usuario únicos y 4 365 tool-calls únicas; hay
~3 938 prompts de usuario repetidos. Es un corpus de tool-calling de un solo
turno, no una colección de trayectorias agénticas.

## 4. Reproducibilidad de v1

`manifest.json` registra la fecha, la semilla, el SHA-256 de la entrada y los
SHA-256 de las salidas:

| Campo | Valor |
|---|---|
| `created` | `2026-11-09T16:19:59+00:00` |
| `seed` | `42` |
| `inputs.glaive.sha256` | `e9b5d671812b5ca2fbd7b625a37d5c99a19576c37252cdc806defe256aea6dad` |
| `outputs.train.jsonl.rows` | `8 550` |
| `outputs.train.jsonl.sha256` | `04c675a3aaba2dfedef0df5ba889c50551eba6cfa07d774bbb9140409c058145` |
| `outputs.eval.jsonl.rows` | `450` |
| `outputs.eval.jsonl.sha256` | `62d216aa20f7a2addcf747b67e298454a9de420a1cbb75137086e1ee6df1e6aa` |

Regeneración:

```bash
make dataset GLAIVE=/ruta/a/glaive-v2.json
cd artifacts/dataset-v1
sha256sum train.jsonl eval.jsonl
```

Los hashes deben coincidir con `manifest.json`. La construcción es determinista
con la misma semilla y la misma entrada.

## 5. Evaluación de v1

### 5.1 Protocolo

- **Held-out RF-08:** los 30 prompts de `orchestrator/tests/rf08_tool_calls.rs`
  quedan fuera de train y eval.
- **Validez de esquema:** parseo estricto del JSON del asistente.
- **Validez de tool-call:** nombre y argumentos compatibles con
  `grammars/tool_calls.gbnf`.
- **Tasa de parseo:** porcentaje de turnos con tool-call parseable.
- **Pérdida/perplejidad:** 450 filas de `eval.jsonl`.
- **No se miden** métricas de agente (tests passing, recuperación tras fallo,
  pasos hasta verde): v1 no contiene trayectorias multi-turno ni resultados de
  tools.

### 5.2 Resultados RF-08 (Qwen3.5-4B, perfil A)

| Modelo | Sin gramática | Con gramática |
|---|---:|---:|
| Base Q4_K_M | 57% | 100% |
| Base + adaptador A | **100%** | **100%** |
| Fusionado Q4_K_M | **100%** | **100%** |

Fuente: [`docs/training.md`](training.md). Umbral RF-08: ≥90% en perfil A y
≥95% en perfil B. El adaptador A cumple sin gramática.

## 6. Dataset v2 (candidato local; adaptador v2 publicado)

v2 conserva Glaive y el sintético básico de v1 y añade 3 000 ejemplos
agénticos generados con plantillas propias. No usa datos externos nuevos.

| Origen | Filas | Notas |
|---|---:|---|
| Glaive Function Calling v2 | 6 000 | Igual que v1 |
| Sintético básico | 3 000 | Igual que v1 |
| Sintético multi-turno | 1 500 | Tool-call, resultado de tool y respuesta final en prosa |
| Sintético de recuperación | 1 500 | Tool-call fallida/rechazada, reintento corregido y respuesta final |
| **Total** | **12 000** | 11 400 train / 600 eval |

Los ejemplos agénticos usan el rol `tool` para los resultados y un turno final
`assistant` en prosa. La recuperación se practica con fallos de tool (archivo
inexistente, suite que falla), no con tool-calls malformadas.

### 6.1 Tamaño y diversidad de v2

| Métrica | Valor |
|---|---:|
| Caracteres totales | 13 882 086 |
| Tokens estimados | ~3 470 522 |
| System | 11 502 626 chars (~2 875 657 tok, **82.9%**) |
| User | 762 478 chars (~190 620 tok) |
| Assistant | 1 401 050 chars (~350 263 tok) |
| Tool | 215 932 chars (~53 983 tok) |
| Sin system | 2 379 460 chars (~594 865 tok) |
| System prompts únicos | 4 072 |
| User prompts únicos | 8 062 |
| Tool-calls totales | 13 500 |
| Tool-calls únicas | 6 460 |
| Prompts de usuario repetidos | ~3 938 |
| Turnos assistant / tool | 16 500 / 4 500 |

Longitud por fila medida con el tokenizer real de `unsloth/Qwen3.5-4B`
(`revision 3764fa36…`, `apply_chat_template`): train mediana 415 tokens, p95
540, máximo 670; eval mediana 319, p95 540, máximo 578. **Ninguna de las 12 000
filas supera `max_seq_len = 2048`** y el rol `tool` se renderiza sin errores.
La estimación `chars / 4` daba ~474 tokens de máximo, pero el tokenizer real
llega a 670: la estimación no era conservadora. Aun así, 670 queda lejos de
2048. En caracteres, la mediana es 1 436 y el máximo 1 895.

### 6.2 Reproducibilidad de v2

| Campo | Valor |
|---|---|
| `created` | `2026-11-27T15:55:29+00:00` |
| `seed` | `42` |
| `inputs.glaive.sha256` | `e9b5d671812b5ca2fbd7b625a37d5c99a19576c37252cdc806defe256aea6dad` |
| `outputs.train.jsonl.rows` | `11 400` |
| `outputs.train.jsonl.sha256` | `93872b6b5e52c595706f65a18bba0f77f2eb9e17946800c0a65691f26eb4e6ad` |
| `outputs.eval.jsonl.rows` | `600` |
| `outputs.eval.jsonl.sha256` | `28c3c80c82d08299087a43c630d72985990229739ac77e6507c139c6c6ae6300` |

Regeneración:

```bash
make dataset-v2 GLAIVE=/ruta/a/glaive-v2.json
cd artifacts/dataset-v2
sha256sum train.jsonl eval.jsonl
```

La generación es determinista con la misma semilla y la misma entrada. Los
tests de `python/forge_ml/test_synthetic_agentic.py` cubren determinismo,
unicidad de prompts, split exacto 50/50, rol `tool`, prosa final, coincidencia
de idioma entre prompt y respuesta, validez de tool-calls, allowlist de
`run_shell` y ausencia de los 30 prompts RF-08.

### 6.3 Resultados del adaptador v2

Adaptador A (`artifacts/lora/A-20261127T161802Z`), misma receta que v1
(Qwen3.5-4B, r=16, 1 época, `max_seq_len=2048`):

| Métrica | v1 | v2 |
|---|---:|---:|
| Filas de entrenamiento | 8 550 | 11 400 |
| Pasos | 1 069 | 1 425 |
| Pérdida de entrenamiento | 0.0358 | 0.0388 |
| Pérdida de evaluación | 0.0247 | **0.0230** |
| Tiempo | 43 min 9 s | 64 min 41 s |
| Pico de VRAM | 4 130 MiB | 4 170 MiB |
| RF-08 sin / con gramática | 100% / 100% | **100% / 100%** |
| PPL en eval v2 | 1.8914 ± 0.0323 | **1.7289 ± 0.0262** |

La perplejidad se midió sobre los 840 turnos `assistant` de
`artifacts/dataset-v2/eval.jsonl` con el GGUF base Q4_K_M y contexto 2048.
v2 mejora la pérdida de evaluación un 6.8% y la PPL un 8.6% sin perder RF-08.

En cuatro casos cualitativos multi-turno/recuperación, v2 usa el resultado de
`read_file` y `edit_file` y responde en prosa. En los dos casos de recuperación
reconoce el fallo, pero suele responder en prosa en vez de reintentar la tool;
v1 repetía la tool-call sin usar el resultado. Es una mejora parcial: falta
reforzar la recuperación activa.

### 6.4 Qué añade y qué falta

Añade señal que v1 no tenía:

- Turnos finales en prosa para S6.
- Resultados de tools en el contexto.
- Conversaciones multi-turno.
- Recuperación tras fallo o rechazo de una tool.

Falta antes de publicar:

- Revisar manualmente una muestra más amplia de los ejemplos agénticos.
- Reforzar los ejemplos de recuperación para que el modelo reintente la tool,
  no solo describa el fallo.
- Actualizar tarjeta, `SHA256SUMS` y CHANGELOG si se publica.

## 7. Límites conocidos

### v1

- El 84.2% de los tokens es *system prompt*; el contenido útil por fila es
  menor de lo que sugiere el total.
- Solo 5 062 prompts de usuario únicos para 9 000 filas; hay repetición.
- No hay turnos finales en prosa (limitación para S6, ADR-0012).
- No hay resultados de tools, multi-turno, errores ni recuperación.
- El split de evaluación tiene 450 filas; no sustituye un benchmark de agente.
- El test unitario de RF-08 cubre la generación sintética; el split final se
  verificó empíricamente (0 coincidencias), pero falta un test que lo compruebe
  sobre `train.jsonl`/`eval.jsonl`.

### v2

- El 82.9% de los tokens sigue siendo *system prompt*.
- 8 062 prompts de usuario únicos para 12 000 filas; los 3 938 repetidos son
  sobre todo de Glaive.
- Los ejemplos agénticos son plantillas propias, no trazas reales de
  Forge30XX; la variedad es menor que la de un log de sesiones.
- El split de evaluación tiene 600 filas; sigue sin ser un benchmark de agente.
- El dataset v2 no se publicó; el adaptador v2 sí está en Hugging Face. La
  recuperación activa es parcial: reconoce el fallo pero a menudo responde en
  prosa en vez de reintentar la tool.
- La representación del rol `tool` se validó con la plantilla de Qwen3.5-4B;
  otros modelos base pueden requerir revisión.

## 8. Siguiente fase

El dataset v2 está local y no altera v1; su adaptador ya está publicado. Las
decisiones pendientes son del PO:

1. **Publicar el dataset v2** como repositorio o revisión nueva, sin sobrescribir v1.
2. **Cambiar el dataset de entrenamiento** de `forge.config.toml` a v2 (ahora
   sigue apuntando a v1).
3. **Reforzar la recuperación** con más ejemplos antes de publicar métricas de
   agente; el adaptador actual reconoce el fallo pero no siempre reintenta.

Mientras no haya aprobación explícita:

- v1 sigue siendo el corpus publicado y el dataset por defecto.
- No se publica el dataset v2; el adaptador v2 sí está en Hugging Face.
- Los 30 prompts RF-08 siguen fuera de train y eval.
- Se mantiene el split 95/5 y la semilla 42.

## 9. Referencias

- `docs/adr/0012-dataset-qlora-tool-calling.md`
- `docs/adr/0014-qlora-solo-perfil-a.md`
- `docs/training.md`
- `docs/SDD.md` (RF-03, RF-08)
- `python/forge_ml/dataset.py`
- `python/forge_ml/synthetic.py`
- `python/forge_ml/synthetic_agentic.py`
- `python/forge_ml/test_dataset.py`
- `python/forge_ml/test_synthetic_agentic.py`
- `orchestrator/tests/rf08_tool_calls.rs`
- `artifacts/dataset-v1/manifest.json`
- `artifacts/dataset-v2/manifest.json`
