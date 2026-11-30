# Vachik Model Research (Phase 1)

Research date: 2026-11-30  
Source: https://huggingface.co/collections/viswamaicoe/vachik-tts

## Collection summary

The Vachik TTS collection (viswamaicoe, Swecha/IIIT Hyderabad VISWAM.AI) contains 9 models:

| Model | Type | Languages | Size | License |
|---|---:|---|---:|---|
| `viswamaicoe/vachik-bhava-indic-82M` | Bhava (multilingual) | Telugu, Kannada, Malayalam, Tamil, Hindi, Marathi, Bengali, Indian English | 42.1 MB | CC-BY-SA-4.0 |
| `viswamaicoe/vachik-spanda-english-5M` | Spanda (single voice) | English | 5.4 MB | Apache-2.0 |
| `viswamaicoe/vachik-spanda-hindi-5M` | Spanda | Hindi | ~5.4 MB | see card |
| `viswamaicoe/vachik-spanda-english-1M` | Spanda | English | ~1 MB | Apache-2.0 |
| `viswamaicoe/vachik-spanda-hindi-1M` | Spanda | Hindi | ~1 MB | see card |
| `viswamaicoe/vachik-spanda-telugu-callcentre-5M` | Spanda | Telugu | 5.4 MB | CC-BY-4.0 |
| `viswamaicoe/vachik-spanda-hindi-callcentre-5M` | Spanda | Hindi | ~5.4 MB | see card |
| `viswamaicoe/vachik-spanda-telugu-callcentre-1M` | Spanda | Telugu | ~1 MB | CC-BY-4.0 |
| `viswamaicoe/vachik-spanda-hindi-callcentre-1M` | Spanda | Hindi | ~1 MB | see card |

## Recommended model for Vachik Classroom

**`viswamaicoe/vachik-bhava-indic-82M`** is the recommended integration target because it supports 7 Indian languages plus Indian English, 21 voices, and has a single 42 MB weight file suitable for CPU inference.

## Bhava 82M details (from model card/API)

- **Architecture**: Kokoro-82M / StyleTTS2-based (`model_type: vachik-bhava`), adapted to Indic languages.
- **Parameters**: 82M (41.2M param count reported by HF safetensors metadata; 42.1 MB packed file).
- **Weights**: `model.safetensors` - 4-bit packed codes (8-bit for 15 tensors), fp16 per-row scales, small tensors fp32; packing layout in safetensors metadata.
- **Voices**: `voices.safetensors` + `voices.json` - 21 voices with 256-d style vectors.
- **Tokenizer**: `tokenizer.json` - phone to Kokoro symbol map, Indian phone additions.
- **Config**: `config.json`.
- **Output**: 24 kHz mono float32 numpy.
- **CPU speed**: RTF ~0.36 on 8 threads (NVIDIA GB10 aarch64, as reported).
- **License**: CC-BY-SA-4.0 (includes AppTek CC-BY-SA derived styles). Attribution requirements must be preserved.

## Supported languages and voices

| Code | Language | Voices |
|---|---|---|
| `te` | Telugu | `syspin_te_f`, `syspin_te_m`, `te_ccF` |
| `kn` | Kannada | `syspin_kn_f`, `syspin_kn_m` |
| `ml` | Malayalam | `itts_ml_f`, `itts_ml_m` |
| `ta` | Tamil | `itts_ta_f`, `itts_ta_m` |
| `hi` | Hindi | `hi_alpha_f`, `hi_psi_m` |
| `mr` | Marathi | `itts_mr_f`, `itts_mr_m` |
| `bn` | Bengali | `rasa_bn_f`, `itts_bn_m` |
| `en` | Indian English | `en_ta_f`, `en_te_m`, `app_agent_f`, `app_agent_m`, `en_alpha_f`, `en_omega_m` |

## Documented inference method (model card)

The model card documents the `vachik` Python library:

```bash
pip install "vachik[bhava]"            # add "vachik[english]" for English text
```

```python
import vachik
tts = vachik.from_pretrained("viswamaicoe/vachik-bhava-indic-82M")
print(tts.voices())
audio = tts("ನಮಸ್ಕಾರ, ಹೇಳಿ, ನಾನು ಹೇಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?", voice="syspin_kn_f")  # float32 numpy, 24 kHz
vachik.save_wav("out.wav", audio, tts.sample_rate)
```

CLI:

```bash
vachik -m viswamaicoe/vachik-bhava-indic-82M --voice syspin_te_f "text" -o out.wav
```

## Important limitations from model card

- No number normalisation - write numbers, dates, amounts as words; digits may be rejected.
- No code-mixing within a sentence - write English loanwords in native script.
- Single sentence-level style; no emotion/emphasis control.
- English text uses misaki (Kokoro English G2P) and may need `espeak-ng` for unknown words.
- Naturalness below best large models; Bengali has higher pronunciation error.

## Integration reality check

As of this research:
- `pip index versions vachik` returns no matching distribution.
- PyPI `vachik` project returns 404.
- GitHub search for `vachik tts bhava` returned no results.
- Code.swecha.org search for `vachik` returned no runtime library repository.
- The Bhava model card source link was a placeholder (`<code-repo-url>`).

**Conclusion**: The model weights/files are publicly available on Hugging Face, but the documented `vachik` runtime package is not publicly discoverable/installable at research time. This is an external availability constraint.

## Planned integration strategy

1. Implement a `TTSProvider` abstraction (`base.py`) with a stable interface.
2. Implement `VachikProvider` that:
   - Detects `vachik` package availability.
   - If available, loads `vachik.from_pretrained(...)` once at startup/lazy init.
   - Exposes supported voices/languages from model metadata/`voices.json`.
   - Generates WAV audio via the documented API.
   - Reports clear errors for missing package/model/hardware/auth.
3. Implement `MockTTSProvider` for deterministic unit/API/E2E tests.
4. Never claim mock audio is Vachik-generated.
5. If runtime becomes available, the provider should work without API contract changes; document required env vars (`VACHIK_MODEL_ID`, `VACHIK_CACHE_DIR`, `HF_TOKEN` if needed).
6. For real-model smoke test, gate on `VACHIK_INTEGRATION=real` and package/model availability.

## Hardware/auth considerations

- Model download: ~42 MB weights + small config/voice/tokenizer files from Hugging Face.
- CPU inference is feasible per model card; GPU not required.
- Hugging Face token may be needed for gated/private models; this model is not gated (`gated:false`).
- `espeak-ng` system package may be needed for English/misaki path.

## Phase 11 investigation update (2026-11-30)

Re-checked for official `vachik` runtime:
- PyPI: `vachik`, `vachik-tts`, `vachik-bhava` - no matching distributions.
- GitHub: no official Vachik runtime repository found (search `vachik language:python` returned unrelated repos).
- Swecha GitLab: searched `vachik`, `bhava`, `spanda`, viswam group projects - no runtime repo found.
- Hugging Face: `viswamaicoe` has 9 model repos and no code/runtime repo; Bhava model repo contains only weights/config/tokenizer/voices/license/README. Cloned with `GIT_LFS_SKIP_SMUDGE=1` - no Python source.
- Model card source link remains placeholder `<code-repo-url>`.

**Blocker**: Official Vachik runtime package referenced by model card is not publicly published/discoverable. Real inference cannot be verified without the official runtime or a documented alternative loader published by maintainers.

**Concrete question for Swecha/VISWAM.AI maintainers**:
> Where is the official `vachik` Python runtime (documented in `viswamaicoe/vachik-bhava-indic-82M` model card as `pip install "vachik[bhava]"` / `import vachik; vachik.from_pretrained(...)`) published? Please provide the PyPI package name/version, Git repository URL, or installation instructions, and confirm supported Python versions and required system dependencies (e.g., espeak-ng).
