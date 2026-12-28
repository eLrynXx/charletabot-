import os
import re
import json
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
except ImportError:
    TIENE_CURL_CFFI = False

import urllib.request

OWNER_ID = 1476943581276147743
OCULTAR_STATS_ID = 933767465580777513

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566

ZONA_HORARIA = ZoneInfo("Europe/Madrid")
ARCHIVO_SERVIDORES = "servidores_fivem.json"

SERVIDORES_DEFAULT = {
    "oryzon": {
        "nombre": "Oryzon RP",
        "cfx_id": "devmyj",
        "url_join": "https://cfx.re/join/devmyj",
        "connect": "connect cfx.re/join/devmyj",
        "reinicios": ["06:00", "14:00", "22:00"],
        "color": 0x9B59B6,
    },
    "checkpoint": {
        "nombre": "Check point",
        "cfx_id": "33bye8",
        "url_join": "https://cfx.re/join/33bye8",
        "connect": "connect cfx.re/join/33bye8",
        "reinicios": ["05:00", "13:00", "21:00"],
        "color": 0xE67E22,
    },
    "origenls": {
        "nombre": "Origen LS",
        "cfx_id": "krkbr6",
        "url_join": "https://cfx.re/join/krkbr6",
        "connect": "connect cfx.re/join/krkbr6",
        "reinicios": ["08:00", "16:00", "00:00"],
        "color": 0x2ECC71,
    },
    "familyrp": {
        "nombre": "FamilyRP",
        "cfx_id": "mlr53a",
        "url_join": "https://cfx.re/join/mlr53a",
        "connect": "connect cfx.re/join/mlr53a",
        "reinicios": ["04:00", "12:00", "20:00"],
        "color": 0x3498DB,
    },
}

JUEGOS_CONFIG = [
    {
        "key": "fivem",
        "label": "FiveM",
        "emoji": "🚓",
        "aliases": ["fivem", "gta", "gtav", "rp", "roleplay"],
        "canal_keys": ["fivem"],
        "rol_keys": ["fivem"],
        "color": 0xF39C12,
    },
    {
        "key": "fortnite",
        "label": "Fortnite",
        "emoji": "🪂",
        "aliases": ["fortnite", "fornite", "fn"],
        "canal_keys": ["fornite", "fortnite"],
        "rol_keys": ["fortnite", "fornite"],
        "color": 0x3498DB,
    },
    {
        "key": "repo",
        "label": "R.E.P.O.",
        "emoji": "🤖",
        "aliases": ["repo", "r.e.p.o", "r.e.p.o."],
        "canal_keys": ["repo"],
        "rol_keys": ["repo", "r.e.p.o"],
        "color": 0xE67E22,
    },
    {
        "key": "minecraft",
        "label": "Minecraft",
        "emoji": "⛏️",
        "aliases": ["minecraft", "mc", "maincra"],
        "canal_keys": ["minecraft"],
        "rol_keys": ["minecraft"],
        "color": 0x2ECC71,
    },
    {
        "key": "valorant",
        "label": "Valorant",
        "emoji": "🎯",
        "aliases": ["valorant", "valo"],
        "canal_keys": ["valorant"],
        "rol_keys": ["valorant"],
        "color": 0xE74C3C,
    },
    {
        "key": "amongus",
        "label": "Among Us",
        "emoji": "🚀",
        "aliases": ["amongus", "among", "among us"],
        "canal_keys": ["amongus", "among"],
        "rol_keys": ["among", "amongus"],
        "color": 0xC0392B,
    },
    {
        "key": "phasmophobia",
        "label": "Phasmophobia",
        "emoji": "👻",
        "aliases": ["phasmophobia", "phasmofobia", "phasmo"],
        "canal_keys": ["phasmofobia", "phasmophobia"],
        "rol_keys": ["phasmo", "phasmofobia", "phasmophobia"],
        "color": 0x8E44AD,
    },
    {
        "key": "lol",
        "label": "LoL",
        "emoji": "⚔️",
        "aliases": ["lol", "league", "league of legends"],
        "canal_keys": ["lol"],
        "rol_keys": ["lol", "league"],
        "color": 0x1ABC9C,
    },
    {
        "key": "dbd",
        "label": "Dead by Daylight",
        "emoji": "🪝",
        "aliases": ["dbd", "deadbydaylight", "dead by daylight"],
        "canal_keys": ["deadbydaylight", "dbd"],
        "rol_keys": ["dead", "dbd", "deadbydaylight"],
        "color": 0x7F8C8D,
    },
]

MAPA_VERSALITAS = str.maketrans({
    "ᴀ": "a", "ʙ": "b", "ᴄ": "c", "ᴅ": "d", "ᴇ": "e", "ꜰ": "f", "ɢ": "g",
    "ʜ": "h", "ɪ": "i", "ᴊ": "j", "ᴋ": "k", "ʟ": "l", "ᴍ": "m", "ɴ": "n",
    "ᴏ": "o", "ᴘ": "p", "ǫ": "q", "ʀ": "r", "ꜱ": "s", "ᴛ": "t", "ᴜ": "u",
    "ᴠ": "v", "ᴡ": "w", "x": "x", "ʏ": "y", "ᴢ": "z",
})


def normalizar_texto(texto: str) -> str:
    if not texto:
        return ""
    t = texto.translate(MAPA_VERSALITAS).lower()
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t


def cargar_servidores() -> dict:
    if os.path.exists(ARCHIVO_SERVIDORES):
        try:
            with open(ARCHIVO_SERVIDORES, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
        except Exception:
            pass
    guardar_servidores(SERVIDORES_DEFAULT)
    return json.loads(json.dumps(SERVIDORES_DEFAULT))


def guardar_servidores(data: dict) -> None:
    try:
        with open(ARCHIVO_SERVIDORES, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error guardando servidores_fivem.json: {e}")


SERVIDORES_FIVEM = cargar_servidores()

app = Flask(__name__)


@app.route("/")
def home():
    return "CharletaBot activo y operando."


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.presences = True
intents.voice_states = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

cuevas_temporales = set()
cooldown_usuario_juego = {}
avisos_consecutivos_juego = {}
cooldown_bloqueo_juego = {}


def _consultar_fivem_sync(cfx_id: str) -> dict:
    url_api = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://servers.fivem.net",
        "Referer": "https://servers.fivem.net/",
    }

    if TIENE_CURL_CFFI:
        try:
            r = cffi_requests.get(url_api, headers=headers, impersonate="chrome120", timeout=8)
            if r.status_code == 200:
                payload = r.json()
                data = payload.get("Data", {})
                if data:
                    clients = int(data.get("clients", 0))
                    max_clients = int(data.get("sv_maxclients", data.get("svMaxclients", 0)))
                    vars_dict = data.get("vars", {}) or {}
                    cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
                    hostname = data.get("hostname", "")
                    hostname = re.sub(r"\^[0-9]", "", str(hostname)).strip()
                    icon_v = data.get("iconVersion")
                    logo = f"https://servers-frontend.fivem.net/api/servers/icon/{cfx_id}/{icon_v}.png" if icon_v else None
                    return {
                        "online": True,
                        "jugadores": clients,
                        "max": max_clients,
                        "cola": str(cola),
                        "hostname": hostname,
                        "logo": logo,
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
                    max_clients = int(data.get("sv_maxclients", data.get("svMaxclients", 0)))
                    vars_dict = data.get("vars", {}) or {}
                    cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
                    hostname = re.sub(r"\^[0-9]", "", str(data.get("hostname", ""))).strip()
                    icon_v = data.get("iconVersion")
                    logo = f"https://servers-frontend.fivem.net/api/servers/icon/{cfx_id}/{icon_v}.png" if icon_v else None
                    return {
                        "online": True,
                        "jugadores": clients,
                        "max": max_clients,
                        "cola": str(cola),
                        "hostname": hostname,
                        "logo": logo,
                    }
    except Exception:
        pass

    try:
        jina_url = f"https://r.jina.ai/http://cfx.re/join/{cfx_id}"
        req = urllib.request.Request(jina_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=9) as resp:
            txt = resp.read().decode("utf-8", errors="ignore")
            m = re.search(r"people_outline\s+(\d+)", txt)
            if m:
                return {
                    "online": True,
                    "jugadores": int(m.group(1)),
                    "max": 0,
                    "cola": "0",
                    "hostname": "",
                    "logo": None,
                }
    except Exception:
        pass

    return {"online": False, "jugadores": 0, "max": 0, "cola": "0", "hostname": "", "logo": None}


async def obtener_estado_fivem(cfx_id: str) -> dict:
    return await asyncio.to_thread(_consultar_fivem_sync, cfx_id)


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
    siguiente_dt, etiqueta = candidatos[0]
    diff = siguiente_dt - ahora
    total_min = int(diff.total_seconds() // 60)
    horas = total_min // 60
    minutos = total_min % 60
    return etiqueta, f"{horas}h {minutos}m"


def construir_embed_reinicios() -> discord.Embed:
    ahora_str = datetime.now(ZONA_HORARIA).strftime("%H:%M")
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO • FIVEM",
        description=(
            f"Horarios oficiales en **hora española (`Europe/Madrid`)** • Actualizado a las **`{ahora_str}`**\n"
            "──────────────────────────────"
        ),
        color=0x5865F2,
    )
    for key, srv in SERVIDORES_FIVEM.items():
        horas = srv.get("reinicios", [])
        horas_fmt = " • ".join(f"`{h}`" for h in horas) if horas else "`Sin configurar`"
        etiqueta, falta = calcular_proximo_reinicio(horas)
        prox_txt = f"⏳ Próximo: **`{etiqueta}`** (en **{falta}**)" if etiqueta else "⏳ Próximo: `No definido`"
        embed.add_field(
            name=f"🚓 {srv['nombre']}",
            value=f"🕒 **Horas:** {horas_fmt}\n{prox_txt}\n🔗 `{srv['connect']}`",
            inline=False,
        )
    embed.set_footer(text="CharletaBot • Se actualiza automáticamente")
    return embed


async def actualizar_canal_reinicios(guild: discord.Guild):
    canal = guild.get_channel(CANAL_REINICIOS_ID)
    if not canal:
        for ch in guild.text_channels:
            if "reinicios" in normalizar_texto(ch.name):
                canal = ch
                break
    if not canal:
        return False

    embed = construir_embed_reinicios()
    mensaje_bot = None
    try:
        async for msg in canal.history(limit=15):
            if msg.author.id == bot.user.id:
                mensaje_bot = msg
                break
        if mensaje_bot:
            await mensaje_bot.edit(embed=embed)
        else:
            await canal.send(embed=embed)
        return True
    except Exception as e:
        print(f"Error actualizando canal de reinicios: {e}")
        return False


class BotonJuego(discord.ui.Button):
    def __init__(self, juego_cfg: dict):
        super().__init__(
            label=juego_cfg["label"],
            emoji=juego_cfg["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{juego_cfg['key']}",
        )
        self.juego_cfg = juego_cfg

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        rol_objetivo = None
        for r in guild.roles:
            r_norm = normalizar_texto(r.name)
            if any(k in r_norm for k in self.juego_cfg["rol_keys"]):
                rol_objetivo = r
                break

        if not rol_objetivo:
            try:
                rol_objetivo = await guild.create_role(
                    name=f"{self.juego_cfg['emoji']} {self.juego_cfg['label']}",
                    mentionable=True,
                    reason="Rol de juego creado automáticamente por CharletaBot",
                )
            except Exception:
                await interaction.response.send_message(
                    "❌ No encontré el rol y no tengo permisos para crearlo.", ephemeral=True
                )
                return

        try:
            if rol_objetivo in member.roles:
                await member.remove_roles(rol_objetivo, reason="Auto-rol juegos")
                await interaction.response.send_message(
                    f"➖ Te he quitado el rol **{rol_objetivo.name}**.", ephemeral=True
                )
            else:
                await member.add_roles(rol_objetivo, reason="Auto-rol juegos")
                await interaction.response.send_message(
                    f"✅ Te he puesto el rol **{rol_objetivo.name}**.", ephemeral=True
                )
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ Sube el rol de **CharletaBot** por encima de los roles de juegos en Ajustes del Servidor.",
                ephemeral=True,
            )


class VistaRolesJuegos(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for juego in JUEGOS_CONFIG:
            self.add_item(BotonJuego(juego))


class SelectorServidorIP(discord.ui.Select):
    def __init__(self):
        options = []
        for key, srv in list(SERVIDORES_FIVEM.items())[:25]:
            horas_txt = " • ".join(srv.get("reinicios", [])) or "Sin horario"
            options.append(
                discord.SelectOption(
                    label=srv["nombre"],
                    value=key,
                    description=f"Reinicios: {horas_txt}"[:100],
                    emoji="🚓",
                )
            )
        super().__init__(
            placeholder="🔽 Elige un servidor de FiveM para ver su IP y estado...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="select_servidor_fivem_ip",
        )

    async def callback(self, interaction: discord.Interaction):
        key = self.values[0]
        srv = SERVIDORES_FIVEM.get(key)
        if not srv:
            await interaction.response.send_message("❌ Ese servidor ya no está en la lista.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        estado = await obtener_estado_fivem(srv["cfx_id"])

        if estado["online"]:
            max_txt = f"/{estado['max']}" if estado["max"] else ""
            estado_txt = f"🟢 **Online** — **`{estado['jugadores']}{max_txt}`** jugadores (Cola: `{estado['cola']}`)"
        else:
            estado_txt = "🔴 **Sin respuesta directa** *(usa el botón de abajo para entrar)*"

        etiqueta, falta = calcular_proximo_reinicio(srv.get("reinicios", []))
        horas_fmt = " • ".join(f"`{h}`" for h in srv.get("reinicios", [])) or "`No definidos`"
        prox_txt = f"`{etiqueta}` (en **{falta}**)" if etiqueta else "`No definido`"

        embed = discord.Embed(
            title=f"🚓 {srv['nombre']}",
            description=(
                f"📡 **Estado:** {estado_txt}\n"
                f"⏰ **Reinicios:** {horas_fmt}\n"
                f"⏳ **Próximo reinicio:** {prox_txt}\n\n"
                f"📋 **Consola F8:**\n```text\n{srv['connect']}\n```"
            ),
            color=srv.get("color", 0x2ECC71),
        )
        if estado.get("logo"):
            embed.set_thumbnail(url=estado["logo"])

        vista_btn = discord.ui.View()
        vista_btn.add_item(
            discord.ui.Button(
                label=f"Entrar a {srv['nombre']}",
                url=srv["url_join"],
                style=discord.ButtonStyle.link,
                emoji="🚀",
            )
        )
        await interaction.followup.send(embed=embed, view=vista_btn, ephemeral=True)


class VistaMenuIP(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        if SERVIDORES_FIVEM:
            self.add_item(SelectorServidorIP())


def buscar_categoria_bienvenidos(guild: discord.Guild):
    for cat in guild.categories:
        if "bienvenidos" in normalizar_texto(cat.name):
            return cat
    return None


def buscar_categoria_estadisticas(guild: discord.Guild):
    cats = [c for c in guild.categories if "estadisticas" in normalizar_texto(c.name)]
    return cats


async def ejecutar_setup_stats(guild: discord.Guild) -> str:
    cats = buscar_categoria_estadisticas(guild)
    cat_principal = cats[0] if cats else None

    for extra in cats[1:]:
        for ch in list(extra.channels):
            try:
                await ch.delete(reason="Limpieza de categoría duplicada")
            except Exception:
                pass
        try:
            await extra.delete(reason="Limpieza de categoría duplicada")
        except Exception:
            pass

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True),
    }
    miembro_oculto = guild.get_member(OCULTAR_STATS_ID)
    if miembro_oculto:
        overwrites[miembro_oculto] = discord.PermissionOverwrite(view_channel=False, connect=False)

    if not cat_principal:
        cat_principal = await guild.create_category(
            name="[ 📊 ] ESTADÍSTICAS [ 📊 ]",
            overwrites=overwrites,
            position=0,
            reason="Setup estadísticas CharletaBot",
        )
    else:
        try:
            await cat_principal.edit(overwrites=overwrites, position=0)
        except Exception:
            pass

    total_miembros = guild.member_count or len(guild.members)
    en_linea = sum(1 for m in guild.members if m.status != discord.Status.offline)
    en_llamada = sum(len(vc.members) for vc in guild.voice_channels)

    objetivos = [
        ("miembros", f"👥┆ᴍɪᴇᴍʙʀᴏꜱ: {total_miembros}"),
        ("en-linea", f"🟢┆ᴇɴ-ʟɪɴᴇᴀ: {en_linea}"),
        ("en-llamada", f"🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ: {en_llamada}"),
    ]

    canales_existentes = list(cat_principal.voice_channels)
    usados = set()

    for clave, nombre_nuevo in objetivos:
        encontrado = None
        for vc in canales_existentes:
            if vc.id in usados:
                continue
            if clave in normalizar_texto(vc.name):
                encontrado = vc
                break
        if encontrado:
            usados.add(encontrado.id)
            try:
                await encontrado.edit(name=nombre_nuevo, overwrites=overwrites)
            except Exception:
                pass
        else:
            try:
                nuevo_vc = await guild.create_voice_channel(
                    name=nombre_nuevo,
                    category=cat_principal,
                    overwrites=overwrites,
                    reason="Contador en vivo CharletaBot",
                )
                usados.add(nuevo_vc.id)
            except Exception:
                pass

    for vc in canales_existentes:
        if vc.id not in usados:
            try:
                await vc.delete(reason="Limpieza de contador obsoleto")
            except Exception:
                pass

    return f"📊 **Estadísticas:** {total_miembros} miembros • {en_linea} en línea • {en_llamada} en llamada."


async def ejecutar_setup_guias(guild: discord.Guild) -> str:
    cat = buscar_categoria_bienvenidos(guild)
    if not cat:
        cat = await guild.create_category(name="[ 😄 ] ʙɪᴇɴᴠᴇɴɪᴅᴏꜱ- [ 😟 ]")

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True),
    }

    guias_def = [
        {
            "key": "juegos",
            "nombre": "📖┆ɢᴜɪᴀ-ᴊᴜᴇɢᴏꜱ",
            "titulo": "📖 GUÍA DE JUEGOS Y AVISOS DE PARTIDA",
            "desc": (
                "Usa nuestros comandos rápidos para buscar gente con quien jugar sin molestar a quienes no tienen ese juego:\n\n"
                "1️⃣ **Ponte tus roles:** Entra en <#1476985011650691172> y pulsa los botones de tus juegos favoritos.\n"
                "2️⃣ **Avisa para jugar:** Escribe **`jugar <juego>`** en cualquier chat (por ejemplo: `jugar fivem`, `jugar repo`, `jugar valorant`).\n"
                "3️⃣ **Juegos disponibles:** FiveM, Fortnite, R.E.P.O., Minecraft, Valorant, Among Us, Phasmophobia, LoL y Dead by Daylight.\n\n"
                "⏳ *Para evitar spam, cada aviso tiene un cooldown de 1m 30s (y 10m tras 2 avisos seguidos).*"
            ),
            "color": 0x2ECC71,
        },
        {
            "key": "fivem",
            "nombre": "🚓┆ɢᴜɪᴀ-ꜰɪᴠᴇᴍ",
            "titulo": "🚓 GUÍA DE SERVIDORES FIVEM",
            "desc": (
                "Consulta en tiempo real la conexión, jugadores y reinicios de nuestros servidores habituales:\n\n"
                "• **`ip`** — Abre el menú desplegable con botón directo de conexión (`cfx.re/join/...`) y comando F8.\n"
                "• **`!estado`** — Muestra los jugadores conectados en vivo, slots y cola.\n"
                "• **`!reinicios`** — Indica cuánto falta exactamente para el próximo reinicio de cada servidor."
            ),
            "color": 0xF39C12,
        },
        {
            "key": "voz",
            "nombre": "🔊┆ɢᴜɪᴀ-ᴠᴏᴢ",
            "titulo": "🔊 GUÍA DE CUEVAS DE VOZ PRIVADAS",
            "desc": (
                "Crea tu propia sala de voz privada en un segundo sin llenar el servidor de canales vacíos:\n\n"
                "1️⃣ Entra en el canal de voz **`➕┆ᴄʀᴇᴀʀ-ᴄᴜᴇᴠᴀ`**.\n"
                "2️⃣ **CharletaBot** creará automáticamente una sala con tu nombre y te moverá dentro.\n"
                "3️⃣ Cuando todos salgáis de la sala, **se eliminará automáticamente**."
            ),
            "color": 0x9B59B6,
        },
        {
            "key": "estadisticas",
            "nombre": "📊┆ɢᴜɪᴀ-ᴇꜱᴛᴀᴅɪꜱᴛɪᴄᴀꜱ",
            "titulo": "📊 CONTADORES EN VIVO DEL SERVIDOR",
            "desc": (
                "En la parte superior del servidor verás la sección **`[ 📊 ] ESTADÍSTICAS [ 📊 ]`** con los datos actualizados automáticamente cada pocos minutos:\n\n"
                "• **👥 Miembros totales** del servidor.\n"
                "• **🟢 Usuarios en línea** actualmente.\n"
                "• **🔊 Usuarios en llamada** conectados en salas de voz."
            ),
            "color": 0x3498DB,
        },
        {
            "key": "comandos",
            "nombre": "🛠️┆ɢᴜɪᴀ-ᴄᴏᴍᴀɴᴅᴏꜱ",
            "titulo": "🛠️ CHULETA RÁPIDA DE COMANDOS",
            "desc": (
                "**Comandos para todos los miembros:**\n"
                "• **`ip`** — Desplegable con enlace directo a servidores FiveM.\n"
                "• **`!estado`** — Estado y jugadores en vivo de FiveM.\n"
                "• **`!reinicios`** — Cuenta atrás para el próximo reinicio.\n"
                "• **`jugar <juego>`** — Menciona al rol del juego en su canal para echar partida."
            ),
            "color": 0xE67E22,
        },
    ]

    creados = 0
    for g in guias_def:
        canal = None
        for ch in cat.text_channels:
            ch_norm = normalizar_texto(ch.name)
            if "bienvenidos" in ch_norm or "rangos" in ch_norm:
                continue
            if g["key"] in ch_norm:
                canal = ch
                break

        if not canal:
            canal = await guild.create_text_channel(
                name=g["nombre"],
                category=cat,
                overwrites=overwrites,
                reason=f"Setup guía {g['key']}",
            )
            await asyncio.sleep(0.5)
        else:
            try:
                await canal.edit(name=g["nombre"], overwrites=overwrites)
            except Exception:
                pass

        try:
            await canal.purge(limit=10, check=lambda m: m.author.id == bot.user.id)
        except Exception:
            pass

        embed = discord.Embed(title=g["titulo"], description=g["desc"], color=g["color"])
        embed.set_footer(text="CharletaBot • Información del servidor")
        await canal.send(embed=embed)
        creados += 1
        await asyncio.sleep(0.4)

    return f"📖 **Guías:** {creados} canales publicados dentro de `{cat.name}`."


async def ejecutar_setup_roles(guild: discord.Guild) -> str:
    canal = guild.get_channel(CANAL_RANGOS_ID)
    if not canal:
        for ch in guild.text_channels:
            if "rangos" in normalizar_texto(ch.name):
                canal = ch
                break
    if not canal:
        cat = buscar_categoria_bienvenidos(guild)
        canal = await guild.create_text_channel(name="🌈｜RANGOS", category=cat)

    try:
        await canal.purge(limit=15, check=lambda m: m.author.id == bot.user.id)
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 SELECCIONA TUS JUEGOS FAVORITOS",
        description=(
            "Pulsa en los botones de abajo para **ponerte o quitarte** el rol de cada juego.\n"
            "Así recibirás aviso solo cuando alguien busque gente para jugar a lo tuyo.\n\n"
            "🚓 **FiveM** • 🪂 **Fortnite** • 🤖 **R.E.P.O.**\n"
            "⛏️ **Minecraft** • 🎯 **Valorant** • 🚀 **Among Us**\n"
            "👻 **Phasmophobia** • ⚔️ **LoL** • 🪝 **Dead by Daylight**"
        ),
        color=0x5865F2,
    )
    embed.set_footer(text="CharletaBot • Pulsa de nuevo un botón para quitarte el rol")
    await canal.send(embed=embed, view=VistaRolesJuegos())
    return f"🎮 **Roles:** Tarjeta de 9 juegos publicada en {canal.mention}."


async def ejecutar_setup_cueva(guild: discord.Guild) -> str:
    for vc in guild.voice_channels:
        if "crear" in normalizar_texto(vc.name) and "cueva" in normalizar_texto(vc.name):
            return f"🔊 **Cuevas de voz:** Ya existía `{vc.name}`."

    cat_destino = None
    for cat in guild.categories:
        if "voz" in normalizar_texto(cat.name) or "cueva" in normalizar_texto(cat.name) or "general" in normalizar_texto(cat.name):
            cat_destino = cat
            break

    nuevo_vc = await guild.create_voice_channel(
        name="➕┆ᴄʀᴇᴀʀ-ᴄᴜᴇᴠᴀ",
        category=cat_destino,
        reason="Setup canal creador de cuevas CharletaBot",
    )
    return f"🔊 **Cuevas de voz:** Canal `{nuevo_vc.name}` creado."


@tasks.loop(minutes=6)
async def bucle_estadisticas():
    for guild in bot.guilds:
        if buscar_categoria_estadisticas(guild):
            try:
                await ejecutar_setup_stats(guild)
            except Exception as e:
                print(f"Error en bucle_estadisticas: {e}")


@tasks.loop(minutes=15)
async def bucle_reinicios():
    for guild in bot.guilds:
        try:
            await actualizar_canal_reinicios(guild)
        except Exception as e:
            print(f"Error en bucle_reinicios: {e}")


@bot.event
async def on_ready():
    bot.add_view(VistaRolesJuegos())
    bot.add_view(VistaMenuIP())
    if not bucle_estadisticas.is_running():
        bucle_estadisticas.start()
    if not bucle_reinicios.is_running():
        bucle_reinicios.start()
    print(f"✅ CharletaBot conectado como {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if member.bot:
        return

    if after.channel and after.channel.category:
        if "estadisticas" in normalizar_texto(after.channel.category.name):
            try:
                await member.move_to(None, reason="Canal de estadísticas solo lectura")
            except Exception:
                pass
            return

    if after.channel:
        nombre_norm = normalizar_texto(after.channel.name)
        if "crear" in nombre_norm and "cueva" in nombre_norm:
            guild = member.guild
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
                member: discord.PermissionOverwrite(
                    view_channel=True, connect=True, manage_channels=True, move_members=True
                ),
                guild.me: discord.PermissionOverwrite(
                    view_channel=True, connect=True, manage_channels=True, move_members=True
                ),
            }
            try:
                cueva = await guild.create_voice_channel(
                    name=f"🔊┆ᴄᴜᴇᴠᴀ-ᴅᴇ-{member.display_name[:18]}",
                    category=after.channel.category,
                    overwrites=overwrites,
                    reason="Cueva temporal privada",
                )
                cuevas_temporales.add(cueva.id)
                await member.move_to(cueva)
            except Exception as e:
                print(f"Error creando cueva: {e}")

    if before.channel and before.channel.id in cuevas_temporales:
        if len(before.channel.members) == 0:
            cuevas_temporales.discard(before.channel.id)
            try:
                await before.channel.delete(reason="Cueva temporal vacía")
            except Exception:
                pass


@bot.command(name="setupall")
@commands.has_permissions(administrator=True)
async def cmd_setupall(ctx: commands.Context):
    aviso = await ctx.send("⚙️ **Configurando todo el servidor...** dame unos segundos.")
    r1 = await ejecutar_setup_stats(ctx.guild)
    r2 = await ejecutar_setup_guias(ctx.guild)
    r3 = await ejecutar_setup_roles(ctx.guild)
    r4 = await ejecutar_setup_cueva(ctx.guild)
    ok_rein = await actualizar_canal_reinicios(ctx.guild)
    r5 = "⏰ **Reinicios FiveM:** Tabla actualizada." if ok_rein else "⏰ **Reinicios FiveM:** Canal `#reinicios-fivem` no encontrado."

    embed = discord.Embed(
        title="✅ TODO EL SERVIDOR CONFIGURADO",
        description=f"{r1}\n{r2}\n{r3}\n{r4}\n{r5}",
        color=0x2ECC71,
    )
    await aviso.edit(content=None, embed=embed)


@bot.command(name="deleteall", aliases=["delall"])
@commands.has_permissions(administrator=True)
async def cmd_deleteall(ctx: commands.Context):
    aviso = await ctx.send("🧹 **Desmontando configuración del bot...**")
    guild = ctx.guild
    borrados = 0

    for cat in buscar_categoria_estadisticas(guild):
        for ch in list(cat.channels):
            try:
                await ch.delete(reason="deleteall CharletaBot")
                borrados += 1
            except Exception:
                pass
        try:
            await cat.delete(reason="deleteall CharletaBot")
        except Exception:
            pass

    cat_bienv = buscar_categoria_bienvenidos(guild)
    claves_guia = ("juegos", "fivem", "voz", "estadisticas", "comandos")
    if cat_bienv:
        for ch in list(cat_bienv.text_channels):
            ch_norm = normalizar_texto(ch.name)
            if "bienvenidos" in ch_norm or "rangos" in ch_norm:
                continue
            if any(k in ch_norm for k in claves_guia):
                try:
                    await ch.delete(reason="deleteall guías CharletaBot")
                    borrados += 1
                except Exception:
                    pass

    for vc in list(guild.voice_channels):
        v_norm = normalizar_texto(vc.name)
        if ("crear" in v_norm and "cueva" in v_norm) or vc.id in cuevas_temporales:
            try:
                await vc.delete(reason="deleteall cuevas CharletaBot")
                borrados += 1
            except Exception:
                pass
    cuevas_temporales.clear()

    for cid in (CANAL_RANGOS_ID, CANAL_REINICIOS_ID):
        canal = guild.get_channel(cid)
        if canal:
            try:
                await canal.purge(limit=15, check=lambda m: m.author.id == bot.user.id)
            except Exception:
                pass

    await aviso.edit(
        content=f"✅ **Limpieza completada:** Se eliminaron **{borrados}** canales del bot y se vaciaron las tarjetas de Rangos y Reinicios."
    )


@bot.command(name="setupstats")
@commands.has_permissions(administrator=True)
async def cmd_setupstats(ctx: commands.Context):
    res = await ejecutar_setup_stats(ctx.guild)
    await ctx.send(f"✅ {res}")


@bot.command(name="delstats")
@commands.has_permissions(administrator=True)
async def cmd_delstats(ctx: commands.Context):
    cats = buscar_categoria_estadisticas(ctx.guild)
    if not cats:
        await ctx.send("ℹ️ No hay ninguna categoría de estadísticas creada.")
        return
    for cat in cats:
        for ch in list(cat.channels):
            try:
                await ch.delete()
            except Exception:
                pass
        try:
            await cat.delete()
        except Exception:
            pass
    await ctx.send("🗑️ Categoría de estadísticas eliminada.")


@bot.command(name="setupguias")
@commands.has_permissions(administrator=True)
async def cmd_setupguias(ctx: commands.Context):
    res = await ejecutar_setup_guias(ctx.guild)
    await ctx.send(f"✅ {res}")


@bot.command(name="setuproles")
@commands.has_permissions(administrator=True)
async def cmd_setuproles(ctx: commands.Context):
    res = await ejecutar_setup_roles(ctx.guild)
    await ctx.send(f"✅ {res}")


@bot.command(name="setupcueva")
@commands.has_permissions(administrator=True)
async def cmd_setupcueva(ctx: commands.Context):
    res = await ejecutar_setup_cueva(ctx.guild)
    await ctx.send(f"✅ {res}")


@bot.command(name="setupreinicios")
@commands.has_permissions(administrator=True)
async def cmd_setupreinicios(ctx: commands.Context):
    ok = await actualizar_canal_reinicios(ctx.guild)
    if ok:
        await ctx.send("✅ Tabla de reinicios actualizada en el canal.")
    else:
        await ctx.send("❌ No encontré el canal `#reinicios-fivem`.")


@bot.command(name="estado")
async def cmd_estado(ctx: commands.Context):
    msg_esp = await ctx.send("📡 Consultando servidores de FiveM en vivo...")
    embed = discord.Embed(
        title="📊 ESTADO EN VIVO • SERVIDORES FIVEM",
        color=0x2ECC71,
    )
    for key, srv in SERVIDORES_FIVEM.items():
        est = await obtener_estado_fivem(srv["cfx_id"])
        if est["online"]:
            max_txt = f"/{est['max']}" if est["max"] else ""
            val = (
                f"🟢 **Online** — **`{est['jugadores']}{max_txt}`** jugadores\n"
                f"⏳ Cola: `{est['cola']}` • 🔗 `{srv['connect']}`"
            )
        else:
            val = f"🔴 **Sin respuesta directa**\n🔗 `{srv['connect']}`"
        embed.add_field(name=f"🚓 {srv['nombre']}", value=val, inline=False)
    embed.set_footer(text="CharletaBot • Datos en tiempo real")
    await msg_esp.edit(content=None, embed=embed)


@bot.group(name="reinicios", invoke_without_command=True)
async def cmd_reinicios(ctx: commands.Context):
    embed = construir_embed_reinicios()
    await ctx.send(embed=embed)


@cmd_reinicios.command(name="editar")
@commands.has_permissions(administrator=True)
async def cmd_reinicios_editar(ctx: commands.Context):
    ok = await actualizar_canal_reinicios(ctx.guild)
    if ok:
        await ctx.send("✅ Tabla fija de `#reinicios-fivem` actualizada.")
    else:
        await ctx.send("❌ No encontré `#reinicios-fivem`.")


@cmd_reinicios.command(name="set")
@commands.has_permissions(administrator=True)
async def cmd_reinicios_set(ctx: commands.Context, servidor: str, *horas: str):
    srv_norm = normalizar_texto(servidor)
    clave_encontrada = None
    for k, v in SERVIDORES_FIVEM.items():
        if srv_norm in k or srv_norm in normalizar_texto(v["nombre"]):
            clave_encontrada = k
            break
    if not clave_encontrada:
        await ctx.send("❌ No encontré ese servidor en la lista.")
        return

    horas_validas = [h.strip() for h in horas if re.match(r"^\d{1,2}:\d{2}$", h.strip())]
    if not horas_validas:
        await ctx.send("❌ Indica al menos una hora válida en formato `HH:MM` (ej: `!reinicios set oryzon 06:00 14:00 22:00`).")
        return

    SERVIDORES_FIVEM[clave_encontrada]["reinicios"] = horas_validas
    guardar_servidores(SERVIDORES_FIVEM)
    await actualizar_canal_reinicios(ctx.guild)
    await ctx.send(
        f"✅ Horarios de **{SERVIDORES_FIVEM[clave_encontrada]['nombre']}** actualizados a: "
        + " • ".join(f"`{h}`" for h in horas_validas)
    )


@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx: commands.Context):
    cooldown_usuario_juego.clear()
    avisos_consecutivos_juego.clear()
    cooldown_bloqueo_juego.clear()
    await ctx.send("✅ Cooldowns del comando `jugar` reiniciados.")


async def gestionar_ip_texto(message: discord.Message):
    contenido = message.content.strip()
    partes = contenido.split()
    if len(partes) == 1:
        embed = discord.Embed(
            title="🚓 SERVIDORES FIVEM • CONEXIÓN DIRECTA",
            description="Selecciona un servidor en el menú de abajo para ver su **estado en vivo**, **reinicios** y **botón directo de entrada**.",
            color=0x5865F2,
        )
        await message.channel.send(embed=embed, view=VistaMenuIP())
        return

    sub = partes[1].lower()
    if sub in ("añadir", "anadir", "add"):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("❌ Solo administradores pueden añadir servidores.")
            return
        if len(partes) < 4:
            await message.channel.send("❌ Uso: `ip añadir <Nombre> <cfx_id_o_enlace> [06:00 14:00 22:00]`")
            return
        nombre = partes[2]
        raw_cfx = partes[3].rstrip("/").split("/")[-1].lower()
        horas = [h for h in partes[4:] if re.match(r"^\d{1,2}:\d{2}$", h)]
        key = re.sub(r"[^a-z0-9]", "", normalizar_texto(nombre)) or raw_cfx
        SERVIDORES_FIVEM[key] = {
            "nombre": nombre,
            "cfx_id": raw_cfx,
            "url_join": f"https://cfx.re/join/{raw_cfx}",
            "connect": f"connect cfx.re/join/{raw_cfx}",
            "reinicios": horas,
            "color": 0x1ABC9C,
        }
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(message.guild)
        await message.channel.send(f"✅ Servidor **{nombre}** (`cfx.re/join/{raw_cfx}`) guardado y actualizado.")
        return

    if sub in ("borrar", "eliminar", "del", "remove"):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("❌ Solo administradores pueden borrar servidores.")
            return
        if len(partes) < 3:
            await message.channel.send("❌ Uso: `ip borrar <Nombre>`")
            return
        objetivo = normalizar_texto(" ".join(partes[2:]))
        clave_borrar = None
        for k, v in SERVIDORES_FIVEM.items():
            if objetivo in k or objetivo in normalizar_texto(v["nombre"]):
                clave_borrar = k
                break
        if not clave_borrar:
            await message.channel.send("❌ No encontré ese servidor.")
            return
        eliminado = SERVIDORES_FIVEM.pop(clave_borrar)
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(message.guild)
        await message.channel.send(f"🗑️ Servidor **{eliminado['nombre']}** eliminado.")


async def gestionar_jugar_texto(message: discord.Message):
    texto_norm = normalizar_texto(message.content.strip())
    resto = texto_norm[5:].strip()
    if not resto:
        return

    juego_cfg = None
    for j in JUEGOS_CONFIG:
        if any(alias == resto or alias in resto for alias in j["aliases"]):
            juego_cfg = j
            break
    if not juego_cfg:
        return

    ahora = datetime.now().timestamp()
    uid = message.author.id
    jkey = juego_cfg["key"]

    bloqueo_hasta = cooldown_bloqueo_juego.get((uid, jkey), 0)
    if ahora < bloqueo_hasta:
        restante = int(bloqueo_hasta - ahora)
        await message.channel.send(
            f"⏳ {message.author.mention}, espera **{restante // 60}m {restante % 60}s** antes de volver a avisar para **{juego_cfg['label']}**.",
            delete_after=8,
        )
        return

    ultimo_uso = cooldown_usuario_juego.get((uid, jkey), 0)
    if ahora - ultimo_uso < 90:
        restante = int(90 - (ahora - ultimo_uso))
        await message.channel.send(
            f"⏳ {message.author.mention}, espera **{restante}s** para volver a tirar el aviso de **{juego_cfg['label']}**.",
            delete_after=8,
        )
        return

    guild = message.guild
    canal_juego = None
    for ch in guild.text_channels:
        c_norm = normalizar_texto(ch.name)
        if "guia" in c_norm:
            continue
        if any(ck in c_norm for ck in juego_cfg["canal_keys"]):
            canal_juego = ch
            break
    if not canal_juego:
        canal_juego = message.channel

    rol_juego = None
    for r in guild.roles:
        r_norm = normalizar_texto(r.name)
        if any(rk in r_norm for rk in juego_cfg["rol_keys"]):
            rol_juego = r
            break

    mencion = rol_juego.mention if rol_juego else f"**@{juego_cfg['label']}**"
    embed = discord.Embed(
        title=f"{juego_cfg['emoji']} ¡BUSCANDO GENTE PARA {juego_cfg['label'].upper()}!",
        description=f"{message.author.mention} está buscando gente para jugar a **{juego_cfg['label']}**.\n¡Métete a llamada si te apuntas!",
        color=juego_cfg["color"],
    )
    await canal_juego.send(content=mencion, embed=embed)

    if canal_juego.id != message.channel.id:
        await message.channel.send(
            f"📣 Aviso enviado en {canal_juego.mention} para **{juego_cfg['label']}**.",
            delete_after=6,
        )

    cooldown_usuario_juego[(uid, jkey)] = ahora
    conteo = avisos_consecutivos_juego.get((uid, jkey), 0) + 1
    if conteo >= 2:
        avisos_consecutivos_juego[(uid, jkey)] = 0
        cooldown_bloqueo_juego[(uid, jkey)] = ahora + 600
    else:
        avisos_consecutivos_juego[(uid, jkey)] = conteo


async def gestionar_comandos_md(message: discord.Message):
    if message.author.id != OWNER_ID:
        return

    partes = message.content.strip().split()
    if not partes:
        return
    cmd = partes[0].lower()

    if cmd == "!suspense":
        hechos = 0
        for guild in bot.guilds:
            miembro = guild.get_member(OWNER_ID)
            if miembro and miembro.is_timed_out():
                try:
                    await miembro.timeout(None)
                    hechos += 1
                except Exception:
                    pass
        if hechos:
            await message.channel.send("✅ Aislamiento retirado.")
        else:
            await message.channel.send("ℹ️ No estabas aislado en ningún servidor.")
        return

    if cmd in ("!ban", "!unban", "!kick"):
        if len(partes) < 2 or not partes[1].isdigit():
            await message.channel.send(f"❌ Uso: `{cmd} <ID_USUARIO>`")
            return
        target_id = int(partes[1])
        ejecutado = False
        for guild in bot.guilds:
            if not guild.get_member(OWNER_ID):
                continue
            try:
                if cmd == "!ban":
                    miembro = guild.get_member(target_id)
                    if miembro:
                        await miembro.ban(delete_message_days=0)
                        ejecutado = True
                elif cmd == "!unban":
                    user_obj = discord.Object(id=target_id)
                    await guild.unban(user_obj)
                    ejecutado = True
                elif cmd == "!kick":
                    miembro = guild.get_member(target_id)
                    if miembro:
                        await miembro.kick()
                        ejecutado = True
            except Exception as e:
                await message.channel.send(f"⚠️ Error en `{guild.name}`: `{e}`")
                return

        if ejecutado:
            await message.channel.send(f"✅ Comando `{cmd}` ejecutado sobre `{target_id}`.")
        else:
            await message.channel.send(f"❌ No pude ejecutar `{cmd}` sobre `{target_id}`.")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if message.guild is None:
        await gestionar_comandos_md(message)
        await bot.process_commands(message)
        return

    contenido_lower = message.content.strip().lower()
    if contenido_lower == "ip" or contenido_lower.startswith("ip "):
        await gestionar_ip_texto(message)
        return

    if contenido_lower.startswith("jugar "):
        await gestionar_jugar_texto(message)
        return

    await bot.process_commands(message)


try:
    import susto_charleta
    if hasattr(susto_charleta, "setup"):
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
        threading.Thread(target=run_web, daemon=True).start()
        bot.run(TOKEN)
