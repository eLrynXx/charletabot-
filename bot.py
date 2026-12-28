import os
import re
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import urllib.request
import discord
from discord.ext import commands, tasks
from flask import Flask
from threading import Thread

try:
    from curl_cffi import requests as cffi_requests
    TIENE_CFFI = True
except Exception:
    TIENE_CFFI = False

# ==============================================================================
# 1. SERVIDOR WEB PARA MANTENER EL BOT ACTIVO EN RENDER
# ==============================================================================
app = Flask(__name__)

@app.route("/")
def home():
    return "CharletaBot operativo al 100%", 200

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def iniciar_web():
    t = Thread(target=run_flask, daemon=True)
    t.start()

# ==============================================================================
# 2. CONFIGURACIÓN GENERAL E IDS DEL SERVIDOR
# ==============================================================================
TOKEN = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN") or os.getenv("BOT_TOKEN")
ZONA_HORARIA = ZoneInfo("Europe/Madrid")

OWNER_ID = 1476943581276147743
OCULTAR_STATS_USER_ID = 933767465580777513

ID_CANAL_RANGOS = 1476985011650691172
ID_CANAL_REINICIOS = 1477019801435242566

NOMBRE_CATEGORIA_BIENVENIDOS = "[ 😁 ] BIENVENIDOS- [ 🥵 ]"
NOMBRE_CATEGORIA_STATS = "[ 📊 ] ESTADÍSTICAS [ 📊 ]"
NOMBRE_CANAL_CREADOR_VOZ = "➕ Crear Cueva"

ARCHIVO_SERVIDORES_JSON = "servidores_fivem.json"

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
        "color": 0x3498DB,
    },
    "origenls": {
        "nombre": "Origen LS",
        "cfx_id": "krkbr6",
        "url_join": "https://cfx.re/join/krkbr6",
        "connect": "connect cfx.re/join/krkbr6",
        "reinicios": ["08:00", "16:00", "00:00"],
        "color": 0xE67E22,
    },
    "familyrp": {
        "nombre": "FamilyRP",
        "cfx_id": "mlr53a",
        "url_join": "https://cfx.re/join/mlr53a",
        "connect": "connect cfx.re/join/mlr53a",
        "reinicios": ["04:00", "12:00", "20:00"],
        "color": 0x2ECC71,
    },
}

JUEGOS_CONFIG = [
    {"id": "fivem", "nombre": "FiveM", "emoji": "🚓", "aliases": ["fivem", "gta", "rp"], "canal_keys": ["fivem"], "rol_keys": ["fivem"]},
    {"id": "fortnite", "nombre": "Fortnite", "emoji": "🔫", "aliases": ["fortnite", "fornite"], "canal_keys": ["fornite", "fortnite"], "rol_keys": ["fornite", "fortnite"]},
    {"id": "repo", "nombre": "R.E.P.O.", "emoji": "🤖", "aliases": ["repo", "r.e.p.o", "r.e.p.o."], "canal_keys": ["repo"], "rol_keys": ["repo"]},
    {"id": "minecraft", "nombre": "Minecraft", "emoji": "⛏️", "aliases": ["minecraft", "mc", "maincra"], "canal_keys": ["minecraft"], "rol_keys": ["minecraft"]},
    {"id": "valorant", "nombre": "Valorant", "emoji": "🎯", "aliases": ["valorant", "valo"], "canal_keys": ["valorant"], "rol_keys": ["valorant"]},
    {"id": "amongus", "nombre": "Among Us", "emoji": "🚀", "aliases": ["amongus", "among", "among us"], "canal_keys": ["amongus", "among"], "rol_keys": ["amongus", "among"]},
    {"id": "phasmophobia", "nombre": "Phasmophobia", "emoji": "👻", "aliases": ["phasmophobia", "phasmofobia", "phasmo"], "canal_keys": ["phasmofobia", "phasmophobia"], "rol_keys": ["phasmofobia", "phasmophobia"]},
    {"id": "lol", "nombre": "LoL", "emoji": "⚔️", "aliases": ["lol", "league", "league of legends"], "canal_keys": ["lol"], "rol_keys": ["lol"]},
    {"id": "dbd", "nombre": "Dead by Daylight", "emoji": "🔪", "aliases": ["dbd", "deadbydaylight", "dead by daylight"], "canal_keys": ["deadbydaylight", "dbd"], "rol_keys": ["deadbydaylight", "dbd"]},
]

GUIAS_DEFINICION = [
    {
        "clave_unica": "juegos",
        "nombre_canal": "📖┆ɢᴜɪᴀ-ᴊᴜᴇɢᴏꜱ",
        "titulo": "🎮 GUÍA DE JUEGOS Y AVISOS DE PARTIDA",
        "color": 0x5865F2,
        "descripcion": (
            "¿Buscas gente para echar unas partidas? Usa nuestro sistema de avisos rápidos:\n\n"
            "**1. Ponte tus roles en <#1476985011650691172>:**\n"
            "Pulsa los botones de los juegos que sueles jugar para recibir avisos cuando alguien busque equipo.\n\n"
            "**2. Avisa para jugar (`jugar <juego>`):**\n"
            "Escribe en cualquier chat `jugar <nombre>` y el bot mencionará al rol en su canal correspondiente:\n"
            "• `jugar fivem` • `jugar fortnite` • `jugar repo`\n"
            "• `jugar minecraft` • `jugar valorant` • `jugar amongus`\n"
            "• `jugar phasmofobia` • `jugar lol` • `jugar dbd`\n\n"
            "**⏳ Reglas anti-spam:**\n"
            "• Cooldown normal de **1 minuto y 30 segundos** entre avisos.\n"
            "• Si tiras 2 avisos seguidos, se activa una pausa de **10 minutos**."
        ),
    },
    {
        "clave_unica": "fivem",
        "nombre_canal": "🚓┆ɢᴜɪᴀ-ꜰɪᴠᴇᴍ",
        "titulo": "🚓 GUÍA DE SERVIDORES FIVEM Y REINICIOS",
        "color": 0xE67E22,
        "descripcion": (
            "Consulta la información en vivo de nuestros servidores habituales sin salir de Discord:\n\n"
            "**• `ip`**\n"
            "Abre el menú desplegable interactivo para elegir servidor, ver cuántos jugadores hay conectados y entrar con un clic desde el botón **Conectar a FiveM**.\n\n"
            "**• `!estado`**\n"
            "Muestra una tabla en tiempo real con el estado, jugadores conectados, slots máximos y cola de **Oryzon RP**, **Check point**, **Origen LS** y **FamilyRP**.\n\n"
            "**• `!reinicios`**\n"
            "Calcula cuánto tiempo exacto falta para el próximo reinicio de cada servidor (en hora española) y consulta la tabla fija en <#1477019801435242566>."
        ),
    },
    {
        "clave_unica": "voz",
        "nombre_canal": "🔊┆ɢᴜɪᴀ-ᴠᴏᴢ",
        "titulo": "🔊 GUÍA DE CUEVAS DE VOZ PRIVADAS",
        "color": 0x2ECC71,
        "descripcion": (
            "Crea tu propia sala de voz privada en segundos para jugar con tu grupo:\n\n"
            "**1. Entra en `➕ Crear Cueva`:**\n"
            "Al conectarte a ese canal, el bot creará automáticamente una sala privada a tu nombre y te moverá dentro.\n\n"
            "**2. Controla tu cueva con el panel:**\n"
            "Dentro del chat de tu sala tendrás botones para:\n"
            "• 🔒 **Cerrar / Abrir** la sala para que nadie entre sin permiso.\n"
            "• 👥 **Limitar plazas** (ej. 2, 4, 5 jugadores o sin límite).\n"
            "• ✏️ **Cambiar el nombre** de tu cueva.\n"
            "• 👢 **Expulsar** a alguien de tu sala.\n\n"
            "**🧹 Limpieza automática:**\n"
            "En cuanto todos salgan de la cueva, la sala se elimina sola sin dejar rastro."
        ),
    },
    {
        "clave_unica": "estadisticas",
        "nombre_canal": "📊┆ɢᴜɪᴀ-ᴇꜱᴛᴀᴅɪꜱᴛɪᴄᴀꜱ",
        "titulo": "📊 ESTADÍSTICAS DEL SERVIDOR EN VIVO",
        "color": 0x3498DB,
        "descripcion": (
            "En la parte superior de la lista de canales verás la categoría **[ 📊 ] ESTADÍSTICAS [ 📊 ]** con los datos en tiempo real del servidor:\n\n"
            "• **👥┆ᴍɪᴇᴍʙʀᴏꜱ:** Total de usuarios dentro del servidor.\n"
            "• **🟢┆ᴇɴ-ʟɪɴᴇᴀ:** Miembros activos o conectados ahora mismo.\n"
            "• **🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ:** Personas hablando actualmente en canales de voz.\n\n"
            "*(Estos canales son solo informativos y se actualizan automáticamente cada pocos minutos)*."
        ),
    },
    {
        "clave_unica": "comandos",
        "nombre_canal": "🛠️┆ɢᴜɪᴀ-ᴄᴏᴍᴀɴᴅᴏꜱ",
        "titulo": "🛠️ LISTA DE COMANDOS ÚTILES",
        "color": 0x9B59B6,
        "descripcion": (
            "**Comandos para todos los miembros:**\n"
            "• `ip` — Selector de servidores FiveM con botón directo de entrada.\n"
            "• `!estado` — Jugadores conectados y cola en vivo de FiveM.\n"
            "• `!reinicios` — Cuenta atrás para el próximo reinicio de cada servidor.\n"
            "• `jugar <juego>` — Avisa en su canal al rol del juego que quieras jugar.\n\n"
            "**Comandos de Administración:**\n"
            "• `!setupall` / `!deleteall` — Monta o desmonta toda la estructura del bot.\n"
            "• `!setupstats` / `!delstats` — Crea o elimina los contadores superiores.\n"
            "• `!setupguias` / `!setuproles` / `!setupreinicios` — Configura cada bloque por separado.\n"
            "• `ip añadir <nombre> <cfx_id> [horas]` / `ip borrar <nombre>` — Gestiona servidores FiveM.\n"
            "• `!reinicios set <servidor> <horas>` — Edita los horarios de reinicio.\n"
            "• `!resetcd` — Reinicia los cooldowns de `jugar`."
        ),
    },
]

# ==============================================================================
# 3. PERSISTENCIA DE SERVIDORES FIVEM Y CONSULTA EN VIVO ANTI-BLOQUEO
# ==============================================================================
def cargar_servidores():
    if os.path.exists(ARCHIVO_SERVIDORES_JSON):
        try:
            with open(ARCHIVO_SERVIDORES_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
        except Exception:
            pass
    guardar_servidores(SERVIDORES_DEFAULT)
    return dict(SERVIDORES_DEFAULT)

def guardar_servidores(data):
    try:
        with open(ARCHIVO_SERVIDORES_JSON, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error guardando JSON de servidores: {e}")

SERVIDORES_FIVEM = cargar_servidores()

def _parse_cfx_id(texto: str) -> str:
    texto = texto.strip()
    m = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", texto, re.IGNORECASE)
    if m:
        return m.group(1).lower()
    return re.sub(r"[^a-zA-Z0-9]", "", texto).lower()

def _consulta_fivem_sync(cfx_id: str) -> dict:
    api_url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://servers.fivem.net",
        "Referer": "https://servers.fivem.net/",
    }

    # Vía 1: curl_cffi impersonando Chrome (salta Cloudflare en Render)
    if TIENE_CFFI:
        try:
            r = cffi_requests.get(api_url, headers=headers, impersonate="chrome120", timeout=8)
            if r.status_code == 200:
                payload = r.json()
                data = payload.get("Data", {})
                clients = data.get("clients", 0)
                max_clients = data.get("sv_maxclients", 0)
                vars_data = data.get("vars", {}) or {}
                queue = vars_data.get("Queue", vars_data.get("queue", "0"))
                hostname = re.sub(r"\^[0-9]", "", data.get("hostname", "")).strip()
                return {"online": True, "clients": clients, "max": max_clients, "queue": str(queue), "hostname": hostname}
        except Exception:
            pass

    # Vía 2: urllib directo a API oficial
    try:
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=7) as resp:
            if resp.status == 200:
                payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
                data = payload.get("Data", {})
                clients = data.get("clients", 0)
                max_clients = data.get("sv_maxclients", 0)
                vars_data = data.get("vars", {}) or {}
                queue = vars_data.get("Queue", vars_data.get("queue", "0"))
                hostname = re.sub(r"\^[0-9]", "", data.get("hostname", "")).strip()
                return {"online": True, "clients": clients, "max": max_clients, "queue": str(queue), "hostname": hostname}
    except Exception:
        pass

    # Vía 3: Scraping de cfx.re/join/<cfx_id>
    try:
        join_url = f"https://cfx.re/join/{cfx_id}"
        html_text = ""
        if TIENE_CFFI:
            r = cffi_requests.get(join_url, impersonate="chrome120", timeout=8)
            if r.status_code == 200:
                html_text = r.text
        if not html_text:
            req = urllib.request.Request(join_url, headers={"User-Agent": headers["User-Agent"]})
            with urllib.request.urlopen(req, timeout=7) as resp:
                html_text = resp.read().decode("utf-8", errors="ignore")
        if html_text:
            m = re.search(r"(\d+)\s*/\s*(\d+)", html_text)
            if m:
                return {"online": True, "clients": int(m.group(1)), "max": int(m.group(2)), "queue": "0", "hostname": ""}
    except Exception:
        pass

    return {"online": False, "clients": 0, "max": 0, "queue": "0", "hostname": ""}

async def consultar_servidor_fivem(cfx_id: str) -> dict:
    return await asyncio.to_thread(_consulta_fivem_sync, cfx_id)

def calcular_proximo_reinicio(horas_lista: list) -> str:
    if not horas_lista:
        return "Sin horario configurado"
    ahora = datetime.datetime.now(ZONA_HORARIA)
    candidatos = []
    for h_str in horas_lista:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += datetime.timedelta(days=1)
            candidatos.append((dt, h_str.strip()))
        except Exception:
            continue
    if not candidatos:
        return "Sin horario válido"
    candidatos.sort(key=lambda x: x[0])
    prox_dt, hora_txt = candidatos[0]
    diff = prox_dt - ahora
    total_min = int(diff.total_seconds() // 60)
    horas_rest = total_min // 60
    mins_rest = total_min % 60
    return f"**{hora_txt}** (en `{horas_rest}h {mins_rest}m`)"

# ==============================================================================
# 4. INICIALIZACIÓN DEL BOT Y VISTAS PERSISTENTES
# ==============================================================================
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

cooldowns_jugar_usuario = {}
contador_avisos_juego = {}
cooldowns_jugar_global = {}
cuevas_activas = {}

class BotonRolJuego(discord.ui.Button):
    def __init__(self, juego: dict):
        super().__init__(
            label=juego["nombre"],
            emoji=juego["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{juego['id']}",
        )
        self.juego = juego

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        if not guild:
            return
        rol_objetivo = None
        for r in guild.roles:
            nombre_clean = re.sub(r"[^a-z0-9]", "", r.name.lower())
            if any(k in nombre_clean for k in self.juego["rol_keys"]):
                rol_objetivo = r
                break

        if not rol_objetivo:
            rol_objetivo = await guild.create_role(
                name=f"{self.juego['emoji']} {self.juego['nombre']}",
                mentionable=True,
                reason="Creación automática de rol de juego",
            )

        member = interaction.user
        if rol_objetivo in member.roles:
            await member.remove_roles(rol_objetivo, reason="Selector de roles")
            await interaction.response.send_message(
                f"❌ Te he quitado el rol **{rol_objetivo.name}**.", ephemeral=True
            )
        else:
            await member.add_roles(rol_objetivo, reason="Selector de roles")
            await interaction.response.send_message(
                f"✅ Te he asignado el rol **{rol_objetivo.name}**.", ephemeral=True
            )

class VistaRolesJuegos(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for juego in JUEGOS_CONFIG:
            self.add_item(BotonRolJuego(juego))

class SelectServidorFiveM(discord.ui.Select):
    def __init__(self):
        options = []
        for key, srv in list(SERVIDORES_FIVEM.items())[:25]:
            options.append(
                discord.SelectOption(
                    label=srv["nombre"],
                    value=key,
                    description=f"cfx.re/join/{srv['cfx_id']} • Reinicios: {', '.join(srv.get('reinicios', []))}",
                    emoji="🚓",
                )
            )
        if not options:
            options.append(discord.SelectOption(label="Sin servidores", value="none"))
        super().__init__(
            placeholder="Selecciona un servidor de FiveM...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="select_fivem_ip",
        )

    async def callback(self, interaction: discord.Interaction):
        key = self.values[0]
        srv = SERVIDORES_FIVEM.get(key)
        if not srv:
            await interaction.response.send_message("❌ Servidor no encontrado.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        estado = await consultar_servidor_fivem(srv["cfx_id"])

        if estado["online"]:
            estado_txt = f"🟢 **Online** (`{estado['clients']}/{estado['max']}` jugadores • Cola: `{estado['queue']}`)"
        else:
            estado_txt = "🟡 **No disponible ahora mismo** (consulta directo en FiveM)"

        prox_reinicio = calcular_proximo_reinicio(srv.get("reinicios", []))
        horarios_str = " • ".join(srv.get("reinicios", [])) or "No definidos"

        embed = discord.Embed(
            title=f"🚓 {srv['nombre']}",
            color=srv.get("color", 0x3498DB),
            description=(
                f"**Estado:** {estado_txt}\n"
                f"**Próximo reinicio:** {prox_reinicio}\n"
                f"**Horarios diarios:** `{horarios_str}`\n\n"
                f"**Consola F8:**\n```{srv['connect']}```"
            ),
        )
        view_link = discord.ui.View()
        view_link.add_item(
            discord.ui.Button(
                label=f"Conectar a {srv['nombre']}",
                url=srv["url_join"],
                style=discord.ButtonStyle.link,
                emoji="🚀",
            )
        )
        await interaction.followup.send(embed=embed, view=view_link, ephemeral=True)

class VistaSelectorFiveM(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(SelectServidorFiveM())

class ModalNombreCueva(discord.ui.Modal, title="Cambiar nombre de tu Cueva"):
    nuevo_nombre = discord.ui.TextInput(
        label="Nuevo nombre de la sala",
        placeholder="Ej: 🔫 Ranked Valorant",
        min_length=2,
        max_length=40,
    )

    def __init__(self, canal_voz: discord.VoiceChannel):
        super().__init__()
        self.canal_voz = canal_voz

    async def on_submit(self, interaction: discord.Interaction):
        await self.canal_voz.edit(name=self.nuevo_nombre.value)
        await interaction.response.send_message(
            f"✅ Sala renombrada a **{self.nuevo_nombre.value}**.", ephemeral=True
        )

class ModalLimiteCueva(discord.ui.Modal, title="Límite de usuarios de la Cueva"):
    limite = discord.ui.TextInput(
        label="Número máximo (0 = sin límite, máx 99)",
        placeholder="Ej: 4",
        min_length=1,
        max_length=2,
    )

    def __init__(self, canal_voz: discord.VoiceChannel):
        super().__init__()
        self.canal_voz = canal_voz

    async def on_submit(self, interaction: discord.Interaction):
        if not self.limite.value.isdigit():
            await interaction.response.send_message("❌ Introduce un número válido (0-99).", ephemeral=True)
            return
        num = max(0, min(99, int(self.limite.value)))
        await self.canal_voz.edit(user_limit=num)
        txt = "sin límite" if num == 0 else f"**{num} usuarios**"
        await interaction.response.send_message(f"✅ Límite actualizado a {txt}.", ephemeral=True)

class VistaControlCueva(discord.ui.View):
    def __init__(self, owner_id: int, canal_voz_id: int):
        super().__init__(timeout=None)
        self.owner_id = owner_id
        self.canal_voz_id = canal_voz_id

    async def _verificar_dueno(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Solo el creador de esta cueva puede usar los controles.", ephemeral=True)
            return None
        canal = interaction.guild.get_channel(self.canal_voz_id)
        if not canal:
            await interaction.response.send_message("❌ Esta cueva ya no existe.", ephemeral=True)
            return None
        return canal

    @discord.ui.button(label="Cerrar / Abrir", emoji="🔒", style=discord.ButtonStyle.secondary, custom_id="cueva_lock")
    async def toggle_lock(self, interaction: discord.Interaction, button: discord.ui.Button):
        canal = await self._verificar_dueno(interaction)
        if not canal:
            return
        everyone = interaction.guild.default_role
        perms = canal.overwrites_for(everyone)
        if perms.connect is False:
            perms.connect = True
            await canal.set_permissions(everyone, overwrite=perms)
            await interaction.response.send_message("🔓 **Cueva abierta** para todo el mundo.", ephemeral=True)
        else:
            perms.connect = False
            await canal.set_permissions(everyone, overwrite=perms)
            await interaction.response.send_message("🔒 **Cueva cerrada** con candado.", ephemeral=True)

    @discord.ui.button(label="Límite", emoji="👥", style=discord.ButtonStyle.secondary, custom_id="cueva_limit")
    async def set_limit(self, interaction: discord.Interaction, button: discord.ui.Button):
        canal = await self._verificar_dueno(interaction)
        if not canal:
            return
        await interaction.response.send_modal(ModalLimiteCueva(canal))

    @discord.ui.button(label="Renombrar", emoji="✏️", style=discord.ButtonStyle.secondary, custom_id="cueva_rename")
    async def rename_cueva(self, interaction: discord.Interaction, button: discord.ui.Button):
        canal = await self._verificar_dueno(interaction)
        if not canal:
            return
        await interaction.response.send_modal(ModalNombreCueva(canal))

# ==============================================================================
# 5. FUNCIONES AUXILIARES DE SETUP (ESTADÍSTICAS, GUÍAS, ROLES, REINICIOS)
# ==============================================================================
def _buscar_categoria_bienvenidos(guild: discord.Guild):
    for cat in guild.categories:
        if cat.name.strip() == NOMBRE_CATEGORIA_BIENVENIDOS:
            return cat
    for cat in guild.categories:
        if "bienvenidos" in cat.name.lower():
            return cat
    return None

def _obtener_categorias_stats(guild: discord.Guild):
    encontradas = []
    for cat in guild.categories:
        if cat.name.strip() == NOMBRE_CATEGORIA_STATS or "estadísticas" in cat.name.lower() or "estadisticas" in cat.name.lower():
            encontradas.append(cat)
    return encontradas

async def ejecutar_setup_stats(guild: discord.Guild):
    categorias = _obtener_categorias_stats(guild)
    cat_principal = categorias[0] if categorias else None

    # Eliminar categorías duplicadas si las hubiera
    for cat_dup in categorias[1:]:
        for ch in list(cat_dup.channels):
            try:
                await ch.delete(reason="Limpieza de estadísticas duplicadas")
            except Exception:
                pass
        try:
            await cat_dup.delete(reason="Limpieza de categoría duplicada")
        except Exception:
            pass

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
    }
    miembro_oculto = guild.get_member(OCULTAR_STATS_USER_ID)
    if miembro_oculto:
        overwrites[miembro_oculto] = discord.PermissionOverwrite(view_channel=False, connect=False)

    if not cat_principal:
        cat_principal = await guild.create_category(
            name=NOMBRE_CATEGORIA_STATS,
            overwrites=overwrites,
            position=0,
            reason="Setup de estadísticas del servidor",
        )
    else:
        await cat_principal.edit(name=NOMBRE_CATEGORIA_STATS, overwrites=overwrites, position=0)

    total_miembros = guild.member_count or len(guild.members)
    en_linea = sum(1 for m in guild.members if not m.bot and m.status != discord.Status.offline)
    en_llamada = sum(
        len([m for m in vc.members if not m.bot])
        for vc in guild.voice_channels
        if not vc.category or vc.category.id != cat_principal.id
    )

    objetivos = [
        ("miembros", f"👥┆ᴍɪᴇᴍʙʀᴏꜱ: {total_miembros}"),
        ("linea", f"🟢┆ᴇɴ-ʟɪɴᴇᴀ: {en_linea}"),
        ("llamada", f"🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ: {en_llamada}"),
    ]

    # Eliminar canales sobrantes (como antiguos de FiveM) dentro de la categoría
    canales_existentes = list(cat_principal.voice_channels)
    usados = set()

    for clave, nombre_nuevo in objetivos:
        canal_match = None
        for vc in canales_existentes:
            if vc.id in usados:
                continue
            nombre_norm = vc.name.lower()
            if clave == "miembros" and ("miembro" in nombre_norm or "ᴍɪᴇᴍʙʀᴏ" in nombre_norm):
                canal_match = vc
                break
            elif clave == "linea" and ("linea" in nombre_norm or "ʟɪɴᴇᴀ" in nombre_norm):
                canal_match = vc
                break
            elif clave == "llamada" and ("llamada" in nombre_norm or "ʟʟᴀᴍᴀᴅᴀ" in nombre_norm):
                canal_match = vc
                break

        if canal_match:
            usados.add(canal_match.id)
            if canal_match.name != nombre_nuevo:
                await canal_match.edit(name=nombre_nuevo, overwrites=overwrites)
            else:
                await canal_match.edit(overwrites=overwrites)
        else:
            nuevo_vc = await guild.create_voice_channel(
                name=nombre_nuevo,
                category=cat_principal,
                overwrites=overwrites,
                reason="Contador en vivo de Discord",
            )
            usados.add(nuevo_vc.id)

    for vc in canales_existentes:
        if vc.id not in usados:
            try:
                await vc.delete(reason="Eliminando contador antiguo sobrante")
            except Exception:
                pass

async def ejecutar_borrar_stats(guild: discord.Guild):
    categorias = _obtener_categorias_stats(guild)
    for cat in categorias:
        for ch in list(cat.channels):
            try:
                await ch.delete(reason="Comando !delstats / !deleteall")
            except Exception:
                pass
        try:
            await cat.delete(reason="Comando !delstats / !deleteall")
        except Exception:
            pass

async def ejecutar_setup_guias(guild: discord.Guild):
    cat_bienvenidos = _buscar_categoria_bienvenidos(guild)
    if not cat_bienvenidos:
        cat_bienvenidos = await guild.create_category(name=NOMBRE_CATEGORIA_BIENVENIDOS)

    overwrites_lectura = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True),
    }

    canales_protegidos_ids = {ID_CANAL_RANGOS, ID_CANAL_REINICIOS}

    for guia in GUIAS_DEFINICION:
        clave = guia["clave_unica"]
        canal_objetivo = None

        for tc in cat_bienvenidos.text_channels:
            if tc.id in canales_protegidos_ids:
                continue
            nombre_limpio = tc.name.lower()
            if "bienvenidos" in nombre_limpio or "rangos" in nombre_limpio:
                continue
            if clave in nombre_limpio:
                canal_objetivo = tc
                break

        if not canal_objetivo:
            canal_objetivo = await guild.create_text_channel(
                name=guia["nombre_canal"],
                category=cat_bienvenidos,
                overwrites=overwrites_lectura,
                reason=f"Creación independiente de guía: {clave}",
            )
        else:
            await canal_objetivo.edit(name=guia["nombre_canal"], overwrites=overwrites_lectura)

        try:
            await canal_objetivo.purge(limit=20, check=lambda m: m.author == bot.user)
        except Exception:
            pass

        embed = discord.Embed(
            title=guia["titulo"],
            description=guia["descripcion"],
            color=guia["color"],
        )
        embed.set_footer(text="CharletaBot • Guía oficial del servidor")
        await canal_objetivo.send(embed=embed)
        await asyncio.sleep(0.6)

async def ejecutar_setup_roles(guild: discord.Guild):
    canal_rangos = guild.get_channel(ID_CANAL_RANGOS)
    if not canal_rangos:
        for tc in guild.text_channels:
            if "rangos" in tc.name.lower():
                canal_rangos = tc
                break
    if not canal_rangos:
        return False

    try:
        await canal_rangos.purge(limit=25, check=lambda m: m.author == bot.user)
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 SELECCIONA TUS ROLES DE JUEGOS",
        description=(
            "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.\n\n"
            "Así recibirás avisos cuando alguien use `jugar <juego>` para montar grupo."
        ),
        color=0x5865F2,
    )
    embed.set_footer(text="CharletaBot • Pulsa un botón para activar o desactivar el rol")
    await canal_rangos.send(embed=embed, view=VistaRolesJuegos())
    return True

async def actualizar_canal_reinicios(guild: discord.Guild = None):
    if guild is None and bot.guilds:
        guild = bot.guilds[0]
    if not guild:
        return False

    canal = guild.get_channel(ID_CANAL_REINICIOS)
    if not canal:
        for tc in guild.text_channels:
            if "reinicios" in tc.name.lower():
                canal = tc
                break
    if not canal:
        return False

    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — SERVIDORES FIVEM",
        description="Todos los horarios están expresados en **hora española (`Europe/Madrid`)**.",
        color=0xE67E22,
        timestamp=datetime.datetime.now(ZONA_HORARIA),
    )

    for key, srv in SERVIDORES_FIVEM.items():
        horarios = " • ".join(srv.get("reinicios", [])) or "No configurados"
        proximo = calcular_proximo_reinicio(srv.get("reinicios", []))
        embed.add_field(
            name=f"🚓 {srv['nombre']}",
            value=f"**Horarios:** `{horarios}`\n**Próximo:** {proximo}\n**Conexión:** `{srv['connect']}`",
            inline=False,
        )

    embed.set_footer(text="CharletaBot • Actualizado automáticamente")

    mensaje_bot = None
    try:
        async for msg in canal.history(limit=15):
            if msg.author == bot.user and msg.embeds:
                mensaje_bot = msg
                break
    except Exception:
        pass

    if mensaje_bot:
        await mensaje_bot.edit(embed=embed)
    else:
        await canal.send(embed=embed)
    return True

# ==============================================================================
# 6. TAREAS PERIÓDICAS Y EVENTOS DEL BOT
# ==============================================================================
@tasks.loop(minutes=6)
async def tarea_actualizar_stats():
    for guild in bot.guilds:
        try:
            if _obtener_categorias_stats(guild):
                await ejecutar_setup_stats(guild)
        except Exception as e:
            print(f"Error actualizando stats: {e}")

@tasks.loop(minutes=15)
async def tarea_actualizar_reinicios():
    for guild in bot.guilds:
        try:
            await actualizar_canal_reinicios(guild)
        except Exception as e:
            print(f"Error actualizando reinicios: {e}")

@bot.event
async def on_ready():
    bot.add_view(VistaRolesJuegos())
    if not tarea_actualizar_stats.is_running():
        tarea_actualizar_stats.start()
    if not tarea_actualizar_reinicios.is_running():
        tarea_actualizar_reinicios.start()
    print(f"✅ CharletaBot conectado como {bot.user} (ID: {bot.user.id})")

@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    guild = member.guild

    # 1. Auto-expulsión inmediata en canales de [ 📊 ] ESTADÍSTICAS [ 📊 ] (incluso Admins)
    if after.channel and after.channel.category:
        cat_name = after.channel.category.name.lower()
        if after.channel.category.name.strip() == NOMBRE_CATEGORIA_STATS or "estadísticas" in cat_name or "estadisticas" in cat_name:
            try:
                await member.move_to(None, reason="Canal solo informativo de estadísticas")
            except Exception:
                pass
            return

    # 2. Creación automática de Cueva de Voz al entrar a "➕ Crear Cueva"
    if after.channel and (
        after.channel.name.strip() == NOMBRE_CANAL_CREADOR_VOZ
        or "crear cueva" in after.channel.name.lower()
    ):
        categoria = after.channel.category
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
            member: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
        }
        try:
            nueva_cueva = await guild.create_voice_channel(
                name=f"🔊 Cueva de {member.display_name}",
                category=categoria,
                overwrites=overwrites,
                reason="Cueva de voz automática",
            )
            cuevas_activas[nueva_cueva.id] = member.id
            await member.move_to(nueva_cueva)

            embed = discord.Embed(
                title=f"🔊 Panel de control — Cueva de {member.display_name}",
                description="Usa estos botones para gestionar tu sala privada. Se borrará sola cuando todos salgan.",
                color=0x2ECC71,
            )
            await nueva_cueva.send(
                content=member.mention,
                embed=embed,
                view=VistaControlCueva(member.id, nueva_cueva.id),
            )
        except Exception as e:
            print(f"Error creando cueva: {e}")

    # 3. Borrado automático de Cueva de Voz al quedarse vacía
    if before.channel and before.channel.id in cuevas_activas:
        if len(before.channel.members) == 0:
            cuevas_activas.pop(before.channel.id, None)
            try:
                await before.channel.delete(reason="Cueva de voz vacía")
            except Exception:
                pass

# ==============================================================================
# 7. MENSAJES SIN PREFIJO ("ip", "jugar <juego>") Y COMANDOS POR MD
# ==============================================================================
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = message.content.strip()
    contenido_low = contenido.lower()

    # --- COMANDOS PRIVADOS POR MENSAJE DIRECTO (EXCLUSIVOS OWNER_ID) ---
    if message.guild is None:
        if message.author.id != OWNER_ID:
            return

        partes = contenido.split()
        if not partes:
            return
        cmd = partes[0].lower()

        if cmd in ("!ban", "!unban", "!kick", "!suspense"):
            guild = bot.guilds[0] if bot.guilds else None
            if not guild:
                await message.channel.send("❌ No estoy conectado a ningún servidor.")
                return

            member_owner = guild.get_member(OWNER_ID)
            if not member_owner or not member_owner.guild_permissions.administrator:
                await message.channel.send("❌ Debes estar dentro del servidor con permisos de administrador.")
                return

            if cmd == "!suspense":
                try:
                    await member_owner.timeout(None)
                    await message.channel.send("✅ Aislamiento retirado correctamente.")
                except Exception as e:
                    await message.channel.send(f"❌ No pude quitar el aislamiento: `{e}`")
                return

            if len(partes) < 2 or not partes[1].isdigit():
                await message.channel.send(f"⚠️ Uso correcto: `{cmd} <ID_NUMERICA> [motivo]`")
                return

            target_id = int(partes[1])
            motivo = " ".join(partes[2:]) if len(partes) > 2 else "Acción ejecutada por administración"

            try:
                if cmd == "!ban":
                    await guild.ban(discord.Object(id=target_id), reason=motivo)
                    await message.channel.send(f"🔨 Usuario `{target_id}` **baneado** del servidor.")
                elif cmd == "!unban":
                    await guild.unban(discord.Object(id=target_id), reason=motivo)
                    await message.channel.send(f"✅ Usuario `{target_id}` **desbaneado** del servidor.")
                elif cmd == "!kick":
                    miembro_obj = guild.get_member(target_id)
                    if not miembro_obj:
                        await message.channel.send("⚠️ Ese usuario no está actualmente dentro del servidor.")
                        return
                    await miembro_obj.kick(reason=motivo)
                    await message.channel.send(f"👢 Usuario **{miembro_obj}** (`{target_id}`) **expulsado** del servidor.")
            except Exception as e:
                await message.channel.send(f"❌ Error ejecutando `{cmd}`: `{e}`")
            return

        await bot.process_commands(message)
        return

    # --- MENSAJES DENTRO DEL SERVIDOR ---
    # 1. Comando "ip" (selector o gestión)
    if contenido_low == "ip":
        embed = discord.Embed(
            title="🚓 CONEXIÓN A SERVIDORES FIVEM",
            description="Elige un servidor en el menú desplegable para ver su estado en vivo, horarios de reinicio y botón de conexión directa.",
            color=0x3498DB,
        )
        await message.channel.send(embed=embed, view=VistaSelectorFiveM())
        return

    if contenido_low.startswith("ip añadir ") or contenido_low.startswith("ip anadir "):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("❌ Solo los administradores pueden añadir servidores.", delete_after=5)
            return
        tokens = contenido.split()
        if len(tokens) < 4:
            await message.channel.send("⚠️ Uso: `ip añadir <nombre> <cfx_id> [04:00 12:00 20:00]`")
            return
        nombre_srv = tokens[2]
        cfx_id = _parse_cfx_id(tokens[3])
        horas = [h for h in tokens[4:] if re.match(r"^\d{1,2}:\d{2}$", h)]
        clave = re.sub(r"[^a-z0-9]", "", nombre_srv.lower()) or cfx_id

        SERVIDORES_FIVEM[clave] = {
            "nombre": nombre_srv,
            "cfx_id": cfx_id,
            "url_join": f"https://cfx.re/join/{cfx_id}",
            "connect": f"connect cfx.re/join/{cfx_id}",
            "reinicios": horas,
            "color": 0x3498DB,
        }
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(message.guild)
        await message.channel.send(
            f"✅ Servidor **{nombre_srv}** (`cfx.re/join/{cfx_id}`) guardado y añadido a reinicios."
        )
        return

    if contenido_low.startswith("ip borrar "):
        if not message.author.guild_permissions.administrator:
            await message.channel.send("❌ Solo los administradores pueden borrar servidores.", delete_after=5)
            return
        objetivo = re.sub(r"[^a-z0-9]", "", contenido[10:].strip().lower())
        encontrado = None
        for k, srv in SERVIDORES_FIVEM.items():
            if objetivo in k or objetivo in re.sub(r"[^a-z0-9]", "", srv["nombre"].lower()):
                encontrado = k
                break
        if not encontrado:
            await message.channel.send("⚠️ No encontré ningún servidor con ese nombre.")
            return
        nombre_borrado = SERVIDORES_FIVEM.pop(encontrado)["nombre"]
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(message.guild)
        await message.channel.send(f"🗑️ Servidor **{nombre_borrado}** eliminado correctamente.")
        return

    # 2. Comando "jugar <juego>"
    if contenido_low.startswith("jugar "):
        juego_txt = contenido_low[6:].strip()
        juego_match = None
        for j in JUEGOS_CONFIG:
            if juego_txt in j["aliases"] or any(a in juego_txt for a in j["aliases"]):
                juego_match = j
                break

        if not juego_match:
            lista_nombres = ", ".join(j["nombre"] for j in JUEGOS_CONFIG)
            await message.channel.send(
                f"⚠️ No reconozco ese juego. Juegos disponibles: **{lista_nombres}**.",
                delete_after=8,
            )
            return

        ahora_ts = datetime.datetime.now().timestamp()
        user_id = message.author.id
        jid = juego_match["id"]

        # Comprobar pausa larga de 10 minutos
        fin_pausa = cooldowns_jugar_global.get((user_id, jid), 0)
        if ahora_ts < fin_pausa:
            rest = int(fin_pausa - ahora_ts)
            await message.channel.send(
                f"⏳ Has usado 2 avisos seguidos de **{juego_match['nombre']}**. Espera **{rest // 60}m {rest % 60}s**.",
                delete_after=6,
            )
            return

        # Comprobar cooldown corto de 1m30s
        ultimo = cooldowns_jugar_usuario.get((user_id, jid), 0)
        if ahora_ts - ultimo < 90:
            rest = int(90 - (ahora_ts - ultimo))
            await message.channel.send(
                f"⏳ Espera **{rest} segundos** antes de volver a avisar para **{juego_match['nombre']}**.",
                delete_after=5,
            )
            return

        cooldowns_jugar_usuario[(user_id, jid)] = ahora_ts
        contador_avisos_juego[(user_id, jid)] = contador_avisos_juego.get((user_id, jid), 0) + 1
        if contador_avisos_juego[(user_id, jid)] >= 2:
            cooldowns_jugar_global[(user_id, jid)] = ahora_ts + 600
            contador_avisos_juego[(user_id, jid)] = 0

        # Buscar canal y rol del juego
        canal_juego = None
        for tc in message.guild.text_channels:
            c_clean = re.sub(r"[^a-z0-9]", "", tc.name.lower())
            if any(k in c_clean for k in juego_match["canal_keys"]):
                canal_juego = tc
                break
        if not canal_juego:
            canal_juego = message.channel

        rol_juego = None
        for r in message.guild.roles:
            r_clean = re.sub(r"[^a-z0-9]", "", r.name.lower())
            if any(k in r_clean for k in juego_match["rol_keys"]):
                rol_juego = r
                break

        mencion_rol = rol_juego.mention if rol_juego else f"**@{juego_match['nombre']}**"
        embed = discord.Embed(
            title=f"{juego_match['emoji']} ¡BUSCANDO GRUPO PARA {juego_match['nombre'].upper()}!",
            description=f"{message.author.mention} quiere jugar a **{juego_match['nombre']}**. ¡Únete a llamada!",
            color=0x2ECC71,
        )
        await canal_juego.send(content=mencion_rol, embed=embed)
        if canal_juego.id != message.channel.id:
            await message.channel.send(
                f"✅ Aviso enviado en {canal_juego.mention} para **{juego_match['nombre']}**.",
                delete_after=5,
            )
        return

    await bot.process_commands(message)

# ==============================================================================
# 8. COMANDOS CON PREFIJO (!) — SETUP UNIFICADO Y CONSULTAS
# ==============================================================================
@bot.command(name="setupall")
@commands.has_permissions(administrator=True)
async def cmd_setupall(ctx: commands.Context):
    aviso = await ctx.send("⚙️ **Configurando todo el servidor...** dame unos segundos.")
    await ejecutar_setup_stats(ctx.guild)
    await ejecutar_setup_guias(ctx.guild)
    await ejecutar_setup_roles(ctx.guild)
    await actualizar_canal_reinicios(ctx.guild)
    await aviso.edit(
        content=(
            "✅ **¡Todo el servidor ha quedado configurado al 100 %!**\n"
            "• 📊 **Estadísticas** creadas arriba del todo.\n"
            "• 📖 **5 Guías** publicadas dentro de `[ 😁 ] BIENVENIDOS- [ 🥵 ]`.\n"
            "• 🎮 **9 Botones de roles** publicados en `#🌈｜RANGOS`.\n"
            "• ⏰ **Horarios FiveM** actualizados en `#reinicios-fivem`."
        )
    )

@bot.command(name="deleteall", aliases=["delall"])
@commands.has_permissions(administrator=True)
async def cmd_deleteall(ctx: commands.Context):
    aviso = await ctx.send("🧹 **Desmontando toda la configuración del bot...**")
    await ejecutar_borrar_stats(ctx.guild)

    cat_bienvenidos = _buscar_categoria_bienvenidos(ctx.guild)
    canales_protegidos = {ID_CANAL_RANGOS, ID_CANAL_REINICIOS}
    claves_guias = [g["clave_unica"] for g in GUIAS_DEFINICION]

    if cat_bienvenidos:
        for tc in list(cat_bienvenidos.text_channels):
            if tc.id in canales_protegidos:
                continue
            n_low = tc.name.lower()
            if "bienvenidos" in n_low or "rangos" in n_low:
                continue
            if any(k in n_low for k in claves_guias):
                try:
                    await tc.delete(reason="Comando !deleteall")
                except Exception:
                    pass

    for cid in (ID_CANAL_RANGOS, ID_CANAL_REINICIOS):
        ch = ctx.guild.get_channel(cid)
        if ch:
            try:
                await ch.purge(limit=30, check=lambda m: m.author == bot.user)
            except Exception:
                pass

    for vc_id in list(cuevas_activas.keys()):
        vc = ctx.guild.get_channel(vc_id)
        if vc and len(vc.members) == 0:
            cuevas_activas.pop(vc_id, None)
            try:
                await vc.delete(reason="Comando !deleteall")
            except Exception:
                pass

    await aviso.edit(content="✅ **Todo lo creado por el bot ha sido eliminado.** Tus canales originales siguen intactos.")

@bot.command(name="setupstats")
@commands.has_permissions(administrator=True)
async def cmd_setupstats(ctx: commands.Context):
    await ejecutar_setup_stats(ctx.guild)
    await ctx.send("✅ **Estadísticas superiores creadas y actualizadas.**", delete_after=6)

@bot.command(name="delstats")
@commands.has_permissions(administrator=True)
async def cmd_delstats(ctx: commands.Context):
    await ejecutar_borrar_stats(ctx.guild)
    await ctx.send("🗑️ **Categoría de estadísticas eliminada.**", delete_after=6)

@bot.command(name="setupguias")
@commands.has_permissions(administrator=True)
async def cmd_setupguias(ctx: commands.Context):
    aviso = await ctx.send("📖 **Creando y rellenando los 5 canales de guías...**")
    await ejecutar_setup_guias(ctx.guild)
    await aviso.edit(content="✅ **Las 5 guías han quedado creadas dentro de `[ 😁 ] BIENVENIDOS- [ 🥵 ]`.**")

@bot.command(name="setuproles")
@commands.has_permissions(administrator=True)
async def cmd_setuproles(ctx: commands.Context):
    ok = await ejecutar_setup_roles(ctx.guild)
    if ok:
        await ctx.send("✅ **Tarjeta de 9 roles publicada en `#🌈｜RANGOS`.**", delete_after=6)
    else:
        await ctx.send("⚠️ No encontré el canal de rangos.", delete_after=6)

@bot.command(name="setupreinicios")
@commands.has_permissions(administrator=True)
async def cmd_setupreinicios(ctx: commands.Context):
    ok = await actualizar_canal_reinicios(ctx.guild)
    if ok:
        await ctx.send("✅ **Tabla de horarios FiveM actualizada en `#reinicios-fivem`.**", delete_after=6)
    else:
        await ctx.send("⚠️ No encontré el canal de reinicios.", delete_after=6)

@bot.command(name="estado")
async def cmd_estado(ctx: commands.Context):
    msg_espera = await ctx.send("🔍 **Consultando servidores de FiveM en vivo...**")
    embed = discord.Embed(
        title="📊 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x3498DB,
        timestamp=datetime.datetime.now(ZONA_HORARIA),
    )

    for key, srv in SERVIDORES_FIVEM.items():
        est = await consultar_servidor_fivem(srv["cfx_id"])
        if est["online"]:
            valor = f"🟢 **Online** — `{est['clients']}/{est['max']}` jugadores • Cola: `{est['queue']}`\n`{srv['connect']}`"
        else:
            valor = f"🔴 **Sin respuesta / Offline**\n`{srv['connect']}`"
        embed.add_field(name=f"🚓 {srv['nombre']}", value=valor, inline=False)

    await msg_espera.edit(content=None, embed=embed)

@bot.command(name="reinicios")
async def cmd_reinicios(ctx: commands.Context, accion: str = None, servidor: str = None, *horas: str):
    if accion and accion.lower() == "set":
        if not ctx.author.guild_permissions.administrator:
            await ctx.send("❌ Solo los administradores pueden editar horarios.", delete_after=5)
            return
        if not servidor or not horas:
            await ctx.send("⚠️ Uso: `!reinicios set <servidor> 06:00 14:00 22:00`")
            return
        objetivo = re.sub(r"[^a-z0-9]", "", servidor.lower())
        encontrado = None
        for k, srv in SERVIDORES_FIVEM.items():
            if objetivo in k or objetivo in re.sub(r"[^a-z0-9]", "", srv["nombre"].lower()):
                encontrado = k
                break
        if not encontrado:
            await ctx.send("⚠️ Servidor no encontrado en la lista.")
            return
        horas_validas = [h for h in horas if re.match(r"^\d{1,2}:\d{2}$", h)]
        if not horas_validas:
            await ctx.send("⚠️ Formato de hora inválido. Usa por ejemplo `06:00 14:00 22:00`.")
            return
        SERVIDORES_FIVEM[encontrado]["reinicios"] = horas_validas
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(ctx.guild)
        await ctx.send(
            f"✅ Horarios de **{SERVIDORES_FIVEM[encontrado]['nombre']}** actualizados a `{' • '.join(horas_validas)}`."
        )
        return

    embed = discord.Embed(
        title="⏰ PRÓXIMOS REINICIOS DE FIVEM",
        color=0xE67E22,
        timestamp=datetime.datetime.now(ZONA_HORARIA),
    )
    for key, srv in SERVIDORES_FIVEM.items():
        prox = calcular_proximo_reinicio(srv.get("reinicios", []))
        horarios_str = " • ".join(srv.get("reinicios", [])) or "Sin definir"
        embed.add_field(
            name=f"🚓 {srv['nombre']}",
            value=f"**Próximo:** {prox}\n**Diarios:** `{horarios_str}`",
            inline=False,
        )
    await ctx.send(embed=embed)

@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx: commands.Context):
    cooldowns_jugar_usuario.clear()
    contador_avisos_juego.clear()
    cooldowns_jugar_global.clear()
    await ctx.send("✅ **Todos los cooldowns de `jugar` han sido reiniciados.**", delete_after=6)

# ==============================================================================
# 9. CARGA DE MÓDULOS EXTERNOS OPCIONALES (susto_charleta.py) Y ARRANQUE
# ==============================================================================
try:
    import susto_charleta
    susto_charleta.setup(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except ImportError:
    print("ℹ️ Módulo susto_charleta no presente (opcional).")
except Exception as e:
    print(f"⚠️ Error cargando susto_charleta: {e}")

if __name__ == "__main__":
    iniciar_web()
    if not TOKEN:
        print("❌ ERROR: Falta la variable de entorno DISCORD_TOKEN / TOKEN.")
    else:
        bot.run(TOKEN)
