# Consigna para la RTX 3050 6 GB

Este repo contiene el **adaptador v2** de Forge30XX para Qwen3.5-4B. No es el
default: v1 sigue en `SebasAstreaYah/qwen3.5-4b-forge-lora`.

## Qué descargar

- Base: `Qwen/Qwen3.5-4B` en GGUF **Q4_K_M** (~2.6 GB). Si usas el fork del
  proyecto, `models/Qwen3.5-4B-Q4_K_M.gguf`.
- Adaptador: `forge30xx-qwen3.5-4b-tool-calling-adapter-v2-f16.gguf` (41 MB).
- Verifica con `sha256sum -c SHA256SUMS`.

## Cómo arrancar en 6 GB

Primera opción, contexto 16K y KV q8_0:

```bash
llama-server \
  -m Qwen3.5-4B-Q4_K_M.gguf \
  --lora forge30xx-qwen3.5-4b-tool-calling-adapter-v2-f16.gguf \
  -c 16384 -ngl 99 -fa on -np 1 --reasoning off \
  -ctk q8_0 -ctv q8_0 --port 8080
```

Con `llama-cpp-turboquant` puedes subir a 32K:

```bash
llama-server \
  -m models/Qwen3.5-4B-Q4_K_M.gguf \
  --lora forge30xx-qwen3.5-4b-tool-calling-adapter-v2-f16.gguf \
  -c 32768 -ngl 99 -fa on -np 1 --reasoning off \
  -ctk turbo2 -ctv turbo2 --port 8080
```

Si hay OOM: baja a `-c 16384`; si sigue, prueba `-ngl 28`. No uses `-np` > 1.

## Cómo hablarle

El adaptador espera el system prompt del dataset: lista de tools como objetos
JSON, una por línea. Las tools son `read_file`, `edit_file`, `create_file`,
`delete_file`, `search_web` y `run_shell`.

- Mientras trabaja, el assistant emite `{"name": "<tool>", "arguments": {...}}`.
- Después de un resultado de tool, v2 puede responder en prosa.
- Si aplicas la gramática GBNF `tool_calls.gbnf`, **no la apliques al turno
  final** o el modelo quedará obligado a emitir otro tool-call.

## Qué se midió

- RF-08: 100% sin gramática y 100% con gramática (30 prompts, umbral 90%).
- Perplejidad: 1.7289 frente a 1.8914 de v1.
- `eval_loss`: 0.0230 frente a 0.0247 de v1.
- Entrenamiento: 1 425 pasos, 64 min 41 s, pico 4 170 MiB.

## Limitaciones que debes asumir

- La recuperación activa es **parcial**: si una tool falla, v2 reconoce el
  error, pero no siempre reintenta. El bucle del agente debe forzar el
  reintento y decidir la siguiente acción.
- No hay razonamiento explícito ni ejecución real de tools en el dataset.
- El adaptador se entrenó con `max_seq_len=2048`; 16K/32K de inferencia no se
  validaron más allá de RF-08.
- No lo pongas como default de producción sin una evaluación adicional.

## Si algo falla

Adjunta en el informe:

1. Comando exacto de `llama-server`.
2. Salida de `nvidia-smi` al arrancar.
3. Primer error de `llama-server` (no recortes el stack).
4. Un prompt de ejemplo y la respuesta completa.

Repo del adaptador:
`https://huggingface.co/SebasAstreaYah/qwen3.5-4b-forge-lora-v2`
