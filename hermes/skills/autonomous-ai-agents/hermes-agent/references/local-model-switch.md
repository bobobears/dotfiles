# Switching the main model to a local llama-server / LM Studio endpoint

For "切换到本地模型" requests. The cloud provider stays the default; only act on an explicit instruction.

## Procedure

1. **Read the model id the server actually serves** — do not trust the config's alias. Query the server's `/v1/models` endpoint and read the `id` field of each entry under `data`; llama-server reports the bare name (`qwen3.8-27b`) while the provider block often carries a quant alias (`qwen3.8-27b@q8_0`). Align every model key to the reported id — a stale alias passes `hermes config get` and only fails at request time.

   Also confirm the server unit is active and memory is free (`free -g`): a 27B-q8 needs ~30GB, and GB10 unified memory hard-hangs the whole box when a model cannot be allocated.

2. **Back up config, then set keys** — copy `~/.hermes/config.yaml` to a `config.yaml.bak-<timestamp>` sibling first; `patch`/`write_file` refuse to edit config.yaml, so:

```bash
hermes config set model.default <reported-id>
hermes config set model.provider lmstudio
hermes config set providers.lmstudio.default_model <reported-id>
```

Keep `providers.lmstudio.context_length` pinned (e.g. 65536) — local windows are small and long-context inference is slow on this hardware.

3. **Smoke-test the endpoint before blaming Hermes** — a chat completion request with `max_tokens:60` must return content and echo the expected `model`.

4. **Verify Hermes actually routes local**, two independent ways:

```bash
# (a) a throwaway process reads the new config: expect tens of seconds, not ~2s
hermes chat -q "只回答四个字：本地模型已就绪"
# (b) canonical per-session truth
sqlite3 ~/.hermes/state.db "SELECT session_id, model, billing_provider, billing_base_url, api_call_count FROM session_model_usage ORDER BY rowid DESC LIMIT 5;"
```

Local rows show the local model id, `billing_provider=custom`, the loopback base URL, and zero cost. Filter `task=''` for main-loop rows — `title_generation` / `compression` rows carry their own model and will confuse a naive `LIMIT 1` read.

## No gateway restart needed

`load_config()` caches on `config_cache_version()` (`hermes_cli/config_backend.py`), a **stat signature** (mtime/size/inode). Writing config invalidates it, so a running gateway picks up the new model for the **next** session. Do not restart the gateway from inside a gateway-hosted turn to apply a model change — that kills the live session, and a desktop/chat turn has no clean way to do it. Tell the user: start a new session or run `/model <id>`; the turn that made the change keeps the old model.

## Leave compression and delegation on the cloud model

`auxiliary.compression.*` and `delegation.*` should stay on the fast API model. Local compression of a 64k context has stalled sessions for the better part of an hour, and delegation on cloud keeps subagents responsive. Say so in the report and ask before changing them — the user may want all-local.

## Revert

```bash
hermes config set model.default <cloud-model>
hermes config set model.provider deepseek
```

## Report shape

Old→new key table, backup path, the evidence (endpoint reply, the `session_model_usage` row), the three caveats (current session still on the old model, cloud auxiliary unchanged, cron jobs unaffected), then the revert commands.
