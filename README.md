# 🌴 Odile 2.0 - Multi-LLM Edition

Agent WhatsApp Phi Phi Paradise Travel avec support multi-LLM.

## LLMs Supportés

### Anthropic Claude
| Model | ID |
|-------|-----|
| Claude Sonnet 3.5 | `sonnet` (default) |
| Claude Opus 4 | `opus` |
| Claude Haiku 3.5 | `haiku` |

### OpenAI GPT
| Model | ID |
|-------|-----|
| GPT-4o | `gpt4o` (default) |
| GPT-4o Mini | `gpt4o-mini` |
| GPT-4 Turbo | `gpt4` |

### NVIDIA NIM
| Model | ID |
|-------|-----|
| Llama 3.3 70B | `llama70b` (default) |
| Llama 3.1 8B | `llama8b` |
| Mistral Large 2 | `mistral` |
| Nemotron 70B | `nemotron` |

## Variables d'Environnement

```env
# Choisir le provider actif
ACTIVE_LLM=anthropic  # anthropic, openai, nvidia
LLM_MODEL=auto        # auto, sonnet, opus, gpt4o, llama70b, etc.

# API Keys (ajoute celles que tu as)
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
NVIDIA_API_KEY=nvapi-...

# WAHA WhatsApp
WAHA_URL=https://your-waha.up.railway.app
WAHA_API_KEY=your-key
WAHA_SESSION=default
```

## Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /` | Status + LLMs disponibles |
| `GET /health` | Health check |
| `POST /webhook` | WAHA webhook |
| `POST /switch` | Changer de LLM à chaud |

## Changer de LLM à Chaud

```bash
curl -X POST https://your-app.up.railway.app/switch \
  -H "Content-Type: application/json" \
  -d '{"provider": "openai", "model": "gpt4o"}'
```

## Features

- ✅ Multi-LLM (Anthropic, OpenAI, NVIDIA)
- ✅ Comportement humain (typing, reactions, délais)
- ✅ Mémoire persistante par client
- ✅ Bilingue FR/EN
- ✅ Catalogue complet excursions

## Deploy

1. Push sur GitHub
2. Connect Railway à ce repo
3. Ajoute les variables d'environnement
4. Configure WAHA webhook vers `/webhook`

---

🌴 Phi Phi Paradise Travel
