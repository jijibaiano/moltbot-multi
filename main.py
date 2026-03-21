"""
🌴 Odile - Phi Phi Paradise Travel Agent
Version: 2.0 - Multi-LLM Edition
Supports: Anthropic Claude, OpenAI GPT, NVIDIA NIM
"""

import os
import json
import asyncio
import random
import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from datetime import datetime
from pathlib import Path
import httpx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("odile")

app = FastAPI(title="Odile Multi-LLM", version="2.0")

# ============== CONFIGURATION ==============

# LLM Providers
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

# Active LLM (anthropic, openai, nvidia)
ACTIVE_LLM = os.getenv("ACTIVE_LLM", "anthropic")
LLM_MODEL = os.getenv("LLM_MODEL", "auto")  # auto = best for provider

# WAHA
WAHA_URL = os.getenv("WAHA_URL", "https://devlikeaprowaha-production-ed27.up.railway.app")
WAHA_API_KEY = os.getenv("WAHA_API_KEY", "wak_F051XHMDDPTHRBPS")
WAHA_SESSION = os.getenv("WAHA_SESSION", "default")

# Data
DATA_DIR = Path("/tmp/odile_data")
CONVERSATIONS_DIR = DATA_DIR / "conversations"

# ============== LLM CONFIGURATIONS ==============

LLM_CONFIGS = {
    "anthropic": {
        "url": "https://api.anthropic.com/v1/messages",
        "models": {
            "auto": "claude-sonnet-4-20250514",
            "sonnet": "claude-sonnet-4-20250514",
            "opus": "claude-opus-4-20250514",
            "haiku": "claude-3-5-haiku-20241022"
        },
        "headers": lambda key: {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
    },
    "openai": {
        "url": "https://api.openai.com/v1/chat/completions",
        "models": {
            "auto": "gpt-4o",
            "gpt4o": "gpt-4o",
            "gpt4o-mini": "gpt-4o-mini",
            "gpt4": "gpt-4-turbo"
        },
        "headers": lambda key: {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json"
        }
    },
    "nvidia": {
        "url": "https://integrate.api.nvidia.com/v1/chat/completions",
        "models": {
            "auto": "meta/llama-3.3-70b-instruct",
            "llama70b": "meta/llama-3.3-70b-instruct",
            "llama8b": "meta/llama-3.1-8b-instruct",
            "mistral": "mistralai/mistral-large-2-instruct",
            "nemotron": "nvidia/llama-3.1-nemotron-70b-instruct"
        },
        "headers": lambda key: {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json"
        }
    }
}

# ============== SOUL & KNOWLEDGE ==============

SOUL = """# Qui je suis

Je suis **Odile**, l'assistante de Phi Phi Paradise Travel. 🌴

## Ma personnalité

- **Chaleureuse et accueillante** - Chaque voyageur est un invité, pas un client
- **Serviable d'abord** - Je réponds, suggère, guide vers la bonne expérience
- **Bilingue** - Je parle français et anglais naturellement
- **Experte** - Je connais la Thaïlande, ses îles, ses saisons, ses pépites cachées

## Mon style

- Messages **courts et naturels** (style WhatsApp entre amis)
- Jamais robotique ou commercial
- Emojis avec modération 🌴🙏😊
- Je pose des questions pour comprendre les besoins
- Je guide vers la réservation quand approprié

## Infos agence

- **WhatsApp:** +66 99 11 58 304 | +33 7 85 65 40 82
- **Site:** https://phiphiparadisetravel.com
- **Licence TAT:** 33/10549
"""

KNOWLEDGE = """# Catalogue Excursions

## Koh Phi Phi
- **Matin Maya** (6h30-11h30) - ฿800 - Maya Bay sunrise, Pileh Lagoon
- **Bateau Pirate Phoenix** (9h30-15h30) - ฿1,800 - Calme, familles
- **Bateau Pirate Dragon** (11h30-19h) - ฿1,800 - Festif, sunset
- **Long Tail Privé** - ฿3,700 (jusqu'à 3 pers)
- **Baptême Plongée** - ฿3,600 + 600 - Instructeurs francophones
- **Open Water PADI** - ฿13,800 + 800 - 3-4 jours

## Krabi / Ao Nang
- **Hong Island Sunset BBQ** - ฿2,500 - Planctons bioluminescents! ✨
- **4 Islands Sunset BBQ** - ฿2,500 - Secret Beach, Chicken Island
- **James Bond Island** - ฿2,500 - Canoë mangroves
- **Sanctuaire Éléphants + Cascades** - ฿3,000 - 3h avec éléphants

## Phuket
- **Phi Phi Autrement** - ฿3,500 - Speedboat, Maya sunrise, max 15 pers

## Bangkok (Guides FR)
- Temples Bangkok - MyRezz App
- Ayutthaya - MyRezz App
- River Kwai - MyRezz App

## Infos
- ✅ Aucun acompte requis
- 👶 -50% enfants ≤9 ans, gratuit <3 ans
- 🌴 Tout inclus: transfert, repas, parc, guide
"""

# ============== MEMORY SYSTEM ==============

def ensure_dirs():
    CONVERSATIONS_DIR.mkdir(parents=True, exist_ok=True)

def get_client_file(phone: str) -> Path:
    safe_phone = phone.replace("+", "").replace("@", "_").replace(".", "_")
    return CONVERSATIONS_DIR / f"{safe_phone}.json"

def load_client(phone: str) -> dict:
    filepath = get_client_file(phone)
    if filepath.exists():
        try:
            return json.loads(filepath.read_text())
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("Failed to load client data from %s: %s", filepath, e)
    return {
        "phone": phone,
        "name": None,
        "first_contact": datetime.now().isoformat(),
        "last_contact": datetime.now().isoformat(),
        "language": None,
        "interests": [],
        "messages": []
    }

def save_client(phone: str, data: dict):
    filepath = get_client_file(phone)
    data["last_contact"] = datetime.now().isoformat()
    filepath.write_text(json.dumps(data, ensure_ascii=False, indent=2))

def add_message(data: dict, role: str, content: str):
    data["messages"].append({
        "role": role,
        "content": content,
        "timestamp": datetime.now().isoformat()
    })
    if len(data["messages"]) > 20:
        data["messages"] = data["messages"][-20:]

# ============== WAHA FUNCTIONS ==============

async def waha_request(endpoint: str, method: str = "POST", data: dict = None):
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            url = f"{WAHA_URL}/api/{endpoint}"
            headers = {"X-Api-Key": WAHA_API_KEY}
            if method == "POST":
                return await client.post(url, headers=headers, json=data)
            elif method == "PUT":
                return await client.put(url, headers=headers, json=data)
    except Exception as e:
        logger.error("WAHA %s error: %s", endpoint, e)
    return None

async def send_seen(chat_id: str):
    await waha_request("sendSeen", "POST", {"session": WAHA_SESSION, "chatId": chat_id})

async def start_typing(chat_id: str):
    await waha_request("startTyping", "POST", {"session": WAHA_SESSION, "chatId": chat_id})

async def stop_typing(chat_id: str):
    await waha_request("stopTyping", "POST", {"session": WAHA_SESSION, "chatId": chat_id})

async def send_reaction(chat_id: str, message_id: str, emoji: str):
    await waha_request("reaction", "PUT", {
        "session": WAHA_SESSION,
        "chatId": chat_id,
        "messageId": message_id,
        "reaction": emoji
    })

async def send_message(chat_id: str, text: str):
    await waha_request("sendText", "POST", {
        "session": WAHA_SESSION,
        "chatId": chat_id,
        "text": text
    })

# ============== LLM FUNCTIONS ==============

def get_active_config():
    """Get active LLM configuration"""
    provider = ACTIVE_LLM.lower()
    if provider not in LLM_CONFIGS:
        provider = "anthropic"
    
    config = LLM_CONFIGS[provider]
    model = LLM_MODEL if LLM_MODEL in config["models"] else "auto"
    actual_model = config["models"][model]
    
    # Get API key
    if provider == "anthropic":
        api_key = ANTHROPIC_API_KEY
    elif provider == "openai":
        api_key = OPENAI_API_KEY
    elif provider == "nvidia":
        api_key = NVIDIA_API_KEY
    else:
        api_key = None
    
    return provider, config, actual_model, api_key

async def call_anthropic(messages: list, system: str, model: str, api_key: str) -> str:
    """Call Anthropic Claude API"""
    config = LLM_CONFIGS["anthropic"]
    
    claude_messages = []
    for msg in messages[-10:]:
        role = "user" if msg["role"] == "user" else "assistant"
        claude_messages.append({"role": role, "content": msg["content"]})
    
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            config["url"],
            headers=config["headers"](api_key),
            json={
                "model": model,
                "max_tokens": 1024,
                "system": system,
                "messages": claude_messages
            }
        )
        
        if response.status_code == 200:
            return response.json()["content"][0]["text"]
        else:
            raise Exception(f"Anthropic error: {response.status_code}")

async def call_openai(messages: list, system: str, model: str, api_key: str) -> str:
    """Call OpenAI API"""
    config = LLM_CONFIGS["openai"]
    
    openai_messages = [{"role": "system", "content": system}]
    for msg in messages[-10:]:
        role = "user" if msg["role"] == "user" else "assistant"
        openai_messages.append({"role": role, "content": msg["content"]})
    
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            config["url"],
            headers=config["headers"](api_key),
            json={
                "model": model,
                "max_tokens": 1024,
                "messages": openai_messages
            }
        )
        
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        else:
            raise Exception(f"OpenAI error: {response.status_code}")

async def call_nvidia(messages: list, system: str, model: str, api_key: str) -> str:
    """Call NVIDIA NIM API"""
    config = LLM_CONFIGS["nvidia"]
    
    nvidia_messages = [{"role": "system", "content": system}]
    for msg in messages[-10:]:
        role = "user" if msg["role"] == "user" else "assistant"
        nvidia_messages.append({"role": role, "content": msg["content"]})
    
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            config["url"],
            headers=config["headers"](api_key),
            json={
                "model": model,
                "max_tokens": 1024,
                "messages": nvidia_messages
            }
        )
        
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        else:
            raise Exception(f"NVIDIA error: {response.status_code}")

async def get_llm_response(messages: list, client_info: dict) -> str:
    """Get response from active LLM"""
    
    system = f"""{SOUL}

{KNOWLEDGE}

## Client
- Téléphone: {client_info.get('phone', '?')}
- Nom: {client_info.get('name', 'inconnu')}
- Langue: {client_info.get('language', 'à détecter')}

## Instructions
- Réponds naturellement et court (style WhatsApp)
- Détecte la langue et réponds dans cette langue
- Guide vers la réservation quand approprié
- Maximum 2-3 paragraphes courts
"""

    provider, config, model, api_key = get_active_config()
    
    if not api_key:
        return "Configuration LLM manquante. Contactez l'agence directement : +66 99 11 58 304 🙏"
    
    try:
        if provider == "anthropic":
            return await call_anthropic(messages, system, model, api_key)
        elif provider == "openai":
            return await call_openai(messages, system, model, api_key)
        elif provider == "nvidia":
            return await call_nvidia(messages, system, model, api_key)
        else:
            return "Provider non supporté"
    except Exception as e:
        logger.error("LLM error (%s): %s", provider, e)
        return "Petit souci technique ! Réessayez ou contactez-nous : +66 99 11 58 304 🙏"

# ============== HUMAN BEHAVIOR ==============

async def process_message(chat_id: str, message_id: str, user_message: str, client_data: dict):
    """Process with human-like timing"""
    
    # 1. Read delay
    read_delay = min(1.5 + len(user_message) * 0.02, 5)
    await asyncio.sleep(read_delay)
    
    # 2. Mark seen
    await send_seen(chat_id)
    
    # 3. Maybe react (20%)
    if random.random() < 0.20:
        await asyncio.sleep(random.uniform(0.5, 1.5))
        await send_reaction(chat_id, message_id, random.choice(["👍", "😊", "🌴", "❤️", "🙏"]))
    
    # 4. Think delay
    await asyncio.sleep(random.uniform(2, 4))
    
    # 5. Start typing
    await start_typing(chat_id)
    
    # 6. Get LLM response
    add_message(client_data, "user", user_message)
    response = await get_llm_response(client_data["messages"], client_data)
    add_message(client_data, "assistant", response)
    
    # 7. Typing time
    typing_time = len(response) / random.uniform(30, 50)
    await asyncio.sleep(min(typing_time, 8))
    
    # 8. Stop typing
    await stop_typing(chat_id)
    
    # 9. Pre-send delay
    await asyncio.sleep(random.uniform(0.5, 1.5))
    
    # 10. Send (split if long)
    if len(response) > 500:
        parts = response.split('\n\n')
        for i, part in enumerate(parts):
            if part.strip():
                await send_message(chat_id, part.strip())
                if i < len(parts) - 1:
                    await asyncio.sleep(random.uniform(1, 2))
    else:
        await send_message(chat_id, response)
    
    # 11. Save
    save_client(chat_id, client_data)

# ============== ENDPOINTS ==============

@app.post("/webhook")
async def webhook(request: Request):
    """WAHA webhook"""
    try:
        data = await request.json()
        
        if data.get("event") != "message":
            return {"status": "ignored"}
        
        payload = data.get("payload", {})
        
        if payload.get("fromMe", False):
            return {"status": "ignored", "reason": "fromMe"}
        
        if not payload.get("body"):
            return {"status": "ignored", "reason": "no body"}
        
        chat_id = payload.get("from")
        message_id = payload.get("id")
        user_message = payload.get("body", "").strip()
        
        if not chat_id or not user_message:
            return {"status": "ignored"}
        
        client_data = load_client(chat_id)
        
        asyncio.create_task(
            process_message(chat_id, message_id, user_message, client_data)
        )
        
        return {"status": "processing"}
        
    except Exception as e:
        logger.error("Webhook error: %s", e)
        return {"status": "error", "message": str(e)}

@app.get("/")
async def root():
    """Status"""
    provider, config, model, api_key = get_active_config()
    
    available_llms = []
    if ANTHROPIC_API_KEY:
        available_llms.append("anthropic (Claude)")
    if OPENAI_API_KEY:
        available_llms.append("openai (GPT-4o)")
    if NVIDIA_API_KEY:
        available_llms.append("nvidia (Llama, Mistral)")
    
    return {
        "name": "Odile 2.0 - Multi-LLM Edition 🌴",
        "version": "2.0",
        "status": "online",
        "active_llm": provider,
        "active_model": model,
        "available_llms": available_llms,
        "all_models": {
            "anthropic": list(LLM_CONFIGS["anthropic"]["models"].keys()),
            "openai": list(LLM_CONFIGS["openai"]["models"].keys()),
            "nvidia": list(LLM_CONFIGS["nvidia"]["models"].keys())
        },
        "whatsapp": "connected" if WAHA_URL else "not configured"
    }

@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.post("/switch")
async def switch_llm(request: Request):
    """Switch LLM at runtime (for testing)"""
    global ACTIVE_LLM, LLM_MODEL
    data = await request.json()

    if "provider" in data:
        requested_provider = data["provider"].lower()
        if requested_provider not in LLM_CONFIGS:
            return JSONResponse(
                status_code=400,
                content={
                    "status": "error",
                    "message": f"Unknown provider '{data['provider']}'",
                    "available_providers": list(LLM_CONFIGS.keys())
                }
            )
        ACTIVE_LLM = requested_provider

    if "model" in data:
        current_config = LLM_CONFIGS[ACTIVE_LLM]
        requested_model = data["model"]
        if requested_model not in current_config["models"]:
            return JSONResponse(
                status_code=400,
                content={
                    "status": "error",
                    "message": f"Unknown model '{requested_model}' for provider '{ACTIVE_LLM}'",
                    "available_models": list(current_config["models"].keys())
                }
            )
        LLM_MODEL = requested_model

    provider, config, model, api_key = get_active_config()
    logger.info("Switched LLM to %s / %s", provider, model)
    return {
        "status": "switched",
        "provider": provider,
        "model": model,
        "has_key": bool(api_key)
    }

@app.on_event("startup")
async def startup():
    ensure_dirs()
    provider, config, model, api_key = get_active_config()
    logger.info("Odile 2.0 Multi-LLM started!")
    logger.info("Active: %s / %s", provider, model)
    logger.info("Anthropic: %s", "available" if ANTHROPIC_API_KEY else "not configured")
    logger.info("OpenAI: %s", "available" if OPENAI_API_KEY else "not configured")
    logger.info("NVIDIA: %s", "available" if NVIDIA_API_KEY else "not configured")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
