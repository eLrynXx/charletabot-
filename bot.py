import os
import re
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error
import discord
from discord.ext import commands, tasks
from flask import Flask
import threading

try:
    from curl_cffi import requests as cffi_requests
    HAS_CURL_CFFI = True
except Exception:
    HAS_CURL_CFFI = True
    HAS_CURL_CFFI = False

ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743
OCULTAR_STATS_ID = 933767465580777513

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566

NOMBRE_CAT_BIENVENIDOS = "[ 😁 ] BIENVENIDOS- [ 🥵 ]"
NOMBRE_CAT_STATS = "[ 📊 ] ESTADÍSTICAS [ 📊 ]"

CANALES_GUIAS_DEF = [
    ("📖┆ɢᴜɪᴀ-ᴊᴜᴇɢᴏꜱ", "juegos"),
    ("🚓┆ɢᴜɪᴀ-ꜰɪᴠᴇᴍ", "fivem"),
    ("🔊┆ɢᴜɪᴀ-ᴠᴏᴢ", "voz"),
    ("📊┆ɢᴜɪᴀ-ᴇꜱᴛᴀᴅɪꜱᴛɪᴄᴀꜱ", "estadisticas"),
    ("🛠️┆ɢᴜɪᴀ-ᴄᴏᴍᴀɴᴅᴏꜱ", "comandos"),
]

NOMBRES_GUIAS_ANTIGUOS = {
    "📖・guia-juegos", "🚓・guia-fivem", "🔊・guia-voz",
    "📊・guia-estadisticas", "🛠️・guia-comandos",
    "📖┆ɢᴜɪᴀ-ᴊᴜᴇɢᴏꜱ", "🚓┆ɢᴜɪᴀ-ꜰɪᴠᴇᴍ", "🔊┆ɢᴜɪᴀ-ᴠᴏᴢ",
    "📊┆ɢᴜɪᴀ-ᴇꜱᴛᴀᴅɪꜱᴛɪᴄᴀꜱ", "🛠️┆ɢᴜɪᴀ-ᴄᴏᴍᴀɴᴅᴏꜱ",
}

ARCHIVO_SERVIDORES = "servidores_fivem.json"

SERVIDORES_DEFAULT = {
    "Oryzon RP": {
        "cfx_id": "devmyj",
        "url": "https://cfx.re/join/devmyj",
        "url_join": "https://cfx.re/join/devmyj",
        "connect": "connect cfx.re/join/devmyj",
        "reinicios": ["06:00", "14:00", "22:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/devmyj/0.png",
        "color": 0x9B59B6,
    },
    "Check point": {
        "cfx_id": "33bye8",
        "url": "https://cfx.re/join/33bye8",
        "url_join": "https://cfx.re/join/33bye8",
        "connect": "connect cfx.re/join/33bye8",
        "reinicios": ["05:00", "13:00", "21:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/33bye8/0.png",
        "color": 0xE74C3C,
    },
    "Origen LS": {
        "cfx_id": "krkbr6",
        "url": "https://cfx.re/join/krkbr6",
        "url_join": "https://cfx.re/join/krkbr6",
        "connect": "connect cfx.re/join/krkbr6",
        "reinicios": ["08:00", "16:00", "00:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/krkbr6/0.png",
        "color": 0xF1C40F,
    },
    "FamilyRP": {
        "cfx_id": "mlr53a",
        "url": "https://cfx.re/join/mlr53a",
        "url_join": "https://cfx.re/join/mlr53a",
        "connect": "connect cfx.re/join/mlr53a",
        "reinicios": ["04:00", "12:00", "20:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/mlr53a/0.png",
        "color": 0x2ECC71,
    },
}


def cargar_servidores():
    if os.path.exists(ARCHIVO_SERVIDORES):
        try:
            with open(ARCHIVO_SERVIDORES, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
        except Exception:
            pass
    return {k: dict(v) for k, v in SERVIDORES_DEFAULT.items()}


def guardar_servidores(data):
    try:
        with open(ARCHIVO_SERVIDORES, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


SERVIDORES_FIVEM = cargar_servidores()

JUEGOS = [
    {
        "id": "fivem",
        "nombre": "FiveM",
        "emoji": "🚓",
        "canal_keys": ["fivem"],
        "rol_keys": ["fivem"],
        "aliases": ["fivem", "gta", "gtarp", "roleplay"],
    },
    {
        "id": "fortnite",
        "nombre": "Fortnite",
        "emoji": "🔫",
        "canal_keys": ["fornite", "fortnite"],
        "rol_keys": ["fortnite", "fornite"],
        "aliases": ["fortnite", "fornite", "fort"],
    },
    {
        "id": "repo",
        "nombre": "R.E.P.O.",
        "emoji": "🤖",
        "canal_keys": ["repo"],
        "rol_keys": ["repo", "r.e.p.o"],
        "aliases": ["repo", "r.e.p.o", "r.e.p.o."],
    },
    {
        "id": "minecraft",
        "nombre": "Minecraft",
        "emoji": "⛏️",
        "canal_keys": ["minecraft"],
        "rol_keys": ["minecraft"],
        "aliases": ["minecraft", "mc", "maincra"],
    },
    {
        "id": "valorant",
        "nombre": "Valorant",
        "emoji": "🎯",
        "canal_keys": ["valorant"],
        "rol_keys": ["valorant"],
        "aliases": ["valorant", "valo"],
    },
    {
        "id": "amongus",
        "nombre": "Among Us",
        "emoji": "🚀",
        "canal_keys": ["amongus", "among"],
        "rol_keys": ["among us", "amongus"],
        "aliases": ["amongus", "among us", "among"],
    },
    {
        "id": "phasmophobia",
        "nombre": "Phasmophobia",
        "emoji": "👻",
        "canal_keys": ["phasmofobia", "phasmophobia"],
        "rol_keys": ["phasmophobia", "phasmofobia"],
        "aliases": ["phasmophobia", "phasmofobia", "phasmo"],
    },
    {
        "id": "lol",
        "nombre": "LoL",
        "emoji": "⚔️",
        "canal_keys": ["lol"],
        "rol_keys": ["lol", "league of legends"],
        "aliases": ["lol", "league", "league of legends"],
    },
    {
        "id": "dbd",
        "nombre": "Dead by Daylight",
        "emoji": "🔪",
        "canal_keys": ["deadbydaylight", "dbd"],
        "rol_keys": ["dead by daylight", "deadbydaylight", "dbd"],
        "aliases": ["deadbydaylight", "dead by daylight", "dbd"],
    },
]

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}
CUEVAS_ACTIVAS = set()

app = Flask(__name__)


@app.route("/")
def home():
    return "CharletaBot Online", 200


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


def es_admin(member: discord.Member) -> bool:
    if not isinstance(member, discord.Member):
        return False
    return member.guild_permissions.administrator or (member.id == OWNER_ID)


def normalizar_texto(txt: str) -> str:
    txt = txt.lower().strip()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n")):
        txt = txt.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", txt)


def buscar_servidor(nombre_buscado: str):
    if not nombre_buscado:
        return None
    obj = nombre_buscado.strip().lower()
    for k in SERVIDORES_FIVEM:
        if k.lower() == obj:
            return k
    for k in SERVIDORES_FIVEM:
        if obj in k.lower() or k.lower() in obj:
            return k
    return None


def consultar_api_fivem(cfx_id: str) -> dict:
    if not cfx_id:
        return {"online": False}

    api_url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://servers.fivem.net",
        "Referer": "https://servers.fivem.net/",
    }

    if HAS_CURL_CFFI:
        try:
            r = cffi_requests.get(api_url, headers=headers, impersonate="chrome", timeout=7)
            if r.status_code == 200:
                raw = r.json()
                data = raw.get("Data", {})
                if data:
                    vars_dict = data.get("vars", {})
                    cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
                    return {
                        "online": True,
                        "jugadores": data.get("clients", 0),
                        "max": data.get("sv_maxclients", 0),
                        "cola": str(cola),
                    }
        except Exception:
            pass

    try:
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            data = raw.get("Data", {})
            if data:
                vars_dict = data.get("vars", {})
                cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
                return {
                    "online": True,
                    "jugadores": data.get("clients", 0),
                    "max": data.get("sv_maxclients", 0),
                    "cola": str(cola),
                }
    except Exception:
        pass

    for fallback_url in (f"https://cfx.re/join/{cfx_id}", f"https://r.jina.ai/http://cfx.re/join/{cfx_id}"):
        try:
            req = urllib.request.Request(
                fallback_url,
                headers={"User-Agent": headers["User-Agent"], "Accept": "text/html,*/*"},
            )
            with urllib.request.urlopen(req, timeout=7) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
                m = re.search(r"people_outline\s*(\d+)", html)
                if not m:
                    m = re.search(r"(\d+)\s*/\s*(\d+)\s*players", html, re.IGNORECASE)
                if m:
                    jugs = int(m.group(1))
                    max_j = int(m.group(2)) if m.lastindex and m.lastindex >= 2 else 0
                    return {"online": True, "jugadores": jugs, "max": max_j, "cola": "0"}
        except Exception:
            continue

    return {"online": False}


def calcular_proximo_reinicio(lista_horas):
    if not lista_horas:
        return None
    ahora = datetime.datetime.now(ZONA_ES)
    candidatos = []
    for h_str in lista_horas:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += datetime.timedelta(days=1)
            candidatos.append((dt, f"{hh:02d}:{mm:02d}"))
        except Exception:
            continue
    if not candidatos:
        return None
    candidatos.sort(key=lambda x: x[0])
    dt_prox, hora_txt = candidatos[0]
    diff = dt_prox - ahora
    total_min = int(diff.total_seconds() // 60)
    horas = total_min // 60
    mins = total_min % 60
    return f"`{hora_txt}` (en **{horas}h {mins}m**)"


def construir_embed_reinicios():
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — SERVIDORES FIVEM",
        description=(
            "Horarios oficiales en hora española (`Europe/Madrid`).\n"
            "Consulta la cuenta atrás en vivo con `!reinicios`."
        ),
        color=0xF1C40F,
    )
    if not SERVIDORES_FIVEM:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
    else:
        for nombre, info in SERVIDORES_FIVEM.items():
            reins = info.get("reinicios", [])
            if reins:
                prox = calcular_proximo_reinicio(reins)
                horarios_fmt = " • ".join(f"`{h}`" for h in reins)
                val = f"🕒 **Horas:** {horarios_fmt}\n⏳ **Próximo:** {prox}"
            else:
                val = "🕒 **Horas:** Sin reinicios programados"
            embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)

    embed.set_footer(text="CHARLETA⭐ • Actualizado en tiempo real")
    return embed


async def actualizar_canal_reinicios(guild: discord.Guild = None):
    canal = bot.get_channel(CANAL_REINICIOS_ID)
    if canal is None:
        try:
            canal = await bot.fetch_channel(CANAL_REINICIOS_ID)
        except Exception:
            canal = None
    if canal is None and guild is not None:
        for ch in guild.text_channels:
            if "reinicio" in ch.name.lower():
                canal = ch
                break
    if canal is None:
        return False

    embed = construir_embed_reinicios()
    try:
        async for msg in canal.history(limit=20):
            if msg.author == bot.user and msg.embeds:
                await msg.edit(embed=embed)
                return True
        await canal.send(embed=embed)
        return True
    except Exception:
        return False


def obtener_categoria_bienvenidos(guild: discord.Guild):
    for cat in guild.categories:
        if cat.name.strip() == NOMBRE_CAT_BIENVENIDOS:
            return cat
    for cat in guild.categories:
        if "bienvenidos" in cat.name.lower():
            return cat
    return None


def generar_embeds_guia(clave: str):
    if clave == "juegos":
        e = discord.Embed(
            title="🎮 GUÍA DE JUEGOS Y AVISOS",
            description="Encuentra gente rápido para jugar sin tener que ir mencionando uno por uno.",
            color=0x5865F2,
        )
        e.add_field(
            name="1️⃣ Coge tus roles",
            value="Ve al canal **#🌈｜RANGOS** y pulsa los botones de los juegos a los que sueles jugar.",
            inline=False,
        )
        e.add_field(
            name="2️⃣ Avisa cuando vayas a jugar",
            value=(
                "Escribe en cualquier chat: **`jugar <juego>`**\n"
                "• **Juegos disponibles:** `fivem`, `fortnite`, `repo`, `minecraft`, `valorant`, `amongus`, `phasmophobia`, `lol`, `dbd`.\n"
                "• El bot mencionará automáticamente al rol del juego en su canal dedicado."
            ),
            inline=False,
        )
        e.add_field(
            name="⏳ Protección anti-spam",
            value="Cada usuario tiene **1m 30s** de espera entre avisos, y tras **2 avisos seguidos** al mismo juego se activa una pausa de **10 minutos**.",
            inline=False,
        )
        return [e]

    if clave == "fivem":
        e = discord.Embed(
            title="🚓 GUÍA DE SERVIDORES FIVEM",
            description="Herramientas en vivo para conectarte y revisar estado y reinicios.",
            color=0x2ECC71,
        )
        e.add_field(
            name="🔗 Conectar rápido (`ip`)",
            value="Escribe **`ip`** en el chat para abrir el desplegable de servidores (**Oryzon RP**, **Check point**, **Origen LS**, **FamilyRP**) con botón directo de entrada y comando `connect`.",
            inline=False,
        )
        e.add_field(
            name="📊 Jugadores en vivo (`!estado`)",
            value="Escribe **`!estado`** para consultar al momento los jugadores conectados, slots máximos y cola de cada servidor.",
            inline=False,
        )
        e.add_field(
            name="⏰ Próximos reinicios (`!reinicios`)",
            value="Escribe **`!reinicios`** para ver cuánto falta exactamente hasta el próximo reinicio en hora española (`Europe/Madrid`).",
            inline=False,
        )
        return [e]

    if clave == "voz":
        e = discord.Embed(
            title="🔊 GUÍA DE CUEVAS DE VOZ PRIVADAS",
            description="Crea tu propia sala de voz temporal al instante sin pedir permisos a nadie.",
            color=0x9B59B6,
        )
        e.add_field(
            name="➕ Cómo crear tu cueva",
            value="Solo tienes que entrar en el canal de voz **`➕ Crear Cueva`**. El bot creará automáticamente tu sala **`🔊 Cueva de [Tu Nombre]`** y te moverá dentro.",
            inline=False,
        )
        e.add_field(
            name="🗑️ Limpieza automática",
            value="Cuando todos salgáis de la cueva y quede vacía, el bot la eliminará automáticamente para mantener el servidor ordenado.",
            inline=False,
        )
        return [e]

    if clave == "estadisticas":
        e = discord.Embed(
            title="📊 GUÍA DE ESTADÍSTICAS EN VIVO",
            description="Los canales superiores de **`[ 📊 ] ESTADÍSTICAS [ 📊 ]`** muestran la actividad del servidor en tiempo real.",
            color=0x3498DB,
        )
        e.add_field(
            name="📈 Contadores activos",
            value=(
                "• **`👥┆ᴍɪᴇᴍʙʀᴏꜱ`:** Total de usuarios en el servidor.\n"
                "• **`🟢┆ᴇɴ-ʟɪɴᴇᴀ`:** Usuarios conectados o activos en Discord.\n"
                "• **`🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ`:** Personas hablando ahora mismo en salas de voz."
            ),
            inline=False,
        )
        e.add_field(
            name="🔒 Solo lectura",
            value="Son canales informativos bloqueados que se actualizan automáticamente cada 6 minutos.",
            inline=False,
        )
        return [e]

    e = discord.Embed(
        title="🛠️ RESUMEN DE COMANDOS DEL SERVIDOR",
        description="Lista rápida de comandos disponibles para los miembros de **CHARLETA⭐**.",
        color=0xE67E22,
    )
    e.add_field(
        name="👥 Comandos públicos",
        value=(
            "• **`ip`** → Desplegable y conexión directa a servidores FiveM.\n"
            "• **`!estado`** → Jugadores conectados y cola en vivo.\n"
            "• **`!reinicios`** → Cuenta atrás para los próximos reinicios.\n"
            "• **`jugar <juego>`** → Avisa a la gente con el rol de ese juego."
        ),
        inline=False,
    )
    e.add_field(
        name="🛡️ Comandos de Administración",
        value=(
            "• **`!setupall`** / **`!deleteall`** → Monta o desmonta toda la configuración del bot.\n"
            "• **`!setupstats`** / **`!delstats`** → Crea o elimina los contadores superiores.\n"
            "• **`!setupguias`** / **`!setuproles`** / **`!setupreinicios`** → Configura cada sección por separado.\n"
            "• **`ip añadir` / `ip borrar` / `!reinicios set`** → Gestiona servidores y horas de reinicio.\n"
            "• **`!resetcd`** → Reinicia los tiempos de espera de `jugar`."
        ),
        inline=False,
    )
    return [e]


class RolesJuegosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for idx, j in enumerate(JUEGOS):
            fila = idx // 3
            btn = discord.ui.Button(
                label=j["nombre"],
                emoji=j["emoji"],
                style=discord.ButtonStyle.secondary,
                custom_id=f"charleta_rol_{j['id']}",
                row=fila,
            )
            btn.callback = self._crear_callback(j)
            self.add_item(btn)

    def _crear_callback(self, juego_info):
        async def callback(interaction: discord.Interaction):
            guild = interaction.guild
            member = interaction.user
            if not guild or not isinstance(member, discord.Member):
                return

            rol = None
            for r in guild.roles:
                rn = normalizar_texto(r.name)
                if any(normalizar_texto(k) in rn for k in juego_info["rol_keys"]):
                    rol = r
                    break

            if rol is None:
                try:
                    rol = await guild.create_role(
                        name=f"{juego_info['emoji']} {juego_info['nombre']}",
                        mentionable=True,
                        reason="Rol de juego creado por CharletaBot",
                    )
                except Exception:
                    await interaction.response.send_message(
                        f"❌ No encontré el rol de **{juego_info['nombre']}** y no tengo permisos para crearlo.",
                        ephemeral=True,
                    )
                    return

            if rol in member.roles:
                try:
                    await member.remove_roles(rol, reason="Auto-rol desactivado")
                    await interaction.response.send_message(
                        f"➖ Te has quitado el rol **{rol.name}**.",
                        ephemeral=True,
                    )
                except Exception:
                    await interaction.response.send_message("❌ No pude quitarte el rol (revisa jerarquía).", ephemeral=True)
            else:
                try:
                    await member.add_roles(rol, reason="Auto-rol activado")
                    await interaction.response.send_message(
                        f"✅ Te has puesto el rol **{rol.name}**.",
                        ephemeral=True,
                    )
                except Exception:
                    await interaction.response.send_message("❌ No pude ponerte el rol (revisa jerarquía).", ephemeral=True)

        return callback


class SelectorServidorFiveM(discord.ui.Select):
    def __init__(self):
        options = []
        for nombre, info in list(SERVIDORES_FIVEM.items())[:25]:
            reins = info.get("reinicios", [])
            desc = f"Reinicios: {', '.join(reins)}" if reins else "Servidor FiveM"
            options.append(discord.SelectOption(label=nombre, description=desc[:100], emoji="🚓"))
        if not options:
            options.append(discord.SelectOption(label="Sin servidores", description="Añade uno con ip añadir"))
        super().__init__(
            placeholder="Selecciona un servidor FiveM...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="charleta_select_fivem",
        )

    async def callback(self, interaction: discord.Interaction):
        nombre = self.values[0]
        info = SERVIDORES_FIVEM.get(nombre)
        if not info:
            await interaction.response.send_message("❌ Servidor no encontrado.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        estado = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        reins = info.get("reinicios", [])
        prox = calcular_proximo_reinicio(reins) or "Sin programar"

        if estado.get("online"):
            jug_txt = f"🟢 **Online:** `{estado['jugadores']}/{estado['max']}` jugadores"
            if estado.get("cola") and str(estado["cola"]) != "0":
                jug_txt += f" (Cola: `{estado['cola']}`)"
        else:
            jug_txt = "🔴 **Estado:** Sin respuesta directa"

        embed = discord.Embed(
            title=f"🚓 {nombre}",
            description=(
                f"{jug_txt}\n"
                f"⏳ **Próximo reinicio:** {prox}\n\n"
                f"**Consola F8:**\n```{info.get('connect', '')}```"
            ),
            color=info.get("color", 0x2ECC71),
        )
        if info.get("logo"):
            embed.set_thumbnail(url=info["logo"])

        vista_link = discord.ui.View()
        url_join = info.get("url_join") or info.get("url")
        if url_join and url_join.startswith("http"):
            vista_link.add_item(discord.ui.Button(label=f"Entrar a {nombre}", url=url_join, emoji="🚀"))

        await interaction.followup.send(embed=embed, view=vista_link, ephemeral=True)


class IPDropdownView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.add_item(SelectorServidorFiveM())


async def ejecutar_setup_stats(guild: discord.Guild):
    cats_stats = [
        c for c in guild.categories
        if c.name.strip() == NOMBRE_CAT_STATS or "estadisticas" in normalizar_texto(c.name)
    ]
    cat_principal = cats_stats[0] if cats_stats else None

    for cat_extra in cats_stats[1:]:
        for ch in list(cat_extra.channels):
            try:
                await ch.delete(reason="Limpieza de categoría estadística duplicada")
            except Exception:
                pass
        try:
            await cat_extra.delete(reason="Limpieza de categoría estadística duplicada")
        except Exception:
            pass

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True),
    }
    miembro_oculto = guild.get_member(OCULTAR_STATS_ID)
    if miembro_oculto is None:
        try:
            miembro_oculto = await guild.fetch_member(OCULTAR_STATS_ID)
        except Exception:
            miembro_oculto = None
    if miembro_oculto is not None:
        overwrites[miembro_oculto] = discord.PermissionOverwrite(view_channel=False, connect=False)

    if cat_principal is None:
        cat_principal = await guild.create_category(
            NOMBRE_CAT_STATS,
            overwrites=overwrites,
            position=0,
            reason="Setup estadísticas en vivo",
        )
    else:
        try:
            await cat_principal.edit(name=NOMBRE_CAT_STATS, overwrites=overwrites, position=0)
        except Exception:
            pass

    total_miembros = guild.member_count or len(guild.members)
    en_linea = sum(
        1 for m in guild.members
        if not m.bot and m.status != discord.Status.offline
    )
    en_llamada = sum(
        len([m for m in vc.members if not m.bot])
        for vc in guild.voice_channels
        if vc.category_id != cat_principal.id
    )

    objetivos = [
        ("👥┆ᴍɪᴇᴍʙʀᴏꜱ", f"👥┆ᴍɪᴇᴍʙʀᴏꜱ: {total_miembros}"),
        ("🟢┆ᴇɴ-ʟɪɴᴇᴀ", f"🟢┆ᴇɴ-ʟɪɴᴇᴀ: {en_linea}"),
        ("🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ", f"🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ: {en_llamada}"),
    ]

    existentes = list(cat_principal.voice_channels)
    for ch in list(cat_principal.text_channels):
        try:
            await ch.delete()
        except Exception:
            pass

    usados = set()
    for prefijo, nombre_final in objetivos:
        encontrado = None
        for vc in existentes:
            if vc.id not in usados and vc.name.startswith(prefijo):
                encontrado = vc
                usados.add(vc.id)
                break
        if encontrado is not None:
            try:
                await encontrado.edit(name=nombre_final, overwrites=overwrites)
            except Exception:
                pass
        else:
            try:
                vc_nuevo = await guild.create_voice_channel(
                    nombre_final,
                    category=cat_principal,
                    overwrites=overwrites,
                )
                usados.add(vc_nuevo.id)
            except Exception:
                pass

    for vc in existentes:
        if vc.id not in usados:
            try:
                await vc.delete(reason="Canal de estadísticas obsoleto")
            except Exception:
                pass

    return True


async def ejecutar_delete_stats(guild: discord.Guild):
    cats_stats = [
        c for c in guild.categories
        if c.name.strip() == NOMBRE_CAT_STATS or "estadisticas" in normalizar_texto(c.name)
    ]
    for cat in cats_stats:
        for ch in list(cat.channels):
            try:
                await ch.delete(reason="Delete stats")
            except Exception:
                pass
        try:
            await cat.delete(reason="Delete stats")
        except Exception:
            pass


async def ejecutar_setup_guias(guild: discord.Guild):
    cat = obtener_categoria_bienvenidos(guild)
    if cat is None:
        cat = await guild.create_category(NOMBRE_CAT_BIENVENIDOS, reason="Categoría Bienvenidos")

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, manage_channels=True),
    }

    for nombre_canal, clave in CANALES_GUIAS_DEF:
        canal = None
        for ch in cat.text_channels:
            if ch.name.strip() == nombre_canal or normalizar_texto(ch.name) == normalizar_texto(nombre_canal):
                canal = ch
                break

        if canal is None:
            canal = await guild.create_text_channel(
                nombre_canal,
                category=cat,
                overwrites=overwrites,
                reason="Setup guías CharletaBot",
            )
        else:
            try:
                await canal.edit(name=nombre_canal, overwrites=overwrites)
            except Exception:
                pass

        try:
            async for msg in canal.history(limit=25):
                if msg.author == bot.user:
                    await msg.delete()
        except Exception:
            pass

        for emb in generar_embeds_guia(clave):
            await canal.send(embed=emb)


async def ejecutar_setup_roles(guild: discord.Guild):
    canal = bot.get_channel(CANAL_RANGOS_ID)
    if canal is None:
        try:
            canal = await bot.fetch_channel(CANAL_RANGOS_ID)
        except Exception:
            canal = None
    if canal is None:
        for ch in guild.text_channels:
            if "rango" in ch.name.lower():
                canal = ch
                break
    if canal is None:
        return False

    try:
        async for msg in canal.history(limit=25):
            if msg.author == bot.user:
                await msg.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 SELECCIÓN DE ROLES DE JUEGOS",
        description=(
            "Pulsa los botones de abajo para **ponerte o quitarte** el rol de cada juego.\n"
            "Así recibirás aviso cuando alguien escriba **`jugar <juego>`**."
        ),
        color=0x5865F2,
    )
    embed.set_footer(text="CHARLETA⭐ • Auto-Roles Permanentes")
    await canal.send(embed=embed, view=RolesJuegosView())
    return True


@tasks.loop(minutes=6)
async def bucle_estadisticas():
    await bot.wait_until_ready()
    for guild in bot.guilds:
        existe = any(
            c.name.strip() == NOMBRE_CAT_STATS or "estadisticas" in normalizar_texto(c.name)
            for c in guild.categories
        )
        if existe:
            try:
                await ejecutar_setup_stats(guild)
            except Exception:
                pass


@tasks.loop(minutes=15)
async def bucle_reinicios():
    await bot.wait_until_ready()
    for guild in bot.guilds:
        try:
            await actualizar_canal_reinicios(guild)
        except Exception:
            pass


@bot.event
async def on_ready():
    bot.add_view(RolesJuegosView())
    if not bucle_estadisticas.is_running():
        bucle_estadisticas.start()
    if not bucle_reinicios.is_running():
        bucle_reinicios.start()
    print(f"✅ Conectado como {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if member.bot:
        return

    # 1. Auto-expulsión total en canales de estadísticas (incluso Admins)
    if after.channel and after.channel.category:
        cat_name = after.channel.category.name.strip()
        if cat_name == NOMBRE_CAT_STATS or "estadisticas" in normalizar_texto(cat_name):
            try:
                await member.move_to(None, reason="Canal solo informativo")
            except Exception:
                pass
            return

    # 2. Creador de cuevas de voz privadas
    if after.channel and "crear cueva" in after.channel.name.lower():
        guild = member.guild
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
            member: discord.PermissionOverwrite(manage_channels=True, move_members=True, mute_members=True, deafen_members=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
        }
        try:
            cueva = await guild.create_voice_channel(
                name=f"🔊 Cueva de {member.display_name}",
                category=after.channel.category,
                overwrites=overwrites,
                reason="Cueva de voz temporal",
            )
            CUEVAS_ACTIVAS.add(cueva.id)
            await member.move_to(cueva)
        except Exception:
            pass

    # 3. Borrar cueva temporal si queda vacía
    if before.channel and (
        before.channel.id in CUEVAS_ACTIVAS or before.channel.name.startswith("🔊 Cueva de ")
    ):
        humanos = [m for m in before.channel.members if not m.bot]
        if len(humanos) == 0:
            CUEVAS_ACTIVAS.discard(before.channel.id)
            try:
                await before.channel.delete(reason="Cueva vacía")
            except Exception:
                pass


# ==========================================
# COMANDOS SETUP Y DELETEALL (SOLO ADMINS)
# ==========================================

@bot.command(name="setupall")
async def cmd_setupall(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass

    aviso = await ctx.send("⚙️ **Configurando todo el servidor...** dame unos segundos.")
    await ejecutar_setup_stats(ctx.guild)
    await ejecutar_setup_guias(ctx.guild)
    ok_roles = await ejecutar_setup_roles(ctx.guild)
    ok_reins = await actualizar_canal_reinicios(ctx.guild)

    resumen = (
        "✅ **¡Setup completo terminado!**\n"
        f"• 📊 **Estadísticas:** Configuradas arriba del todo\n"
        f"• 📖 **Guías (5 canales):** Publicadas en `{NOMBRE_CAT_BIENVENIDOS}`\n"
        f"• 🎮 **Botones de Roles:** {'Publicados' if ok_roles else '⚠️ Canal no encontrado'}\n"
        f"• ⏰ **Tabla Reinicios FiveM:** {'Actualizada' if ok_reins else '⚠️ Canal no encontrado'}"
    )
    await aviso.edit(content=resumen)
    await asyncio.sleep(8)
    try:
        await aviso.delete()
    except Exception:
        pass


@bot.command(name="deleteall", aliases=["delall"])
async def cmd_deleteall(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass

    aviso = await ctx.send("🗑️ **Desmontando todo lo creado por el bot...**")

    # 1. Borrar estadísticas
    await ejecutar_delete_stats(ctx.guild)

    # 2. Borrar canales de guías creados por el bot
    for cat in ctx.guild.categories:
        for ch in list(cat.text_channels):
            if ch.name.strip().lower() in NOMBRES_GUIAS_ANTIGUOS or normalizar_texto(ch.name).startswith("guia"):
                try:
                    await ch.delete(reason="Deleteall CharletaBot")
                except Exception:
                    pass

    # 3. Limpiar mensajes del bot en Rangos y Reinicios
    for cid in (CANAL_RANGOS_ID, CANAL_REINICIOS_ID):
        canal = bot.get_channel(cid)
        if canal:
            try:
                async for msg in canal.history(limit=30):
                    if msg.author == bot.user:
                        await msg.delete()
            except Exception:
                pass

    # 4. Cerrar cuevas vacías
    for vc in list(ctx.guild.voice_channels):
        if (vc.id in CUEVAS_ACTIVAS or vc.name.startswith("🔊 Cueva de ")) and len([m for m in vc.members if not m.bot]) == 0:
            CUEVAS_ACTIVAS.discard(vc.id)
            try:
                await vc.delete(reason="Deleteall cuevas vacías")
            except Exception:
                pass

    await aviso.edit(content="✅ **Limpieza total completada.** Canales del bot eliminados y canales originales intactos.")
    await asyncio.sleep(7)
    try:
        await aviso.delete()
    except Exception:
        pass


@bot.command(name="setupstats")
async def cmd_setupstats(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ejecutar_setup_stats(ctx.guild)
    m = await ctx.send("✅ **Estadísticas superiores actualizadas.**")
    await asyncio.sleep(4)
    try:
        await m.delete()
    except Exception:
        pass


@bot.command(name="delstats")
async def cmd_delstats(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ejecutar_delete_stats(ctx.guild)
    m = await ctx.send("🗑️ **Categoría de estadísticas eliminada.**")
    await asyncio.sleep(4)
    try:
        await m.delete()
    except Exception:
        pass


@bot.command(name="setupguias")
async def cmd_setupguias(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ejecutar_setup_guias(ctx.guild)
    m = await ctx.send(f"✅ **5 canales de guías publicados dentro de `{NOMBRE_CAT_BIENVENIDOS}`.**")
    await asyncio.sleep(5)
    try:
        await m.delete()
    except Exception:
        pass


@bot.command(name="setuproles")
async def cmd_setuproles(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ok = await ejecutar_setup_roles(ctx.guild)
    m = await ctx.send("✅ **Tarjeta de roles publicada en #rangos.**" if ok else "❌ No encontré el canal de rangos.")
    await asyncio.sleep(5)
    try:
        await m.delete()
    except Exception:
        pass


@bot.command(name="setupreinicios")
async def cmd_setupreinicios(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ok = await actualizar_canal_reinicios(ctx.guild)
    m = await ctx.send("✅ **Tabla de reinicios actualizada.**" if ok else "❌ No encontré el canal de reinicios.")
    await asyncio.sleep(5)
    try:
        await m.delete()
    except Exception:
        pass


# ==========================================
# COMANDOS FIVEM (!estado, !reinicios, ip)
# ==========================================

@bot.command(name="estado")
async def cmd_estado(ctx: commands.Context):
    if not ctx.guild:
        return
    embed = discord.Embed(
        title="📡 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x3498DB,
        timestamp=datetime.datetime.now(datetime.timezone.utc),
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        est = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        prox = calcular_proximo_reinicio(info.get("reinicios", [])) or "Sin programar"
        if est.get("online"):
            max_txt = f"/{est['max']}" if est.get("max") else ""
            cola_txt = f" • Cola: `{est['cola']}`" if est.get("cola") and str(est["cola"]) != "0" else ""
            val = f"🟢 **Online** — `{est['jugadores']}{max_txt}` jugadores{cola_txt}\n⏳ **Reinicio:** {prox}"
        else:
            val = f"🔴 **Offline / Sin respuesta**\n⏳ **Reinicio:** {prox}"
        embed.add_field(name=f"🚓 {nombre}", value=val, inline=False)

    embed.set_footer(text="CHARLETA⭐ • Consulta en tiempo real")
    await ctx.send(embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx: commands.Context, accion: str = None, servidor: str = None, *horas: str):
    if not ctx.guild:
        return

    if accion and accion.lower() == "set":
        if not es_admin(ctx.author):
            return
        if not servidor:
            await ctx.send("❌ Uso: `!reinicios set <servidor> 04:00 12:00 20:00`")
            return
        clave = buscar_servidor(servidor)
        if not clave:
            await ctx.send(f"❌ No encontré el servidor `{servidor}`. Disponibles: {', '.join(SERVIDORES_FIVEM.keys())}")
            return
        validas = []
        for h in horas:
            if re.fullmatch(r"\d{1,2}:\d{2}", h.strip()):
                hh, mm = h.strip().split(":")
                validas.append(f"{int(hh):02d}:{mm}")
        SERVIDORES_FIVEM[clave]["reinicios"] = sorted(list(set(validas)))
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(ctx.guild)
        await ctx.send(f"✅ Horarios de **{clave}** actualizados: `{', '.join(validas) or 'Sin horarios'}`")
        return

    await ctx.send(embed=construir_embed_reinicios())


@bot.command(name="resetcd")
async def cmd_resetcd(ctx: commands.Context):
    if not ctx.guild or not es_admin(ctx.author):
        return
    COOLDOWN_USUARIO.clear()
    COOLDOWN_JUEGO.clear()
    await ctx.send("✅ **Cooldowns de `jugar` reseteados.**")


# ==========================================
# COMANDOS SIN PREFIJO (ip y jugar) + MD
# ==========================================

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = message.content.strip()
    low = contenido.lower()

    # 1. Comandos privados por MD (exclusivos OWNER_ID)
    if message.guild is None:
        if message.author.id == OWNER_ID:
            partes = contenido.split()
            cmd = partes[0].lower() if partes else ""

            if cmd in ("!ban", "!unban", "!kick") and len(partes) >= 2 and partes[1].isdigit():
                target_id = int(partes[1])
                motivo = " ".join(partes[2:]) if len(partes) > 2 else "Acción administrativa"
                for g in bot.guilds:
                    yo = g.get_member(OWNER_ID)
                    if yo and es_admin(yo):
                        try:
                            if cmd == "!ban":
                                await g.ban(discord.Object(id=target_id), reason=motivo)
                                await message.channel.send(f"🔨 Usuario `{target_id}` baneado en **{g.name}**.")
                            elif cmd == "!unban":
                                await g.unban(discord.Object(id=target_id), reason=motivo)
                                await message.channel.send(f"✅ Usuario `{target_id}` desbaneado en **{g.name}**.")
                            elif cmd == "!kick":
                                m_obj = g.get_member(target_id) or await g.fetch_member(target_id)
                                await m_obj.kick(reason=motivo)
                                await message.channel.send(f"👢 Usuario `{target_id}` expulsado de **{g.name}**.")
                        except Exception as e:
                            await message.channel.send(f"❌ Error en **{g.name}**: `{e}`")
                return

            if cmd == "!suspense":
                for g in bot.guilds:
                    m_yo = g.get_member(OWNER_ID)
                    if m_yo and m_yo.is_timed_out():
                        try:
                            await m_yo.timeout(None)
                            av = await message.channel.send(f"✅ Aislamiento retirado en **{g.name}**.")
                            await asyncio.sleep(3)
                            await av.delete()
                        except Exception as e:
                            await message.channel.send(f"❌ No pude quitar el aislamiento: `{e}`")
                return

        await bot.process_commands(message)
        return

    # 2. Comando sin prefijo: ip / ip añadir / ip borrar
    if low == "ip":
        embed = discord.Embed(
            title="🚓 CONEXIÓN A SERVIDORES FIVEM",
            description="Elige un servidor en el desplegable para ver sus jugadores en vivo y conectarte.",
            color=0x2ECC71,
        )
        await message.channel.send(embed=embed, view=IPDropdownView())
        return

    if low.startswith("ip añadir ") or low.startswith("ip anadir ") or low.startswith("ip agregar "):
        if es_admin(message.author):
            partes = contenido.split()
            if len(partes) < 4:
                await message.channel.send("❌ Uso: `ip añadir <Nombre> <cfx_id o enlace> [04:00 12:00]`")
                return
            nombre_srv = partes[2]
            enlace_raw = partes[3]
            horas_extra = [
                h for h in partes[4:]
                if re.fullmatch(r"\d{1,2}:\d{2}", h.strip())
            ]
            cfx_id = enlace_raw.split("cfx.re/join/")[-1].strip().strip("/")
            url_join = f"https://cfx.re/join/{cfx_id}"
            SERVIDORES_FIVEM[nombre_srv] = {
                "cfx_id": cfx_id,
                "url": url_join,
                "url_join": url_join,
                "connect": f"connect cfx.re/join/{cfx_id}",
                "reinicios": sorted(list(set(horas_extra))),
                "logo": f"https://frontend.cfx-services.net/api/servers/icon/{cfx_id}/0.png",
                "color": 0x2ECC71,
            }
            guardar_servidores(SERVIDORES_FIVEM)
            await actualizar_canal_reinicios(message.guild)
            await message.channel.send(f"✅ Servidor **{nombre_srv}** (`{cfx_id}`) guardado y añadido a `#reinicios-fivem`.")
        return

    if low.startswith("ip borrar ") or low.startswith("ip eliminar "):
        if es_admin(message.author):
            nombre_busq = contenido.split(maxsplit=2)[2] if len(contenido.split(maxsplit=2)) >= 3 else ""
            clave = buscar_servidor(nombre_busq)
            if not clave:
                await message.channel.send(f"❌ No encontré `{nombre_busq}`.")
                return
            del SERVIDORES_FIVEM[clave]
            guardar_servidores(SERVIDORES_FIVEM)
            await actualizar_canal_reinicios(message.guild)
            await message.channel.send(f"🗑️ Servidor **{clave}** eliminado.")
        return

    # 3. Comando sin prefijo: jugar <juego>
    if low.startswith("jugar "):
        juego_txt = normalizar_texto(contenido[6:])
        juego_encontrado = None
        for j in JUEGOS:
            if any(normalizar_texto(al) == juego_txt or normalizar_texto(al) in juego_txt for al in j["aliases"]):
                juego_encontrado = j
                break

        if juego_encontrado:
            ahora_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()
            uid = message.author.id
            jid = juego_encontrado["id"]

            if not es_admin(message.author):
                ult_u = COOLDOWN_USUARIO.get(uid, 0)
                if ahora_ts - ult_u < 90:
                    restante = int(90 - (ahora_ts - ult_u))
                    await message.channel.send(f"⏳ Espera **{restante}s** antes de volver a avisar.", delete_after=5)
                    return

                info_j = COOLDOWN_JUEGO.get(jid, {"count": 0, "bloqueado_hasta": 0})
                if ahora_ts < info_j["bloqueado_hasta"]:
                    mins_r = int((info_j["bloqueado_hasta"] - ahora_ts) // 60) + 1
                    await message.channel.send(
                        f"⏳ Ya se avisó para **{juego_encontrado['nombre']}** hace poco. Espera **{mins_r}m**.",
                        delete_after=6,
                    )
                    return

                COOLDOWN_USUARIO[uid] = ahora_ts
                nuevo_count = info_j["count"] + 1
                if nuevo_count >= 2:
                    COOLDOWN_JUEGO[jid] = {"count": 0, "bloqueado_hasta": ahora_ts + 600}
                else:
                    COOLDOWN_JUEGO[jid] = {"count": nuevo_count, "bloqueado_hasta": 0}

            guild = message.guild
            rol = None
            for r in guild.roles:
                rn = normalizar_texto(r.name)
                if any(normalizar_texto(k) in rn for k in juego_encontrado["rol_keys"]):
                    rol = r
                    break

            canal_destino = message.channel
            for ch in guild.text_channels:
                cn = normalizar_texto(ch.name)
                if any(normalizar_texto(k) in cn for k in juego_encontrado["canal_keys"]):
                    canal_destino = ch
                    break

            mencion = rol.mention if rol else f"**{juego_encontrado['nombre']}**"
            embed_aviso = discord.Embed(
                title=f"{juego_encontrado['emoji']} ¡BUSCANDO GENTE PARA {juego_encontrado['nombre'].upper()}!",
                description=f"{message.author.mention} está buscando gente para jugar a **{juego_encontrado['nombre']}**.",
                color=0x2ECC71,
            )
            await canal_destino.send(content=mencion, embed=embed_aviso)
            if canal_destino.id != message.channel.id:
                await message.channel.send(
                    f"✅ Aviso enviado a {canal_destino.mention} para **{juego_encontrado['nombre']}**.",
                    delete_after=5,
                )
            return

    await bot.process_commands(message)


try:
    import susto_charleta
    if hasattr(susto_charleta, "registrar_susto"):
        susto_charleta.registrar_susto(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except ImportError:
    pass
except Exception as e:
    print(f"⚠️ Error al cargar susto_charleta: {e}")


if __name__ == "__main__":
    token = (
        os.getenv("TOKEN")
        or os.getenv("DISCORD_TOKEN")
        or os.getenv("BOT_TOKEN")
    )
    if not token:
        print("❌ ERROR: Falta la variable de entorno TOKEN o DISCORD_TOKEN.")
    else:
        threading.Thread(target=run_web, daemon=True).start()
        bot.run(token.strip())
