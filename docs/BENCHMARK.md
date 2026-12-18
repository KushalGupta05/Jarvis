# Choosing a local Jarvis model

**Qwen3 4B Instruct** gave the most correct responses and the lowest median response time in this Windows test. **Qwen3.5 4B** generated tokens faster and supports the separate screen reader.

| Ollama tag | Correct responses | Median warm time | Median generation speed | First response | Reported VRAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| `qwen3:4b-instruct` | **36/40** | **0.578 s** | 32.45 tokens/s | 5.341 s | 3.96 GiB |
| `qwen3.5:4b` | 32/40 | 0.637 s | 49.30 tokens/s | 38.479 s | 3.45 GiB |

The test PC had a Ryzen 7 7840HS, 16 GB of RAM and an RTX 3050 Laptop GPU with 6 GB of VRAM. Both models used Q4_K_M quantization on Ollama 0.40.23. Each ran alone on a temporary local Ollama server with cloud access disabled. VRAM is Ollama's reported allocation after the first response. First-response measurements include loading and can vary with disk cache and other running applications.

## What the numbers measure

Each model answered the same 20 prompts twice. The first 12 helped refine the tool format. The last eight were added for the final comparison. The benchmark used the 39 tool signatures available at the time, restricted each action to its own arguments, disabled thinking and set temperature to zero with a 4,096-token context. The prompts used English and Hinglish without personal history. No tools ran. The current release handles several sensitive commands directly and has a different set of model tools. These historical scores do not measure document research or web searches. The test bypassed Jarvis's direct command shortcuts to measure the models separately.

The [scoring code](../benchmark.py) checks the requested action, exact parameter names and acceptable values, or an exact short text answer. We ranked by correct fraction and used median warm response time as a tiebreaker. Warm time covers the last 39 requests. Token rate uses Ollama's generation counters over all 40. These short tasks do not measure long-form writing, general reasoning or visual accuracy.

- Both models proposed running Python to answer a simple code question and picked Spotify for “Agla gaana chalao”. Jarvis now routes the latter directly to a next-track shortcut.
- Qwen3.5 also proposed Python for simple subtraction and returned a Hinglish time string the reminder tool could not parse. The app handles this particular reminder directly.
- The initial English-only shopping rule marked “Grocery khareedna” wrong twice. The final rule credits both forms for either model. Rescoring the saved outputs raised Qwen3.5 from 30 to 32 and left Qwen3 unchanged.

In separate local checks, Qwen3.5 identified the title and four buttons in the [sample panel](jarvis.png). Qwen3 found the time, day and room in synthetic meeting notes. Neither check accessed a live desktop or personal documents.

The original benchmark did not include compound browser commands. In a follow-up, Qwen3 proposed only launching Chrome for all four English and Hinglish requests to launch Chrome and search YouTube. Jarvis now handles these phrases before model routing. [Shortcut regression tests](../tests/test_shortcuts.py) verify the exact destination and number of launches. The original model scores above are unchanged.

## Repeat the comparison

Install both models and start Ollama. Run from the project directory.

```powershell
.\venv\Scripts\python.exe benchmark.py --repeats 2
```

This temporarily unloads the candidates on the local server and writes `data/benchmark.json`. It prints its recommendation and leaves your settings unchanged. Compare the model digests, prompts and timings with the [recorded results](benchmark.json).
