import os
import re
import json
import time
import asyncio
import threading
import unicodedata
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands, tasks
from flask import Flask

try:
    from curl_cffi import requests as cffi_requests
    TIENE_CURL_CFFI = True
except Exception:
    TIENE_CURL_CFFI = False

import urllib.request

OWNER_ID = 1476943581276147743
OCULTAR_STATS_ID = 933767465580777513

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
ARCHIVO_FIVEM_JSON = "servidores_fivem.json"

ZONA_HORARIA = ZoneInfo("Europe/Madrid")

SERVIDORES_DEFAULT = {
    "oryzon": {
        "nombre": "Oryzon RP",
        "cfx_id": "devmyj",
        "url_join": "https://cfx.re/join/devmyj",
        "connect": "connect cfx.re/join/devmyj",
        "reinicios": ["06:00", "14:00", "22:00"],
        "color": 0xE74C3C
    },
    "checkpoint": {
        "nombre": "Check point",
        "cfx_id": "33bye8",
        "url_join": "https://cfx.re/join/33bye8",
        "connect": "connect cfx.re/join/33bye8",
        "reinicios": ["05:00", "13:00", "21:00"],
        "color": 0x3498DB
    },
    "origenls": {
        "nombre": "Origen LS",
        "cfx_id": "krkbr6",
        "url_join": "https://cfx.re/join/krkbr6",
        "connect": "connect cfx.re/join/krkbr6",
        "reinicios": ["08:00", "16:00", "00:00"],
        "color": 0x2ECC71
    },
    "familyrp": {
        "nombre": "FamilyRP",
        "cfx_id": "mlr53a",
        "url_join": "https://cfx.re/join/mlr53a",
        "connect": "connect cfx.re/join/mlr53a",
        "reinicios": ["04:00", "12:00", "20:00"],
        "color": 0xF1C40F
    }
}

JUEGOS_CONFIG = [
    {"clave": "fivem", "nombre": "FiveM", "emoji": "🚓", "rol": "FiveM", "canal_kw": "fivem"},
    {"clave": "fortnite", "nombre": "Fortnite", "emoji": "🔫", "rol": "Fortnite", "canal_kw": "fornite"},
    {"clave": "repo", "nombre": "R.E.P.O.", "emoji": "📦", "rol": "R.E.P.O.", "canal_kw": "repo"},
    {"clave": "minecraft", "nombre": "Minecraft", "emoji": "⛏️", "rol": "Minecraft", "canal_kw": "minecraft"},
    {"clave": "valorant", "nombre": "Valorant", "emoji": "🎯", "rol": "Valorant", "canal_kw": "valorant"},
    {"clave": "amongus", "nombre": "Among Us", "emoji": "🚀", "rol": "Among Us", "canal_kw": "amongus"},
    {"clave": "phasmophobia", "nombre": "Phasmophobia", "emoji": "👻", "rol": "Phasmophobia", "canal_kw": "phasmofobia"},
    {"clave": "lol", "nombre": "LoL", "emoji": "⚔️", "rol": "LoL", "canal_kw": "lol"},
    {"clave": "dbd", "nombre": "Dead by Daylight", "emoji": "🔪", "rol": "Dead by Daylight", "canal_kw": "deadbydaylight"},
]

MAPA_VERSALITAS = str.maketrans({
    "ᴀ": "a", "ʙ": "b", "ᴄ": "c", "ᴅ": "d", "ᴇ": "e", "ꜰ": "f", "ɢ": "g",
    "ʜ": "h", "ɪ": "i", "ᴊ": "j", "ᴋ": "k", "ʟ": "l", "ᴍ": "m", "ɴ": "n",
    "ᴏ": "o", "ᴘ": "p", "ǫ": "q", "ʀ": "r", "ꜱ": "s", "ᴛ": "t", "ᴜ": "u",
    "ᴠ": "v", "ᴡ": "w", "ʏ": "y", "ᴢ": "z"
})


def normalizar_texto(texto: str) -> str:
    if not texto:
        return ""
    t = texto.translate(MAPA_VERSALITAS).lower()
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t


def es_owner():
    async def predicate(ctx):
        return ctx.author.id == OWNER_ID
    return commands.check(predicate)


def cargar_servidores() -> dict:
    if os.path.exists(ARCHIVO_FIVEM_JSON):
        try:
            with open(ARCHIVO_FIVEM_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
        except Exception:
            pass
    guardar_servidores(SERVIDORES_DEFAULT)
    return json.loads(json.dumps(SERVIDORES_DEFAULT))


def guardar_servidores(data: dict):
    try:
        with open(ARCHIVO_FIVEM_JSON, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error guardando JSON FiveM: {e}")


SERVIDORES_FIVEM = cargar_servidores()

app_web = Flask(__name__)


@app_web.route("/")
def home():
    return "CharletaBot activo y funcionando."


def iniciar_web():
    port = int(os.environ.get("PORT", 10000))
    app_web.run(host="0.0.0.0", port=port)


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.presences = True
intents.guilds = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

cuevas_activas = set()
canales_stats_ids = set()
cooldown_jugar_usuario = {}
contador_avisos_rol = {}
cooldown_rol_bloqueado = {}


def _consulta_sync_fivem(cfx_id: str) -> dict:
    cfx_id = cfx_id.strip().lower()
    url_api = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://servers.fivem.net",
        "Referer": "https://servers.fivem.net/"
    }

    if TIENE_CURL_CFFI:
        try:
            r = cffi_requests.get(url_api, headers=headers, impersonate="chrome", timeout=8)
            if r.status_code == 200:
                payload = r.json()
                data = payload.get("Data", {})
                if data:
                    clients = int(data.get("clients", 0))
                    max_clients = int(data.get("sv_maxclients", 0))
                    vars_srv = data.get("vars", {}) or {}
                    cola = vars_srv.get("Queue", vars_srv.get("queue", "0"))
                    hostname = re.sub(r"\^[0-9]", "", data.get("hostname", "")).strip()
                    icon_v = data.get("iconVersion")
                    logo = f"https://servers-live.fivem.net/servers/icon/{cfx_id}/{icon_v}.png" if icon_v else None
                    return {
                        "online": True,
                        "jugadores": clients,
                        "max": max_clients,
                        "cola": str(cola),
                        "hostname": hostname,
                        "logo": logo
                    }
        except Exception:
            pass

    try:
        req = urllib.request.Request(url_api, headers=headers)
        with urllib.request.urlopen(req, timeout=7) as resp:
            if resp.status == 200:
                payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
                data = payload.get("Data", {})
                if data:
                    clients = int(data.get("clients", 0))
                    max_clients = int(data.get("sv_maxclients", 0))
                    vars_srv = data.get("vars", {}) or {}
                    cola = vars_srv.get("Queue", vars_srv.get("queue", "0"))
                    hostname = re.sub(r"\^[0-9]", "", data.get("hostname", "")).strip()
                    icon_v = data.get("iconVersion")
                    logo = f"https://servers-live.fivem.net/servers/icon/{cfx_id}/{icon_v}.png" if icon_v else None
                    return {
                        "online": True,
                        "jugadores": clients,
                        "max": max_clients,
                        "cola": str(cola),
                        "hostname": hostname,
                        "logo": logo
                    }
    except Exception:
        pass

    try:
        url_join = f"https://cfx.re/join/{cfx_id}"
        if TIENE_CURL_CFFI:
            r2 = cffi_requests.get(url_join, impersonate="chrome", timeout=8)
            html = r2.text if r2.status_code == 200 else ""
        else:
            req2 = urllib.request.Request(url_join, headers={"User-Agent": headers["User-Agent"]})
            with urllib.request.urlopen(req2, timeout=7) as resp2:
                html = resp2.read().decode("utf-8", errors="ignore")
        if html:
            m = re.search(r"(\d+)\s*/\s*(\d+)", html)
            if m:
                return {
                    "online": True,
                    "jugadores": int(m.group(1)),
                    "max": int(m.group(2)),
                    "cola": "0",
                    "hostname": "",
                    "logo": None
                }
    except Exception:
        pass

    return {"online": False, "jugadores": 0, "max": 0, "cola": "0", "hostname": "", "logo": None}


async def consultar_fivem(cfx_id: str) -> dict:
    return await asyncio.to_thread(_consulta_sync_fivem, cfx_id)


def calcular_proximo_reinicio(horas_lista: list):
    if not horas_lista:
        return None, None
    ahora = datetime.now(ZONA_HORARIA)
    candidatos = []
    for h_str in horas_lista:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += timedelta(days=1)
            candidatos.append((dt, h_str.strip()))
        except Exception:
            continue
    if not candidatos:
        return None, None
    candidatos.sort(key=lambda x: x[0])
    dt_prox, hora_txt = candidatos[0]
    diff = dt_prox - ahora
    total_seg = int(diff.total_seconds())
    horas_f = total_seg // 3600
    mins_f = (total_seg % 3600) // 60
    return hora_txt, f"{horas_f}h {mins_f}m"


def construir_embed_reinicios() -> discord.Embed:
    ahora = datetime.now(ZONA_HORARIA)
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — FIVEM",
        description=f"Horarios oficiales en hora española (**{ahora.strftime('%H:%M')}**).\nUsa **`!reinicios`** en cualquier canal para ver la cuenta atrás exacta.",
        color=0x5865F2,
        timestamp=ahora
    )
    for clave, info in SERVIDORES_FIVEM.items():
        horas = info.get("reinicios", [])
        horas_fmt = " • ".join(f"`{h}`" for h in horas) if horas else "`Sin configurar`"
        prox_h, falta = calcular_proximo_reinicio(horas)
        detalle_prox = f"\n⏳ Próximo: **`{prox_h}`** (en **{falta}**)" if prox_h else ""
        embed.add_field(
            name=f"🚓 {info['nombre']}",
            value=f"🕒 Reinicios: {horas_fmt}{detalle_prox}\n🔗 `{info['connect']}`",
            inline=False
        )
    embed.set_footer(text="CharletaBot • Actualizado automáticamente")
    return embed


async def actualizar_canal_reinicios():
    canal = bot.get_channel(CANAL_REINICIOS_ID)
    if canal is None:
        try:
            canal = await bot.fetch_channel(CANAL_REINICIOS_ID)
        except Exception:
            return False
    embed = construir_embed_reinicios()
    try:
        async for msg in canal.history(limit=15):
            if msg.author == bot.user:
                await msg.edit(embed=embed)
                return True
        await canal.send(embed=embed)
        return True
    except Exception as e:
        print(f"Error actualizando canal reinicios: {e}")
        return False


class BotonRolJuego(discord.ui.Button):
    def __init__(self, juego_info: dict):
        super().__init__(
            label=juego_info["nombre"],
            emoji=juego_info["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{juego_info['clave']}"
        )
        self.juego_info = juego_info

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        if not guild:
            return
        nombre_rol = self.juego_info["rol"]
        rol = discord.utils.find(lambda r: normalizar_texto(r.name) == normalizar_texto(nombre_rol), guild.roles)
        if not rol:
            try:
                rol = await guild.create_role(name=nombre_rol, mentionable=True, reason="Rol de juego CharletaBot")
            except Exception:
                await interaction.response.send_message(f"❌ No pude crear o encontrar el rol **{nombre_rol}**.", ephemeral=True)
                return
        member = interaction.user
        try:
            if rol in member.roles:
                await member.remove_roles(rol, reason="Auto-rol CharletaBot")
                await interaction.response.send_message(f"➖ Te he quitado el rol **{rol.name}**.", ephemeral=True)
            else:
                await member.add_roles(rol, reason="Auto-rol CharletaBot")
                await interaction.response.send_message(f"✅ Te he puesto el rol **{rol.name}**.", ephemeral=True)
        except Exception:
            await interaction.response.send_message("❌ No tengo permisos suficientes (sube mi rol arriba en Ajustes).", ephemeral=True)


class VistaRolesJuegos(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for j in JUEGOS_CONFIG:
            self.add_item(BotonRolJuego(j))


class SelectServidorIP(discord.ui.Select):
    def __init__(self):
        opciones = []
        for clave, info in list(SERVIDORES_FIVEM.items())[:25]:
            horas_txt = " / ".join(info.get("reinicios", [])) or "Sin horarios"
            opciones.append(
                discord.SelectOption(
                    label=info["nombre"],
                    value=clave,
                    description=f"Reinicios: {horas_txt[:80]}",
                    emoji="🚓"
                )
            )
        super().__init__(
            placeholder="Selecciona un servidor de FiveM...",
            min_values=1,
            max_values=1,
            options=opciones,
            custom_id="select_servidor_ip"
        )

    async def callback(self, interaction: discord.Interaction):
        clave = self.values[0]
        info = SERVIDORES_FIVEM.get(clave)
        if not info:
            await interaction.response.send_message("❌ Ese servidor ya no está en la lista.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        estado = await consultar_fivem(info["cfx_id"])
        if estado["online"]:
            estado_txt = f"🟢 **Online** — `{estado['jugadores']}/{estado['max']}` jugadores (Cola: `{estado['cola']}`)"
        else:
            estado_txt = "🔴 **Offline / Sin respuesta**"

        horas = info.get("reinicios", [])
        horas_fmt = " • ".join(f"`{h}`" for h in horas) if horas else "`Sin configurar`"
        prox_h, falta = calcular_proximo_reinicio(horas)
        prox_txt = f"\n⏳ **Próximo reinicio:** `{prox_h}` (en **{falta}**)" if prox_h else ""

        embed = discord.Embed(
            title=f"🚓 {info['nombre']}",
            description=(
                f"{estado_txt}\n\n"
                f"📋 **F8 Connect:**\n```{info['connect']}```\n"
                f"🕒 **Reinicios:** {horas_fmt}{prox_txt}"
            ),
            color=info.get("color", 0x2ECC71)
        )
        if estado.get("logo"):
            embed.set_thumbnail(url=estado["logo"])

        vista_link = discord.ui.View()
        vista_link.add_item(discord.ui.Button(label=f"Conectar a {info['nombre']}", url=info["url_join"], style=discord.ButtonStyle.link, emoji="🚀"))
        await interaction.followup.send(embed=embed, view=vista_link, ephemeral=True)


class VistaIP(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.add_item(SelectServidorIP())


def buscar_categoria_bienvenidos(guild: discord.Guild):
    for cat in guild.categories:
        norm = normalizar_texto(cat.name)
        if "bienvenidos" in norm:
            return cat
    return None


def buscar_categoria_stats(guild: discord.Guild):
    for cat in guild.categories:
        norm = normalizar_texto(cat.name)
        if "estadisticas" in norm:
            return cat
    return None


def buscar_canal_creador_cueva(guild: discord.Guild):
    for vc in guild.voice_channels:
        norm = normalizar_texto(vc.name)
        if "crear" in norm and "cueva" in norm:
            return vc
    return None


async def ejecutar_setup_stats(guild: discord.Guild):
    global canales_stats_ids
    cats = [c for c in guild.categories if "estadisticas" in normalizar_texto(c.name)]
    cat_stats = cats[0] if cats else None
    for extra in cats[1:]:
        for ch in extra.channels:
            try:
                await ch.delete()
            except Exception:
                pass
        try:
            await extra.delete()
        except Exception:
            pass

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True)
    }
    miembro_oculto = guild.get_member(OCULTAR_STATS_ID)
    if miembro_oculto:
        overwrites[miembro_oculto] = discord.PermissionOverwrite(view_channel=False, connect=False)

    if not cat_stats:
        cat_stats = await guild.create_category("[ 📊 ] ESTADÍSTICAS [ 📊 ]", overwrites=overwrites, position=0)
    else:
        await cat_stats.edit(name="[ 📊 ] ESTADÍSTICAS [ 📊 ]", overwrites=overwrites, position=0)

    total_miembros = guild.member_count or len(guild.members)
    en_linea = sum(1 for m in guild.members if m.status != discord.Status.offline)
    en_llamada = sum(len(vc.members) for vc in guild.voice_channels if vc.category_id != cat_stats.id)

    objetivos = [
        ("miembros", f"👥┆ᴍɪᴇᴍʙʀᴏꜱ: {total_miembros}"),
        ("linea", f"🟢┆ᴇɴ-ʟɪɴᴇᴀ: {en_linea}"),
        ("llamada", f"🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ: {en_llamada}"),
    ]

    existentes = list(cat_stats.voice_channels)
    for ch in cat_stats.text_channels:
        try:
            await ch.delete()
        except Exception:
            pass

    usados = set()
    nuevos_ids = set()
    for kw, nombre_nuevo in objetivos:
        encontrado = None
        for vc in existentes:
            if vc.id in usados:
                continue
            if kw in normalizar_texto(vc.name):
                encontrado = vc
                usados.add(vc.id)
                break
        if encontrado:
            await encontrado.edit(name=nombre_nuevo, overwrites=overwrites)
            nuevos_ids.add(encontrado.id)
        else:
            nuevo_vc = await guild.create_voice_channel(nombre_nuevo, category=cat_stats, overwrites=overwrites)
            nuevos_ids.add(nuevo_vc.id)
        await asyncio.sleep(0.35)

    for vc in existentes:
        if vc.id not in usados:
            try:
                await vc.delete()
            except Exception:
                pass

    canales_stats_ids = nuevos_ids


async def ejecutar_setup_guias(guild: discord.Guild):
    cat = buscar_categoria_bienvenidos(guild)
    if not cat:
        cat = await guild.create_category("[ 😄 ] ʙɪᴇɴᴠᴇɴɪᴅᴏꜱ- [ 😟 ]")

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, manage_channels=True)
    }

    guias_def = [
        (
            "juegos",
            "📖┆ɢᴜɪᴀ-ᴊᴜᴇɢᴏꜱ",
            discord.Embed(
                title="📖 GUÍA DE JUEGOS Y BÚSQUEDA DE EQUIPO",
                description=(
                    "1️⃣ Ve a **`#🌈｜RANGOS`** y pulsa los botones de los juegos que juegas para recibir su rol.\n"
                    "2️⃣ Para avisar a la gente de un juego, escribe en cualquier chat:\n"
                    "• `jugar fivem` • `jugar fortnite` • `jugar repo`\n"
                    "• `jugar minecraft` • `jugar valorant` • `jugar amongus`\n"
                    "• `jugar phasmophobia` • `jugar lol` • `jugar dbd`\n\n"
                    "⏳ **Reglas anti-spam:**\n"
                    "• Tienes **1m 30s** de enfriamiento entre avisos.\n"
                    "• Tras **2 avisos seguidos** a un mismo juego, ese rol descansa **10 minutos**."
                ),
                color=0x9B59B6
            )
        ),
        (
            "fivem",
            "🚓┆ɢᴜɪᴀ-ꜰɪᴠᴇᴍ",
            discord.Embed(
                title="🚓 GUÍA DE SERVIDORES FIVEM",
                description=(
                    "• **`ip`** → Abre el menú desplegable de servidores con botón directo para entrar y copiar el `connect`.\n"
                    "• **`!estado`** → Muestra en tiempo real los jugadores conectados, capacidad y cola de cada servidor.\n"
                    "• **`!reinicios`** → Muestra cuánto falta exactamente para el próximo reinicio de cada servidor en hora española."
                ),
                color=0xE74C3C
            )
        ),
        (
            "voz",
            "🔊┆ɢᴜɪᴀ-ᴠᴏᴢ",
            discord.Embed(
                title="🔊 GUÍA DE CUEVAS DE VOZ PRIVADAS",
                description=(
                    "• Entra en el canal de voz **`➕┆ᴄʀᴇᴀʀ-ᴄᴜᴇᴠᴀ`**.\n"
                    "• El bot creará automáticamente tu propia sala privada (`🔊 Cueva de TuNombre`) y te moverá dentro.\n"
                    "• Como creador tienes permisos para gestionar tu sala mientras estés dentro.\n"
                    "• Cuando todos salgan y quede vacía, la cueva se elimina sola."
                ),
                color=0x3498DB
            )
        ),
        (
            "estadisticas",
            "📊┆ɢᴜɪᴀ-ᴇꜱᴛᴀᴅɪꜱᴛɪᴄᴀꜱ",
            discord.Embed(
                title="📊 GUÍA DE ESTADÍSTICAS EN VIVO",
                description=(
                    "Arriba del servidor verás la sección **`[ 📊 ] ESTADÍSTICAS [ 📊 ]`** con los contadores en directo:\n"
                    "• **`👥┆ᴍɪᴇᴍʙʀᴏꜱ`** → Total de miembros en el servidor.\n"
                    "• **`🟢┆ᴇɴ-ʟɪɴᴇᴀ`** → Usuarios conectados/activos ahora mismo.\n"
                    "• **`🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ`** → Personas hablando en canales de voz.\n\n"
                    "*(Son canales informativos bloqueados, no se puede entrar en ellos).* "
                ),
                color=0x2ECC71
            )
        ),
        (
            "comandos",
            "🛠️┆ɢᴜɪᴀ-ᴄᴏᴍᴀɴᴅᴏꜱ",
            discord.Embed(
                title="🛠️ RESUMEN DE COMANDOS DEL SERVIDOR",
                description=(
                    "**Para todos los miembros:**\n"
                    "• `ip` → Conectar a servidores FiveM.\n"
                    "• `!estado` → Ver jugadores conectados en FiveM.\n"
                    "• `!reinicios` → Ver cuenta atrás para los reinicios.\n"
                    "• `jugar <juego>` → Avisar al rol de un juego para echar partida."
                ),
                color=0xF1C40F
            )
        )
    ]

    for kw, nombre_canal, embed in guias_def:
        canal_obj = None
        for ch in cat.text_channels:
            norm = normalizar_texto(ch.name)
            if "bienvenidos" in norm or "rangos" in norm or "reinicios" in norm:
                continue
            if kw in norm:
                canal_obj = ch
                break

        if not canal_obj:
            canal_obj = await guild.create_text_channel(nombre_canal, category=cat, overwrites=overwrites)
        else:
            await canal_obj.edit(name=nombre_canal, overwrites=overwrites)

        try:
            async for msg in canal_obj.history(limit=10):
                if msg.author == bot.user:
                    await msg.delete()
        except Exception:
            pass

        await canal_obj.send(embed=embed)
        await asyncio.sleep(0.5)


async def ejecutar_setup_roles(guild: discord.Guild):
    canal = bot.get_channel(CANAL_RANGOS_ID)
    if canal is None:
        try:
            canal = await bot.fetch_channel(CANAL_RANGOS_ID)
        except Exception:
            canal = discord.utils.find(lambda c: "rangos" in normalizar_texto(c.name), guild.text_channels)
    if not canal:
        return False

    try:
        async for msg in canal.history(limit=20):
            if msg.author == bot.user:
                await msg.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 SELECCIÓN DE ROLES DE JUEGOS",
        description=(
            "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles jugar.\n"
            "Así recibirás aviso cuando alguien escriba **`jugar <juego>`** en el chat."
        ),
        color=0x5865F2
    )
    await canal.send(embed=embed, view=VistaRolesJuegos())
    return True


async def ejecutar_setup_cueva(guild: discord.Guild):
    vc = buscar_canal_creador_cueva(guild)
    if not vc:
        await guild.create_voice_channel("➕┆ᴄʀᴇᴀʀ-ᴄᴜᴇᴠᴀ")
    else:
        await vc.edit(name="➕┆ᴄʀᴇᴀʀ-ᴄᴜᴇᴠᴀ")


@tasks.loop(minutes=6)
async def tarea_actualizar_stats():
    for guild in bot.guilds:
        cat = buscar_categoria_stats(guild)
        if cat:
            try:
                await ejecutar_setup_stats(guild)
            except Exception as e:
                print(f"Error en bucle stats: {e}")


@tasks.loop(minutes=10)
async def tarea_actualizar_reinicios():
    try:
        await actualizar_canal_reinicios()
    except Exception as e:
        print(f"Error en bucle reinicios: {e}")


@bot.event
async def on_ready():
    bot.add_view(VistaRolesJuegos())
    for guild in bot.guilds:
        cat = buscar_categoria_stats(guild)
        if cat:
            for vc in cat.voice_channels:
                canales_stats_ids.add(vc.id)
    if not tarea_actualizar_stats.is_running():
        tarea_actualizar_stats.start()
    if not tarea_actualizar_reinicios.is_running():
        tarea_actualizar_reinicios.start()
    print(f"✅ {bot.user} conectado y listo.")


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if after.channel and after.channel.id in canales_stats_ids:
        try:
            await member.move_to(None, reason="Canal informativo de estadísticas bloqueado")
        except Exception:
            pass
        return

    if after.channel:
        norm = normalizar_texto(after.channel.name)
        if "crear" in norm and "cueva" in norm:
            guild = member.guild
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
                member: discord.PermissionOverwrite(manage_channels=True, move_members=True, mute_members=True, deafen_members=True, connect=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True)
            }
            try:
                nueva_cueva = await guild.create_voice_channel(
                    name=f"🔊 Cueva de {member.display_name}",
                    category=after.channel.category,
                    overwrites=overwrites
                )
                cuevas_activas.add(nueva_cueva.id)
                await member.move_to(nueva_cueva)
            except Exception as e:
                print(f"Error creando cueva: {e}")

    if before.channel and before.channel.id in cuevas_activas:
        if len(before.channel.members) == 0:
            cuevas_activas.discard(before.channel.id)
            try:
                await before.channel.delete(reason="Cueva vacía")
            except Exception:
                pass


@bot.command(name="setupall")
@es_owner()
async def cmd_setupall(ctx):
    aviso = await ctx.send("⚙️ **Configurando todo el servidor...** dame unos segundos.")
    await ejecutar_setup_stats(ctx.guild)
    await ejecutar_setup_guias(ctx.guild)
    await ejecutar_setup_roles(ctx.guild)
    await ejecutar_setup_cueva(ctx.guild)
    await actualizar_canal_reinicios()
    await aviso.edit(content="✅ **¡Todo el servidor ha quedado configurado al 100 %!** (Estadísticas, 5 guías, 9 botones de roles, `➕┆ᴄʀᴇᴀʀ-ᴄᴜᴇᴠᴀ` y horarios FiveM).")


@bot.command(name="deleteall", aliases=["delall"])
@es_owner()
async def cmd_deleteall(ctx):
    global canales_stats_ids
    aviso = await ctx.send("🧹 **Desmontando todo lo creado por el bot...**")
    guild = ctx.guild

    for cat in list(guild.categories):
        if "estadisticas" in normalizar_texto(cat.name):
            for ch in list(cat.channels):
                try:
                    await ch.delete()
                except Exception:
                    pass
            try:
                await cat.delete()
            except Exception:
                pass
    canales_stats_ids.clear()

    cat_b = buscar_categoria_bienvenidos(guild)
    if cat_b:
        for ch in list(cat_b.text_channels):
            norm = normalizar_texto(ch.name)
            if "bienvenidos" in norm or "rangos" in norm or "reinicios" in norm:
                continue
            if any(k in norm for k in ["juegos", "fivem", "voz", "estadisticas", "comandos"]):
                try:
                    await ch.delete()
                except Exception:
                    pass

    for vc in list(guild.voice_channels):
        norm = normalizar_texto(vc.name)
        if ("crear" in norm and "cueva" in norm) or vc.id in cuevas_activas:
            if len(vc.members) == 0:
                cuevas_activas.discard(vc.id)
                try:
                    await vc.delete()
                except Exception:
                    pass

    for cid in [CANAL_RANGOS_ID, CANAL_REINICIOS_ID]:
        canal = bot.get_channel(cid)
        if canal:
            try:
                async for msg in canal.history(limit=20):
                    if msg.author == bot.user:
                        await msg.delete()
            except Exception:
                pass

    await aviso.edit(content="✅ **Limpieza completada.** Todos los canales y tarjetas creados por el bot han sido eliminados.")


@bot.command(name="setupstats")
@es_owner()
async def cmd_setupstats(ctx):
    await ejecutar_setup_stats(ctx.guild)
    await ctx.send("✅ **Estadísticas superiores creadas y actualizadas.**", delete_after=6)


@bot.command(name="delstats")
@es_owner()
async def cmd_delstats(ctx):
    global canales_stats_ids
    for cat in list(ctx.guild.categories):
        if "estadisticas" in normalizar_texto(cat.name):
            for ch in list(cat.channels):
                try:
                    await ch.delete()
                except Exception:
                    pass
            try:
                await cat.delete()
            except Exception:
                pass
    canales_stats_ids.clear()
    await ctx.send("🗑️ **Sección de estadísticas eliminada.**", delete_after=6)


@bot.command(name="setupguias")
@es_owner()
async def cmd_setupguias(ctx):
    await ejecutar_setup_guias(ctx.guild)
    await ctx.send("✅ **Las 5 guías han sido creadas y rellenadas.**", delete_after=6)


@bot.command(name="setuproles")
@es_owner()
async def cmd_setuproles(ctx):
    ok = await ejecutar_setup_roles(ctx.guild)
    if ok:
        await ctx.send("✅ **Tarjeta de roles publicada en `#🌈｜RANGOS`.**", delete_after=6)
    else:
        await ctx.send("❌ No encontré el canal de rangos.", delete_after=6)


@bot.command(name="setupreinicios")
@es_owner()
async def cmd_setupreinicios(ctx):
    ok = await actualizar_canal_reinicios()
    if ok:
        await ctx.send("✅ **Tabla de horarios FiveM actualizada.**", delete_after=6)
    else:
        await ctx.send("❌ No encontré el canal de reinicios.", delete_after=6)


@bot.command(name="setupcueva")
@es_owner()
async def cmd_setupcueva(ctx):
    await ejecutar_setup_cueva(ctx.guild)
    await ctx.send("✅ **Canal `➕┆ᴄʀᴇᴀʀ-ᴄᴜᴇᴠᴀ` listo.**", delete_after=6)


@bot.command(name="estado")
async def cmd_estado(ctx):
    msg_esp = await ctx.send("🔄 Consultando servidores FiveM en vivo...")
    embed = discord.Embed(
        title="📡 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x2ECC71,
        timestamp=datetime.now(ZONA_HORARIA)
    )
    for clave, info in SERVIDORES_FIVEM.items():
        est = await consultar_fivem(info["cfx_id"])
        if est["online"]:
            val = f"🟢 **Online** — `{est['jugadores']}/{est['max']}` jugadores | Cola: `{est['cola']}`\n🔗 `{info['connect']}`"
        else:
            val = f"🔴 **Offline / Sin respuesta**\n🔗 `{info['connect']}`"
        embed.add_field(name=f"🚓 {info['nombre']}", value=val, inline=False)
    await msg_esp.edit(content=None, embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx, sub: str = None, clave_srv: str = None, *horas):
    if sub and sub.lower() == "set":
        if ctx.author.id != OWNER_ID:
            return
        if not clave_srv or not horas:
            await ctx.send("Uso: `!reinicios set <oryzon|checkpoint|origenls|familyrp> 06:00 14:00 22:00`")
            return
        k = normalizar_texto(clave_srv)
        if k not in SERVIDORES_FIVEM:
            await ctx.send(f"❌ Servidor no encontrado. Disponibles: `{', '.join(SERVIDORES_FIVEM.keys())}`")
            return
        SERVIDORES_FIVEM[k]["reinicios"] = list(horas)
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios()
        await ctx.send(f"✅ Horarios de **{SERVIDORES_FIVEM[k]['nombre']}** actualizados a: `{' • '.join(horas)}`")
        return

    embed = construir_embed_reinicios()
    await ctx.send(embed=embed)


@bot.command(name="resetcd")
@es_owner()
async def cmd_resetcd(ctx):
    cooldown_jugar_usuario.clear()
    contador_avisos_rol.clear()
    cooldown_rol_bloqueado.clear()
    await ctx.send("✅ **Cooldowns de `jugar` reiniciados.**", delete_after=5)


@bot.command(name="ban")
@es_owner()
async def cmd_ban_md(ctx, user_id: int):
    if not isinstance(ctx.channel, discord.DMChannel):
        return
    for guild in bot.guilds:
        try:
            await guild.ban(discord.Object(id=user_id), reason="Acción ejecutada por el propietario")
            await ctx.send(f"🔨 Usuario `{user_id}` baneado en **{guild.name}**.")
            return
        except Exception as e:
            await ctx.send(f"❌ Error en **{guild.name}**: `{e}`")


@bot.command(name="unban")
@es_owner()
async def cmd_unban_md(ctx, user_id: int):
    if not isinstance(ctx.channel, discord.DMChannel):
        return
    for guild in bot.guilds:
        try:
            await guild.unban(discord.Object(id=user_id), reason="Acción ejecutada por el propietario")
            await ctx.send(f"🕊️ Usuario `{user_id}` desbaneado en **{guild.name}**.")
            return
        except Exception as e:
            await ctx.send(f"❌ Error en **{guild.name}**: `{e}`")


@bot.command(name="kick")
@es_owner()
async def cmd_kick_md(ctx, user_id: int):
    if not isinstance(ctx.channel, discord.DMChannel):
        return
    for guild in bot.guilds:
        member = guild.get_member(user_id)
        if member:
            try:
                await member.kick(reason="Acción ejecutada por el propietario")
                await ctx.send(f"👢 Usuario `{user_id}` expulsado de **{guild.name}**.")
                return
            except Exception as e:
                await ctx.send(f"❌ Error en **{guild.name}**: `{e}`")
    await ctx.send(f"❌ No encontré al usuario `{user_id}` en el servidor.")


@bot.command(name="suspense")
@es_owner()
async def cmd_suspense_md(ctx):
    if not isinstance(ctx.channel, discord.DMChannel):
        return
    quitados = 0
    for guild in bot.guilds:
        member = guild.get_member(OWNER_ID)
        if member and member.is_timed_out():
            try:
                await member.timeout(None)
                quitados += 1
            except Exception as e:
                await ctx.send(f"❌ No pude quitar aislamiento en **{guild.name}**: `{e}`")
    if quitados:
        await ctx.send("✅ **Aislamiento retirado.**")
    else:
        await ctx.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = message.content.strip()
    norm = normalizar_texto(contenido)

    if message.guild:
        if norm == "ip":
            embed = discord.Embed(
                title="🚓 CONEXIÓN DIRECTA — SERVIDORES FIVEM",
                description="Elige un servidor en el desplegable de abajo para ver su estado en vivo, próximos reinicios y botón directo de conexión.",
                color=0x2ECC71
            )
            await message.channel.send(embed=embed, view=VistaIP())
            return

        if norm.startswith("ip anadir ") or norm.startswith("ip añadir "):
            if message.author.id != OWNER_ID:
                return
            partes = contenido.split()
            if len(partes) < 4:
                await message.channel.send("Uso: `ip añadir <Nombre> <cfx_id> [06:00 14:00 22:00]`")
                return
            nombre_srv = partes[2]
            cfx_raw = partes[3].split("/")[-1].strip().lower()
            horas_srv = partes[4:] if len(partes) > 4 else []
            clave = re.sub(r"[^a-z0-9]", "", normalizar_texto(nombre_srv)) or cfx_raw
            SERVIDORES_FIVEM[clave] = {
                "nombre": nombre_srv,
                "cfx_id": cfx_raw,
                "url_join": f"https://cfx.re/join/{cfx_raw}",
                "connect": f"connect cfx.re/join/{cfx_raw}",
                "reinicios": horas_srv,
                "color": 0x9B59B6
            }
            guardar_servidores(SERVIDORES_FIVEM)
            await actualizar_canal_reinicios()
            await message.channel.send(f"✅ Servidor **{nombre_srv}** (`{cfx_raw}`) añadido y guardado.")
            return

        if norm.startswith("ip borrar "):
            if message.author.id != OWNER_ID:
                return
            partes = contenido.split(maxsplit=2)
            if len(partes) < 3:
                await message.channel.send("Uso: `ip borrar <clave_o_nombre>`")
                return
            objetivo = re.sub(r"[^a-z0-9]", "", normalizar_texto(partes[2]))
            encontrado = None
            for k, v in SERVIDORES_FIVEM.items():
                if objetivo == k or objetivo in re.sub(r"[^a-z0-9]", "", normalizar_texto(v["nombre"])):
                    encontrado = k
                    break
            if encontrado:
                nombre_borrado = SERVIDORES_FIVEM.pop(encontrado)["nombre"]
                guardar_servidores(SERVIDORES_FIVEM)
                await actualizar_canal_reinicios()
                await message.channel.send(f"🗑️ Servidor **{nombre_borrado}** eliminado.")
            else:
                await message.channel.send("❌ No encontré ese servidor en la lista.")
            return

        if norm.startswith("jugar "):
            busqueda = norm.replace("jugar ", "", 1).strip()
            juego_sel = None
            for j in JUEGOS_CONFIG:
                if busqueda in [j["clave"], normalizar_texto(j["nombre"]), j["canal_kw"]]:
                    juego_sel = j
                    break
            if juego_sel:
                ahora_ts = time.time()
                uid = message.author.id
                if uid != OWNER_ID:
                    ult_u = cooldown_jugar_usuario.get(uid, 0)
                    if ahora_ts - ult_u < 90:
                        rest = int(90 - (ahora_ts - ult_u))
                        await message.channel.send(f"⏳ Espera **{rest}s** antes de volver a lanzar un aviso.", delete_after=5)
                        return
                    bloq = cooldown_rol_bloqueado.get(juego_sel["clave"], 0)
                    if ahora_ts < bloq:
                        rest_m = int((bloq - ahora_ts) // 60) + 1
                        await message.channel.send(f"🛑 El rol **{juego_sel['nombre']}** está en descanso (**{rest_m} min**).", delete_after=6)
                        return

                canal_destino = discord.utils.find(
                    lambda c: juego_sel["canal_kw"] in normalizar_texto(c.name),
                    message.guild.text_channels
                ) or message.channel

                rol_destino = discord.utils.find(
                    lambda r: normalizar_texto(r.name) == normalizar_texto(juego_sel["rol"]),
                    message.guild.roles
                )

                cooldown_jugar_usuario[uid] = ahora_ts
                cnt = contador_avisos_rol.get(juego_sel["clave"], 0) + 1
                if cnt >= 2:
                    cooldown_rol_bloqueado[juego_sel["clave"]] = ahora_ts + 600
                    contador_avisos_rol[juego_sel["clave"]] = 0
                else:
                    contador_avisos_rol[juego_sel["clave"]] = cnt

                mencion = rol_destino.mention if rol_destino else f"**@{juego_sel['nombre']}**"
                await canal_destino.send(
                    f"{juego_sel['emoji']} {mencion} — **{message.author.display_name}** está buscando gente para jugar a **{juego_sel['nombre']}**."
                )
                if canal_destino.id != message.channel.id:
                    await message.channel.send(f"📣 Aviso enviado en {canal_destino.mention}.", delete_after=5)
                return

    await bot.process_commands(message)


try:
    import susto_charleta
    susto_charleta.setup(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except ImportError:
    print("ℹ️ Módulo susto_charleta no presente (opcional).")
except Exception as e:
    print(f"⚠️ Error cargando susto_charleta: {e}")


if __name__ == "__main__":
    TOKEN = os.getenv("TOKEN") or os.getenv("DISCORD_TOKEN") or os.getenv("BOT_TOKEN")
    if not TOKEN:
        print("❌ ERROR: Falta la variable de entorno TOKEN / DISCORD_TOKEN.")
    else:
        threading.Thread(target=iniciar_web, daemon=True).start()
        bot.run(TOKEN)
