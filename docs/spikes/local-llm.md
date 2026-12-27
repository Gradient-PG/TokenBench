# Local coding model with an OpenAI-compatible endpoint

Task: P1 (half A) · Author: @FranBory · Last updated: 2026-12-27

> **⚠ Timing and tokens/s measured here are unreliable.** The GPU numbers come from cards shared with
> another user's training job (~100% utilization). The CPU numbers come from a deliberately throttled
> process (6 threads, `nice 19`) on the same shared server. Do not quote them or use them in the
> paper; re-measure on free cards. Token counts are not affected.

> **Rule: we do not use the GPUs until both cards are free.** The current server runs on CPU only.

## TL;DR

- `llama-server` (llama.cpp b13735) serves Qwen3.5-4B Q6_K **on CPU only** through
  `/v1/chat/completions`, with `usage`: prompt, completion **and cached** tokens.
- Tool calling works: **10/10** single prompts and the multi-turn conversation passed (threshold
  9/10), with thinking explicitly **off**. Good enough to develop the agent integration, but slow.
- Target for free cards (TODO): **Qwen3.8-27B, UD-Q5_K_M, 64k context, llama.cpp layer split**, about
  12 GiB per card. Avoid tensor parallelism: GPU 1 is connected through PCIe **x1**.

## Findings

| Claim | Source (link) | Confidence (high/medium/low) |
|---|---|---|
| 2× RTX 4080 16 GB (16376 MiB each), driver 580.196.07, no NVLink. 2.3 TB free disk. System CUDA toolkit 13.1 (not needed by the prebuilt binaries) | `nvidia-smi`, `df`, `nvcc`, 2026-12-27 | high |
| Under load GPU 0 runs at PCIe 4.0 x8, GPU 1 at PCIe 4.0 **x1** (~2 GB/s), though both report x16 max | `nvidia-smi --query-gpu=pcie.link.width.current` | high |
| GPU 0 was at 86–88 °C with software thermal slowdown active, so the short GPU smoke test used only GPU 1 | `nvidia-smi` | high |
| Chat completions return `usage.prompt_tokens`, `completion_tokens`, `prompt_tokens_details.cached_tokens` | our test: 45 / 59 / 0, and 44 cached on repeat | high |
| Streaming returns `usage` with `stream_options.include_usage` | our test | high |
| Qwen3.5-4B Q6_K, thinking off: 10/10 correct `tool_calls`, multi-turn with tool results passed | `scripts/check_tool_calls.py`, one run, temperature 0 | high for these prompts, low as a general success rate |
| Qwen3.5 thinks by default; `--reasoning off` disabled it (0 of 13 responses had `reasoning_content`) | [model card](https://huggingface.co/Qwen/Qwen3.5-4B), our test | high |
| The CPU server uses ~4.7 GB RAM at 16k context and no GPU memory | `ps`, `nvidia-smi` | high |
| Qwen2.5-Coder-1.5B put its tool call in the text as JSON, not in `tool_calls` | our test, one prompt | medium |
| Qwen2.5-Coder-1.5B used 2196 MiB VRAM at 32k context and 1726 MiB at 16k. Difference 470 MiB; the KV formula below predicts 448 MiB | our test | high |
| Qwen3.8-27B: SWE-bench Pro 61.7, vs 53.5 for Qwen3.6-27B (vendor-reported, Claude Code harness, 256k context) | [model card](https://huggingface.co/Qwen/Qwen3.8-27B) | medium |
| Qwen3.6-35B-A3B: SWE-bench Verified 73.4 (vendor-reported, internal scaffold, 200k context) | [model card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) | medium |
| Devstral Small 2 24B: SWE-bench Verified 68.0 (vendor-reported) | [model card](https://huggingface.co/mistralai/Devstral-Small-2-24B-Instruct-2512) | medium |
| vLLM's docs suggest pipeline instead of tensor parallelism for GPUs without NVLink | [vLLM docs](https://docs.vllm.ai/en/stable/serving/parallelism_scaling.html) | high |
| On hybrid models (Qwen3.5/3.6/3.8) a prompt that changes before its end can be reused only from a checkpoint, not from any token | [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/b13735/tools/server/README.md) | high |

Vendor scores come from different benchmarks, scaffolds and unquantized weights. They do not
predict what a 4–5-bit quant with 64k context will score in our harness.

### Tool-calling check (Qwen3.5-4B Q6_K, CPU)

A case passes only with exactly one structured tool call, the right function, exactly the expected
arguments, and correct values. Five tools were offered in every request.

| # | Prompt | Expected tool | Result |
|---|---|---|---|
| 1 | Run pytest | `bash` | pass |
| 2 | Show pyproject.toml | `read_file` | pass |
| 3 | Show git status | `bash` | pass |
| 4 | Create hello.py | `write_file` | pass |
| 5 | Replace exact text in config.py | `replace_in_file` | pass |
| 6 | Show lines 10–25 (integer arguments) | `read_lines` | pass |
| 7 | grep TODO in Python files | `bash` | pass |
| 8 | Write JSON with escaped quotes | `write_file` | pass |
| 9 | Show a file (prompt in Polish) | `read_file` | pass |
| 10 | Count lines with wc | `bash` | pass |
| multi-turn | read file → result → edit → result → final answer | `read_file`, `replace_in_file`, text | pass |

Limits: these are short, single-step prompts, run once at temperature 0. They show that the format
and parser work, not that the model can solve real tasks.

### Thinking mode

Set explicitly to **off** on the server (`--reasoning off`). Reasons: thinking tokens count as
output, and they would dominate the time on CPU. The same setting must be stated for every
benchmark run; whether the target model should think is an open question below. We also set
`--prompt-hints off`, because this build otherwise adds tool-choice hints to the prompt, which
would change prompt token counts.

### Small models (GPU estimates, ≤ 6 GB on one card)

For reference only, since we do not use the shared cards. Estimates = weights + KV + ~0.3 GiB overhead.

| Model | Quant | Download | VRAM estimate | Notes |
|---|---|---|---|---|
| **Qwen3.5-4B** (in use, on CPU) | Q6_K | 3.53 GB | 4.6 GiB @32k, 5.6 GiB @64k | Newer, long context; same architecture family as the target model. General model, not coder-only |
| Qwen2.5-Coder-7B-Instruct | Q4_K_M | 4.68 GB | 5.5 GiB @16k; 6.4 GiB @32k is **over the limit** | Coder-specific but from 2024, 32k maximum context |
| Qwen2.5-Coder-1.5B-Instruct | Q4_K_M | 1.12 GB | 2.1 GiB @32k (measured) | Smoke test only |

One free 16 GB card: Qwen3.5-9B Q6_K (6.95 GiB weights) needs about 9.5 GiB at 64k.

### VRAM budget: 2× RTX 4080, both free

Method:

- Weights = size of the quantized file.
- KV bytes per token = `full-attention layers × KV heads × head_dim × 2 (K and V) × 2 bytes (f16)`.
- Only every 4th layer of Qwen3.5/3.6/3.8 has a growing KV cache. The other layers keep a
  fixed-size state per slot, shown in the "State" column.
- Total = weights + KV + state + 1.5 GiB **assumed** overhead (CUDA context and compute buffers on
  both cards). One request at a time; every extra parallel slot with its own full context adds
  another KV cache.
- Physical limit is 2 × 16.0 = 32 GiB. We plan for ≤ 14.5 GiB per card (29 GiB in total).

| Model | Quant | Weights | KV / token | KV 32k | KV 64k | State | Total 32k | Total 64k | Per card 64k |
|---|---|---|---|---|---|---|---|---|---|
| **Qwen3.8-27B** | UD-Q4_K_XL | 16.45 | 64 KiB | 2.0 | 4.0 | 0.14 | 20.1 | 22.1 | 11.0 |
| | **UD-Q5_K_M** | 18.51 | 64 KiB | 2.0 | 4.0 | 0.14 | 22.1 | 24.1 | **12.1** |
| | UD-Q6_K | 20.47 | 64 KiB | 2.0 | 4.0 | 0.14 | 24.1 | 26.1 | 13.1 |
| **Qwen3.6-35B-A3B** (MoE) | UD-Q4_K_XL | 20.82 | 20 KiB | 0.6 | 1.3 | 0.06 | 23.0 | 23.6 | 11.8 |
| | UD-Q5_K_M | 24.64 | 20 KiB | 0.6 | 1.3 | 0.06 | 26.8 | 27.4 | 13.7 |
| **Devstral Small 2 24B** | Q4_K_M | 13.35 | 160 KiB | 5.0 | 10.0 | 0 | 19.9 | 24.9 | 12.4 |
| | Q5_K_M | 15.61 | 160 KiB | 5.0 | 10.0 | 0 | 22.1 | 27.1 | 13.6 |
| | Q6_K | 18.02 | 160 KiB | 5.0 | 10.0 | 0 | 24.5 | 29.5 | 14.8 (too tight) |

All sizes are in GiB. Total = weights + KV + state + 1.5, computed from unrounded values, so adding
the rounded columns can differ by 0.1. "Per card" assumes an even split. All rows are calculated, not measured. A q8_0 KV cache would
roughly halve the KV columns; we do not need it, and it would add another variable to the benchmark.

Why these three:

1. **Qwen3.8-27B** has the strongest vendor-reported coding scores of the three, and room for 64k.
2. **Qwen3.6-35B-A3B** activates only ~3B parameters per token, so it should generate much faster,
   and its KV cache is almost free. Choose it if wall-clock time limits the number of runs.
3. **Devstral Small 2** has ordinary full attention, so prefix caching works at any token. Useful as
   a control, because our methods rewrite the context and depend on cache behaviour.

### Splitting over 2 GPUs

| Option | Data over PCIe during prefill (Qwen3.8-27B) | 32k-token prompt over x1 | Verdict |
|---|---|---|---|
| Layer split: llama.cpp `-sm layer`, or vLLM `--pipeline-parallel-size 2` | one transfer of hidden state, ~20 KB/token | ~0.3 s | **use this** |
| Tensor parallel: vLLM `--tensor-parallel-size 2`, or llama.cpp `-sm tensor` | ~2 all-reduces per layer, ~1.3 MB/token | ~20 s of transfer alone | avoid while GPU 1 is on x1 |

These are estimates (64 layers, hidden size 5120, ~2 GB/s), not measurements. Layer split adds
memory, not single-request speed: the cards work one after another. If GPU 1 can be moved to a
x8/x16 slot, tensor parallelism is worth re-testing.

## How to reproduce

Pinned versions:

| Item | Pin |
|---|---|
| llama.cpp | release `b13735`, commit `fd36a77cf9f29abaabf0ab43dbd0667110077e15`, CUDA 12.8 build |
| Smoke-test model | `Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF` @ `f86cb2c1fa58255f8052cc32aeede1b7482d4361`, Q4_K_M |
| Current model | `unsloth/Qwen3.5-4B-GGUF` @ `e87f176479d0855a907a41277aca2f8ee7a09523`, Q6_K |
| Target (not downloaded) | `unsloth/Qwen3.8-27B-GGUF` @ `4af51b3542f775b0a8e4b310bfb3f17e01c306c9`, UD-Q5_K_M |

Install (no sudo, ~0.84 GB + 3.53 GB):

```bash
T=b13735; D=$HOME/opt/llama.cpp-$T; mkdir -p $D/dl $D/dist; cd $D/dl
cat > SHA256SUMS <<'EOF'
a1c0c77693bef84a9fba2ca7accec1a8998381a1a02622f18657be0bca5dc351  cudart-llama-b13735-bin-ubuntu-cuda-12.8-x64.tar.gz
bd4ce2622f04f70830666ab950cafa612f95a48563fa98e449fd491fb0dee8f3  llama-b13735-bin-ubuntu-cuda-12.8-x64.tar.gz
EOF
for f in $(awk '{print $2}' SHA256SUMS); do
  curl -fLO https://github.com/ggml-org/llama.cpp/releases/download/$T/$f
done
sha256sum -c SHA256SUMS && for f in *.tar.gz; do tar xzf $f -C $D/dist; done

M=/home/tokenbench/models/qwen3.5-4b-gguf; mkdir -p $M; cd $M
curl -fLO https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/Qwen3.5-4B-Q6_K.gguf
echo "fdedd781c9ce676ab66b018ca247ff78e8a33c98098a822c1e2d5075e7718f66  Qwen3.5-4B-Q6_K.gguf" | sha256sum -c
```

Serve on **CPU only**, in tmux. The server has 24 physical cores (8 P, 16 E); we use 6 threads (1/4)
pinned to E-cores 16–21, so the P-cores stay free for other users. Check `uptime` and `free -h` first.

```bash
cat > $HOME/opt/llama.cpp-b13735/serve-qwen3.5-4b-cpu.sh <<'EOF'
#!/usr/bin/env bash
D=$HOME/opt/llama.cpp-b13735/dist
export LD_LIBRARY_PATH=$D/llama-b13735:$D/cudart-llama-b13735-bin-ubuntu-cuda-12.8-x64
export CUDA_VISIBLE_DEVICES=""
exec nice -n 19 taskset -c 16-21 $D/llama-b13735/llama-server \
  -m /home/tokenbench/models/qwen3.5-4b-gguf/Qwen3.5-4B-Q6_K.gguf \
  --alias qwen3.5-4b-q6k --host 127.0.0.1 --port 8000 \
  --device none -ngl 0 -t 6 -tb 6 -fit off -c 16384 -np 1 --cache-ram 0 \
  --jinja --reasoning off --prompt-hints off --metrics
EOF
chmod +x $HOME/opt/llama.cpp-b13735/serve-qwen3.5-4b-cpu.sh
tmux new-session -d -s tokenbench-llm $HOME/opt/llama.cpp-b13735/serve-qwen3.5-4b-cpu.sh
curl -s http://127.0.0.1:8000/health       # {"status":"ok"} when loaded
nvidia-smi                                 # llama-server must not be listed
# stop: tmux kill-session -t tokenbench-llm
```

Tool-calling check, from the repository root (about 100 s on CPU; exit code 0 = passed):

```bash
python3 scripts/check_tool_calls.py --model qwen3.5-4b-q6k
```

Agents connect with `LOCAL_LLM_BASE_URL=http://localhost:8000/v1`. There is no API key, so the server
must stay on `127.0.0.1`; use an SSH tunnel for remote access.

Target configuration, **TODO, not tested** (only when both cards are free):

```bash
D=$HOME/opt/llama.cpp-b13735/dist
export LD_LIBRARY_PATH=$D/llama-b13735:$D/cudart-llama-b13735-bin-ubuntu-cuda-12.8-x64
export CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=0,1
$D/llama-b13735/llama-server \
  -m /home/tokenbench/models/qwen3.8-27b-gguf/Qwen3.8-27B-UD-Q5_K_M.gguf \
  --alias qwen3.8-27b-q5km --host 127.0.0.1 --port 8000 \
  -ngl 99 -fit off -c 65536 -np 1 -sm layer -ts 1,1 \
  --jinja --reasoning off --prompt-hints off --metrics

# vLLM alternative (0.36.0), INT4 weights are 18.1 GiB:
vllm serve RedHatAI/Qwen3.8-27B-INT4 --revision 23af0959d2c3a48290e57392f450dfcdce98246f \
  --pipeline-parallel-size 2 --max-model-len 65536 --max-num-seqs 1 \
  --gpu-memory-utilization 0.90 --language-model-only --host 127.0.0.1 --port 8000
```

## TODO when both cards are free

- [ ] Agree with the other GPU users on a time slot and check `nvidia-smi`.
- [ ] Download Qwen3.8-27B UD-Q5_K_M (19.9 GB, ask Franek first) and serve it with layer split.
- [ ] Record real VRAM per card at 32k and 64k; compare with the budget table.
- [ ] Long-context test: prompts of about 8k, 32k and 60k tokens; check `usage`, answer
      correctness and prefill time.
- [ ] Re-run `scripts/check_tool_calls.py` on Qwen3.8-27B.
- [ ] Measure tokens/s on idle cards.

## Open questions / what we could not verify

- **Tokens/s and real VRAM of the target models.** See the TODO list.
- **Tool calling in a real agent loop.** Our check uses short prompts. Test with the agent chosen in
  half B, whose tool definitions and prompts are much longer than ours.
- **Cache behaviour of hybrid models.** Compaction and context trees change the middle of the
  prompt, so `cached_tokens` may be lower than on a full-attention model or a commercial API. Test:
  send a 20k-token prompt, change one message in the middle, compare `cached_tokens` for
  Qwen3.8-27B and Devstral.
- **Thinking on or off for Qwen3.8-27B.** It thinks by default, and vendor scores are likely with
  thinking on. Compare both on a few tasks, then fix one setting for all runs.
- **Why GPU 1 runs at x1** (slot, riser or BIOS). Ask the server admin.

## Recommendation

1. Use llama.cpp `b13735` as the local backend, with one slot and a fixed context.
2. While the cards are shared: use Qwen3.5-4B Q6_K on CPU, thinking off, only to develop the agent
   integration. Do not report benchmark results from it.
3. When both cards are free: Qwen3.8-27B UD-Q5_K_M, 64k context, layer split. Keep Qwen3.6-35B-A3B as
   the faster option and Devstral Small 2 as the full-attention control.
