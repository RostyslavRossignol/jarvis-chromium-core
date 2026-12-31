# The setup agent's net

Three files Jarvis Browser can download for its setup agent. The program does not contain them; it takes them from this
release by their pinned sha256 and runs them on the computer itself, on 127.0.0.1. They only watch: the net says which of
the names on a page it would press next, and presses nothing.

| File | What it is | Licence |
|---|---|---|
| `llama-b13743-bin-win-vulkan-x64.zip` | [llama.cpp](https://github.com/ggml-org/llama.cpp) b13743, the official Windows Vulkan build, unmodified | MIT, `LICENSE-llama.cpp.txt`; the LLVM OpenMP runtime inside it keeps its own licence file |
| `MAI-UI-2B.Q8_0-to-Q4_K_M.gguf` | [MAI-UI-2B](https://huggingface.co/Tongyi-MAI/MAI-UI-2B) by Tongyi-MAI, in the GGUF conversion of [mradermacher](https://huggingface.co/mradermacher/MAI-UI-2B-GGUF) (`d5225b4`, `MAI-UI-2B.Q8_0.gguf`). **Changed here:** requantized from Q8_0 to Q4_K_M with llama.cpp's own `llama-quantize --allow-requantize` | Apache-2.0, `LICENSE-Apache-2.0.txt` |
| `MAI-UI-2B.mmproj-f16.gguf` | The same model's picture encoder from the same conversion, unmodified | Apache-2.0, `LICENSE-Apache-2.0.txt` |

Nothing was taught into the model: no data of ours is in these files. Where they come from, their sizes and hashes are in
`net/release.json`; `.github/workflows/net.yml` makes the release from them and publishes only what matches byte for byte.

This project is not affiliated with Tongyi-MAI, mradermacher or the authors of llama.cpp.
