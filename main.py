"""
🌴 Odile - Phi Phi Paradise Travel Agent
Version: 2.0 - Multi-LLM Edition
Supports: Anthropic Claude, OpenAI GPT, NVIDIA NIM
"""

import os
import json
import asyncio
import random
import re
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from datetime import datetime
from pathlib import Path
import httpx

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

# WordPress / WooCommerce
WP_URL = os.getenv("WP_URL", "")  # e.g. https://phiphiparadisetravel.com
WC_CONSUMER_KEY = os.getenv("WC_CONSUMER_KEY", "")
WC_CONSUMER_SECRET = os.getenv("WC_CONSUMER_SECRET", "")

# WP Travel Engine
WTE_ACCESS_TOKEN = os.getenv("WTE_ACCESS_TOKEN", "")
WTE_ACCESS_SECRET = os.getenv("WTE_ACCESS_SECRET", "")

# Data
DATA_DIR = Path("/tmp/odile_data")
CONVERSATIONS_DIR = DATA_DIR / "conversations"

# WordPress product/trip cache
wp_products_cache = {"products": [], "trips": [], "last_refresh": None}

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
        except:
            pass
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
        print(f"WAHA {endpoint} error: {e}")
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

# ============== WORDPRESS / WOOCOMMERCE ==============

def wc_enabled() -> bool:
    return bool(WP_URL and WC_CONSUMER_KEY and WC_CONSUMER_SECRET)

def wte_enabled() -> bool:
    return bool(WP_URL and WTE_ACCESS_TOKEN and WTE_ACCESS_SECRET)

def wp_enabled() -> bool:
    return wc_enabled() or wte_enabled()

async def wc_request(endpoint: str, method: str = "GET", data: dict = None) -> dict | None:
    """Call WooCommerce REST API v3"""
    if not wc_enabled():
        return None
    try:
        url = f"{WP_URL.rstrip('/')}/wp-json/wc/v3/{endpoint}"
        auth = (WC_CONSUMER_KEY, WC_CONSUMER_SECRET)
        async with httpx.AsyncClient(timeout=30) as client:
            if method == "GET":
                resp = await client.get(url, auth=auth, params=data)
            elif method == "POST":
                resp = await client.post(url, auth=auth, json=data)
            else:
                return None
            if resp.status_code in (200, 201):
                return resp.json()
            else:
                print(f"WooCommerce {endpoint} error: {resp.status_code} - {resp.text[:200]}")
    except Exception as e:
        print(f"WooCommerce {endpoint} error: {e}")
    return None

async def fetch_wp_products() -> list:
    """Fetch all published products from WooCommerce"""
    all_products = []
    page = 1
    while True:
        result = await wc_request("products", "GET", {"per_page": 100, "page": page, "status": "publish"})
        if not result:
            break
        all_products.extend(result)
        if len(result) < 100:
            break
        page += 1
    return all_products

async def create_wc_order(client_phone: str, client_name: str, product_ids: list, note: str = "") -> dict | None:
    """Create a WooCommerce order"""
    line_items = [{"product_id": pid, "quantity": 1} for pid in product_ids]

    order_data = {
        "status": "pending",
        "billing": {
            "first_name": client_name or "WhatsApp Client",
            "phone": client_phone
        },
        "line_items": line_items,
        "customer_note": note or f"Réservation via WhatsApp ({client_phone})"
    }

    result = await wc_request("orders", "POST", order_data)
    if result:
        print(f"WooCommerce order created: #{result.get('id')} for {client_phone}")
    return result

# ============== WP TRAVEL ENGINE ==============

async def wte_request(endpoint: str, method: str = "GET", data: dict = None) -> dict | list | None:
    """Call WP Travel Engine REST API v1"""
    if not wte_enabled():
        return None
    try:
        url = f"{WP_URL.rstrip('/')}/wp-json/wptravelengine/api/v1/{endpoint}"
        headers = {
            "Access-Token": WTE_ACCESS_TOKEN,
            "Access-Secret": WTE_ACCESS_SECRET,
            "Content-Type": "application/json"
        }
        async with httpx.AsyncClient(timeout=30) as client:
            if method == "GET":
                resp = await client.get(url, headers=headers, params=data)
            elif method == "POST":
                resp = await client.post(url, headers=headers, json=data)
            else:
                return None
            if resp.status_code in (200, 201):
                return resp.json()
            else:
                print(f"WTE {endpoint} error: {resp.status_code} - {resp.text[:200]}")
    except Exception as e:
        print(f"WTE {endpoint} error: {e}")
    return None

async def fetch_wte_trips() -> list:
    """Fetch all trips from WP Travel Engine"""
    result = await wte_request("trips")
    if isinstance(result, list):
        return result
    if isinstance(result, dict):
        return result.get("trips", result.get("data", []))
    return []

async def create_wte_booking(trip_id: int, client_phone: str, client_name: str, travelers: int = 1, date: str = "", note: str = "") -> dict | None:
    """Create a booking in WP Travel Engine"""
    booking_data = {
        "trip_id": trip_id,
        "travelers": travelers,
        "booking_date": date,
        "customer": {
            "name": client_name or "WhatsApp Client",
            "phone": client_phone
        },
        "note": note or f"Réservation via WhatsApp ({client_phone})"
    }

    result = await wte_request("bookings", "POST", booking_data)
    if result:
        booking_id = result.get("id", result.get("booking_id", "?"))
        print(f"WTE booking created: #{booking_id} for {client_phone}")
    return result

# ============== CACHE & FORMATTING ==============

async def refresh_wp_cache():
    """Refresh the WordPress products/trips cache"""
    if not wp_enabled():
        return

    if wte_enabled():
        trips = await fetch_wte_trips()
        if trips:
            wp_products_cache["trips"] = trips
            print(f"   WTE cache refreshed: {len(trips)} trips")

    if wc_enabled():
        products = await fetch_wp_products()
        if products:
            wp_products_cache["products"] = products
            print(f"   WC cache refreshed: {len(products)} products")

    wp_products_cache["last_refresh"] = datetime.now().isoformat()

def format_wp_products_for_llm() -> str:
    """Format cached WP products/trips as knowledge for the LLM"""
    lines = []

    # WP Travel Engine trips
    trips = wp_products_cache.get("trips", [])
    if trips:
        lines.append("\n## Excursions WP Travel Engine\n")
        for t in trips:
            name = t.get("title", t.get("name", ""))
            price = t.get("price", t.get("regular_price", ""))
            duration = t.get("duration", "")
            trip_id = t.get("id", "")
            desc = t.get("excerpt", t.get("short_description", ""))
            if isinstance(desc, str):
                desc = re.sub(r'<[^>]+>', '', desc).strip()

            line = f"- **{name}**"
            if price:
                line += f" - {price}฿"
            if duration:
                line += f" ({duration})"
            if desc:
                line += f" - {desc[:120]}"
            line += f" [TRIP_ID:{trip_id}]"
            lines.append(line)

    # WooCommerce products
    products = wp_products_cache.get("products", [])
    if products:
        lines.append("\n## Produits WooCommerce\n")
        for p in products:
            name = p.get("name", "")
            price = p.get("price", "")
            desc = p.get("short_description", "").replace("<p>", "").replace("</p>", "").strip()
            sku = p.get("sku", "")
            stock = p.get("stock_status", "instock")
            product_id = p.get("id", "")

            line = f"- **{name}**"
            if price:
                line += f" - {price}฿"
            if sku:
                line += f" (SKU: {sku})"
            if stock != "instock":
                line += " [INDISPONIBLE]"
            if desc:
                line += f" - {desc}"
            line += f" [ID:{product_id}]"
            lines.append(line)

    return "\n".join(lines) if lines else ""

async def create_booking(client_phone: str, client_name: str, item_id: int, note: str = "", travelers: int = 1, date: str = "") -> dict | None:
    """Create a booking via WTE or WooCommerce (WTE prioritized)"""
    if wte_enabled():
        return await create_wte_booking(item_id, client_phone, client_name, travelers, date, note)
    elif wc_enabled():
        return await create_wc_order(client_phone, client_name, [item_id], note)
    return None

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
    
    wp_knowledge = format_wp_products_for_llm()

    booking_instructions = ""
    if wp_enabled():
        id_label = "TRIP_ID" if wte_enabled() else "product_id"
        booking_instructions = f"""
- Quand le client confirme une réservation, réponds avec EXACTEMENT ce format sur une ligne séparée:
  BOOKING_REQUEST|{id_label}|nom_client|nb_voyageurs|date|note
  Exemple: BOOKING_REQUEST|42|Jean Dupont|2|2026-03-25|2 adultes, excursion matin
- Utilise le {id_label} du catalogue ci-dessus
- Continue la conversation normalement après cette ligne
"""

    system = f"""{SOUL}

{KNOWLEDGE}
{wp_knowledge}

## Client
- Téléphone: {client_info.get('phone', '?')}
- Nom: {client_info.get('name', 'inconnu')}
- Langue: {client_info.get('language', 'à détecter')}

## Instructions
- Réponds naturellement et court (style WhatsApp)
- Détecte la langue et réponds dans cette langue
- Guide vers la réservation quand approprié
- Maximum 2-3 paragraphes courts
{booking_instructions}"""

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
        print(f"LLM error ({provider}): {e}")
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

    # 6b. Detect booking requests in LLM response
    clean_response = response
    booking_match = re.search(r'BOOKING_REQUEST\|(\d+)\|([^|]*)\|(\d*)\|([^|]*)\|(.+)', response)
    if booking_match and wp_enabled():
        item_id = int(booking_match.group(1))
        client_name = booking_match.group(2).strip()
        travelers = int(booking_match.group(3)) if booking_match.group(3) else 1
        date = booking_match.group(4).strip()
        note = booking_match.group(5).strip()
        # Remove the booking line from the message sent to user
        clean_response = re.sub(r'\n?BOOKING_REQUEST\|[^\n]+\n?', '\n', response).strip()
        # Create booking via WTE or WooCommerce
        order = await create_booking(chat_id, client_name, item_id, note, travelers, date)
        if order:
            order_id = order.get("id", order.get("booking_id", "?"))
            clean_response += f"\n\nRéférence réservation : #{order_id}"

    # 7. Typing time
    typing_time = len(clean_response) / random.uniform(30, 50)
    await asyncio.sleep(min(typing_time, 8))

    # 8. Stop typing
    await stop_typing(chat_id)

    # 9. Pre-send delay
    await asyncio.sleep(random.uniform(0.5, 1.5))

    # 10. Send (split if long)
    if len(clean_response) > 500:
        parts = clean_response.split('\n\n')
        for i, part in enumerate(parts):
            if part.strip():
                await send_message(chat_id, part.strip())
                if i < len(parts) - 1:
                    await asyncio.sleep(random.uniform(1, 2))
    else:
        await send_message(chat_id, clean_response)
    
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
        print(f"Webhook error: {e}")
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
        "whatsapp": "connected" if WAHA_URL else "not configured",
        "woocommerce": "connected" if wc_enabled() else "not configured",
        "wp_travel_engine": "connected" if wte_enabled() else "not configured",
        "cached_products": len(wp_products_cache.get("products", [])),
        "cached_trips": len(wp_products_cache.get("trips", [])),
        "wp_last_refresh": wp_products_cache.get("last_refresh")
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
        ACTIVE_LLM = data["provider"]
    if "model" in data:
        LLM_MODEL = data["model"]

    provider, config, model, api_key = get_active_config()
    return {
        "status": "switched",
        "provider": provider,
        "model": model,
        "has_key": bool(api_key)
    }

# ============== WORDPRESS ENDPOINTS ==============

@app.get("/wp/trips")
async def wp_trips():
    """List cached WP Travel Engine trips"""
    if not wte_enabled():
        return {"status": "error", "message": "WP Travel Engine not configured. Set WP_URL, WTE_ACCESS_TOKEN, WTE_ACCESS_SECRET"}
    return {
        "status": "ok",
        "trip_count": len(wp_products_cache.get("trips", [])),
        "last_refresh": wp_products_cache.get("last_refresh"),
        "trips": [
            {"id": t.get("id"), "title": t.get("title", t.get("name", "")), "price": t.get("price", ""), "duration": t.get("duration", "")}
            for t in wp_products_cache.get("trips", [])
        ]
    }

@app.get("/wp/products")
async def wp_products():
    """List cached WooCommerce products"""
    if not wc_enabled():
        return {"status": "error", "message": "WooCommerce not configured. Set WP_URL, WC_CONSUMER_KEY, WC_CONSUMER_SECRET"}
    return {
        "status": "ok",
        "product_count": len(wp_products_cache.get("products", [])),
        "last_refresh": wp_products_cache.get("last_refresh"),
        "products": [
            {"id": p["id"], "name": p["name"], "price": p.get("price", ""), "sku": p.get("sku", ""), "stock_status": p.get("stock_status", "")}
            for p in wp_products_cache.get("products", [])
        ]
    }

@app.post("/wp/refresh")
async def wp_refresh():
    """Force refresh WP Travel Engine trips and/or WooCommerce products"""
    if not wp_enabled():
        return {"status": "error", "message": "WordPress not configured"}
    await refresh_wp_cache()
    return {
        "status": "refreshed",
        "trip_count": len(wp_products_cache.get("trips", [])),
        "product_count": len(wp_products_cache.get("products", [])),
        "last_refresh": wp_products_cache.get("last_refresh")
    }

@app.post("/wp/booking")
async def wp_create_booking(request: Request):
    """Manually create a booking (WTE or WooCommerce)"""
    if not wp_enabled():
        return {"status": "error", "message": "WordPress not configured"}
    data = await request.json()
    item_id = data.get("trip_id") or data.get("product_id")
    client_name = data.get("client_name", "")
    client_phone = data.get("client_phone", "")
    note = data.get("note", "")
    travelers = data.get("travelers", 1)
    date = data.get("date", "")
    if not item_id:
        return {"status": "error", "message": "trip_id or product_id required"}
    result = await create_booking(client_phone, client_name, int(item_id), note, travelers, date)
    if result:
        return {"status": "created", "booking": result}
    return {"status": "error", "message": "Failed to create booking"}

# ============== STARTUP ==============

@app.on_event("startup")
async def startup():
    ensure_dirs()
    provider, config, model, api_key = get_active_config()
    print(f"🌴 Odile 2.0 Multi-LLM started!")
    print(f"   Active: {provider} / {model}")
    print(f"   Anthropic: {'✅' if ANTHROPIC_API_KEY else '❌'}")
    print(f"   OpenAI: {'✅' if OPENAI_API_KEY else '❌'}")
    print(f"   NVIDIA: {'✅' if NVIDIA_API_KEY else '❌'}")
    print(f"   WP Travel Engine: {'✅' if wte_enabled() else '❌'}")
    print(f"   WooCommerce: {'✅' if wc_enabled() else '❌'}")
    if wp_enabled():
        await refresh_wp_cache()

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
