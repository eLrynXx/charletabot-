import os
import re
import json
import time
import random
import asyncio
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
from threading import Thread
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands, tasks
from flask import Flask

app = Flask('')

@app.route('/')
def home():
    return "CharletaBot activo"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
intents.guilds = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

CANAL_RANGOS_ID = 1476985011650691172
ARCHIVO_DESTACADOS = "destacados.json"

DESTACADOS_BASE = [
    {"nombre": "Oryzon RP", "connect": "connect ovj48byi.filter.evo-shield.com", "emoji": "🌟", "cfx_id": "ovj48byi"},
    {"nombre": "Check point", "connect": "connect 8gdxovsw.filter.evo-filter.com", "emoji": "🚩", "cfx_id": "8gdxovsw"},
]

JUEGOS = {
    "fivem": {"nombre": "FiveM", "emoji": "🚓", "rol_id": 1476985696345653329, "canal_id": 1576186355883573478},
    "fortnite": {"nombre": "Fortnite", "emoji": "🔫", "rol_id": 1476985762120466494, "canal_id": 1576186563652616233},
    "repo": {"nombre": "REPO", "emoji": "📦", "rol_id": 1476985945147441234, "canal_id": 1576186718791401653},
    "minecraft": {"nombre": "Minecraft", "emoji": "🧱", "rol_id": 1476985951866847273, "canal_id": 1576187423681945620},
    "valorant": {"nombre": "Valorant", "emoji": "🎯", "rol_id": 1476985509787078799, "canal_id": 1576187070710284318},
    "phasmofobia": {"nombre": "Phasmofobia", "emoji": "👻", "rol_id": 1476985886032920707, "canal_id": 1576187755627548823},
    "dbd": {"nombre": "Dead By Daylight", "emoji": "🔪", "rol_id": 1476985598425170073, "canal_id": 1579660494694907934},
    "lol": {"nombre": "LoL", "emoji": "⚔️", "rol_id": 1476986107706085376, "canal_id": 1576187605362540635},
    "amongus": {"nombre": "Among Us", "emoji": "🚀", "rol_id": 1573324656167878708, "canal_id": 1573327916698439720},
}

CACHE_SERVIDORES = []

def limpiar_texto(texto: str) -> str:
    if not texto:
        return ""
    sin_colores = re.sub(r"\^[0-9a-zA-Z]", "", texto)
    normalizado = unicodedata.normalize("NFKD", sin_colores)
    sin_tildes = "".join(c for c in normalizado if not unicodedata.combining(c))
    limpio = re.sub(r"[^a-zA-Z0-9\s]", " ", sin_tildes)
    return re.sub(r"\s+", " ", limpio).strip()

def cargar_destacados():
    lista = list(DESTACADOS_BASE)
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extras = json.load(f)
                for item in extras:
                    if not any(d["nombre"].lower() == item["nombre"].lower() for d in lista):
                        lista.append(item)
        except Exception:
            pass
    return lista

def guardar_extra_destacado(nuevo_item):
    extras = []
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extras = json.load(f)
        except Exception:
            extras = []
    extras = [e for e in extras if e["nombre"].lower() != nuevo_item["nombre"].lower()]
    extras.append(nuevo_item)
    with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
        json.dump(extras, f, ensure_ascii=False, indent=2)

def eliminar_extra_destacado(nombre_borrar):
    if not os.path.exists(ARCHIVO_DESTACADOS):
        return False
    try:
        with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
            extras = json.load(f)
        nueva_lista = [e for e in extras if e["nombre"].lower() != nombre_borrar.lower()]
        if len(nueva_lista) == len(extras):
            return False
        with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
            json.dump(nueva_lista, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

def extraer_cfx_id(texto_connect: str) -> str:
    t = texto_connect.strip().lower().replace("connect ", "")
    if "." in t:
        return t.split(".")[0]
    if "/" in t:
        return t.rstrip("/").split("/")[-1]
    return t

HEADERS_FIVEM = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://servers.fivem.net",
    "Referer": "https://servers.fivem.net/"
}

def parsear_stream_fivem(raw_bytes: bytes):
    resultados = []
    pos = 0
    n = len(raw_bytes)
    while pos < n:
        if pos + 4 > n:
            break
        frame_len = int.from_bytes(raw_bytes[pos:pos+4], "little")
        pos += 4
        if frame_len <= 0 or pos + frame_len > n:
            break
        chunk = raw_bytes[pos:pos+frame_len]
        pos += frame_len
        try:
            text_chunk = chunk.decode("utf-8", errors="ignore")
            idx_json = text_chunk.find('{"')
            if idx_json != -1:
                json_str = text_chunk[idx_json:]
                last_brace = json_str.rfind("}")
                if last_brace != -1:
                    data = json.loads(json_str[:last_brace+1])
                    ep_idx = text_chunk[:idx_json]
                    m_id = re.search(r"([a-z0-9]{6})", ep_idx)
                    cfx_id = m_id.group(1) if m_id else ""
                    hostname = limpiar_texto(data.get("hostname", ""))
                    if hostname and cfx_id:
                        clients = int(data.get("clients", 0))
                        max_c = int(data.get("sv_maxclients", data.get("svMaxclients", 0)))
                        resultados.append({
                            "id": cfx_id,
                            "nombre": hostname,
                            "nombre_lower": hostname.lower(),
                            "clients": clients,
                            "max": max_c
                        })
        except Exception:
            continue
    return resultados

async def actualizar_cache_fivem():
    global CACHE_SERVIDORES
    url = "https://servers-frontend.fivem.net/api/servers/streamRedir/"
    try:
        timeout = aiohttp.ClientTimeout(total=25)
        async with aiohttp.ClientSession(timeout=timeout, headers=HEADERS_FIVEM) as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    raw = await resp.read()
                    parsed = parsear_stream_fivem(raw)
                    if parsed:
                        parsed.sort(key=lambda x: x["clients"], reverse=True)
                        CACHE_SERVIDORES = parsed
                        print(f"[CACHE FIVEM] Cargados {len(CACHE_SERVIDORES)} servidores.")
                else:
                    print(f"[CACHE FIVEM] Estado HTTP: {resp.status}")
    except Exception as e:
        print(f"[CACHE FIVEM] Error: {e}")

@tasks.loop(minutes=5)
async def tarea_cache_fivem():
    await actualizar_cache_fivem()

async def consultar_estado_servidor(cfx_id: str):
    for s in CACHE_SERVIDORES:
        if s["id"] == cfx_id:
            return s["clients"], s["max"]
    if not cfx_id:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    try:
        timeout = aiohttp.ClientTimeout(total=4)
        async with aiohttp.ClientSession(timeout=timeout, headers=HEADERS_FIVEM) as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    clients = int(info.get("clients", 0))
                    max_clients = int(info.get("sv_maxclients", 0))
                    return clients, max_clients
    except Exception:
        return None
    return None

def calcular_texto_cola(clients: int, max_clients: int) -> str:
    if max_clients <= 0:
        return "⚪ Estado no disponible"
    if clients < max_clients - 2:
        return f"🟢 **{clients}/{max_clients}** • Sin cola (entras directo)"
    ahora_es = datetime.now(ZoneInfo("Europe/Madrid"))
    hora = ahora_es.hour
    if 20 <= hora <= 23 or hora == 0:
        cola = "1h 30m - 2h"
    elif 17 <= hora < 20 or hora == 1:
        cola = "1h - 1h 30m"
    else:
        cola = "15m - 30m"
    return f"🔴 **{clients}/{max_clients}** • **COLA T. APROX: {cola}**"

class BotonRol(discord.ui.Button):
    def __init__(self, clave, datos):
        super().__init__(
            label=datos["nombre"],
            emoji=datos["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_{clave}"
        )
        self.rol_id = datos["rol_id"]
        self.nombre_juego = datos["nombre"]

    async def callback(self, interaction: discord.Interaction):
        rol = interaction.guild.get_role(self.rol_id)
        if not rol:
            await interaction.response.send_message("❌ No encuentro el rol en el servidor.", ephemeral=True)
            return

        if rol in interaction.user.roles:
            await interaction.user.remove_roles(rol)
            await interaction.response.send_message(f"❌ Te has quitado el rol de **{self.nombre_juego}**.", ephemeral=True)
        else:
            await interaction.user.add_roles(rol)
            await interaction.response.send_message(f"✅ Te has puesto el rol de **{self.nombre_juego}**.", ephemeral=True)

class VistaRolesPermanente(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for clave, datos in JUEGOS.items():
            self.add_item(BotonRol(clave, datos))

class MenuDestacados(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        self.lista = cargar_destacados()
        opciones = [
            discord.SelectOption(
                label=srv["nombre"][:100],
                description=f"Conectar a {srv['nombre']}"[:100],
                emoji=srv.get("emoji", "🎮"),
                value=str(idx)
            )
            for idx, srv in enumerate(self.lista[:25])
        ]
        super().__init__(placeholder="Elige un servidor destacado...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        await interaction.response.defer()
        srv = self.lista[int(self.values[0])]
        nombre = srv["nombre"]
        cmd = srv["connect"] if srv["connect"].startswith("connect ") else f"connect {srv['connect']}"
        cfx_id = srv.get("cfx_id", extraer_cfx_id(cmd))

        estado = await consultar_estado_servidor(cfx_id)
        linea_estado = f"📊 Estado: {calcular_texto_cola(estado[0], estado[1])}\n\n" if estado else ""

        embed_ip = discord.Embed(
            title=f"🎮 {nombre}",
            description=f"{linea_estado}Toma {self.autor.mention}, pégalo en el **F8**:\n\n`{cmd}`",
            color=discord.Color.green()
        )
        embed_ip.set_footer(text="Se borra en 15s para no ensuciar.")
        await interaction.message.edit(content=self.autor.mention, embed=embed_ip, view=None)

        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except Exception:
            pass

class VistaIP(discord.ui.View):
    def __init__(self, autor):
        super().__init__(timeout=25)
        self.add_item(MenuDestacados(autor))

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except Exception:
            pass

grupo_ip = app_commands.Group(name="ip", description="Buscador en vivo de FiveM y servidores destacados")

@grupo_ip.command(name="buscar", description="Busca cualquier servidor de FiveM en tiempo real")
@app_commands.describe(servidor="Escribe el nombre del servidor (ej. Origen, Rolas, Drift...)")
async def ip_buscar(interaction: discord.Interaction, servidor: str):
    if servidor.startswith("cfx_"):
        cfx_id = servidor.replace("cfx_", "")
        nombre_srv = cfx_id
        estado_txt = ""
        for s in CACHE_SERVIDORES:
            if s["id"] == cfx_id:
                nombre_srv = s["nombre"]
                estado_txt = f"📊 Estado: {calcular_texto_cola(s['clients'], s['max'])}\n\n"
                break
        embed = discord.Embed(
            title=f"🎮 {nombre_srv}",
            description=f"{estado_txt}Toma {interaction.user.mention}, aquí tienes el connect para copiar en **F8**:\n\n`connect {cfx_id}`",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    busqueda = limpiar_texto(servidor).lower()
    coincidencias = [s for s in CACHE_SERVIDORES if busqueda in s["nombre_lower"]]
    if not coincidencias:
        await interaction.response.send_message(f"❌ No encontré ningún servidor llamado **{servidor}**.", ephemeral=True)
        return

    top = coincidencias[0]
    estado_txt = f"📊 Estado: {calcular_texto_cola(top['clients'], top['max'])}\n\n"
    embed = discord.Embed(
        title=f"🎮 {top['nombre']}",
        description=f"{estado_txt}Toma {interaction.user.mention}, aquí tienes el connect para copiar en **F8**:\n\n`connect {top['id']}`",
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed, ephemeral=True)

@ip_buscar.autocomplete("servidor")
async def ip_buscar_autocomplete(interaction: discord.Interaction, current: str):
    if not CACHE_SERVIDORES:
        return [app_commands.Choice(name="⏳ Cargando lista de FiveM, prueba en 5 segundos...", value="cfx_loading")]

    busqueda = limpiar_texto(current).lower()
    if not busqueda:
        filtrados = CACHE_SERVIDORES[:25]
    else:
        palabras = busqueda.split()
        filtrados = [
            s for s in CACHE_SERVIDORES
            if all(p in s["nombre_lower"] for p in palabras)
        ][:25]

    opciones = []
    for s in filtrados:
        icono = "🔴" if (s["max"] > 0 and s["clients"] >= s["max"] - 2) else "🟢"
        etiqueta = f"{icono} [{s['clients']}/{s['max']}] {s['nombre']}"[:100]
        opciones.append(app_commands.Choice(name=etiqueta, value=f"cfx_{s['id']}"))
    return opciones

@grupo_ip.command(name="destacar", description="Añade un servidor a la lista rápida de 'ip' (Solo Admins)")
@app_commands.describe(
    nombre="Nombre que saldrá en el menú (ej. Origen RP)",
    ip_connect="Comando connect o código (ej. connect cfx.re/join/xxxxx)",
    emoji="Emoji opcional (ej. 🔥)"
)
async def ip_destacar(interaction: discord.Interaction, nombre: str, ip_connect: str, emoji: str = "🎮"):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
        return

    cmd = ip_connect.strip()
    if not cmd.lower().startswith("connect "):
        cmd = f"connect {cmd}"

    nuevo = {
        "nombre": nombre.strip(),
        "connect": cmd,
        "emoji": emoji.strip() or "🎮",
        "cfx_id": extraer_cfx_id(cmd)
    }
    guardar_extra_destacado(nuevo)
    await interaction.response.send_message(f"✅ **{nuevo['nombre']}** añadido a los servidores destacados de `ip`.", ephemeral=True)

@grupo_ip.command(name="quitar_destacado", description="Quita un servidor añadido de los destacados (Solo Admins)")
@app_commands.describe(nombre="Nombre exacto del servidor que quieres quitar")
async def ip_quitar_destacado(interaction: discord.Interaction, nombre: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
        return

    if eliminar_extra_destacado(nombre.strip()):
        await interaction.response.send_message(f"🗑️ **{nombre}** eliminado de los destacados.", ephemeral=True)
    else:
        await interaction.response.send_message("❌ No encontré ese servidor entre los destacados añadidos (los 2 base son fijos).", ephemeral=True)

bot.tree.add_command(grupo_ip)

class MenuJuegos(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        opciones = [
            discord.SelectOption(label=datos["nombre"], emoji=datos["emoji"], value=clave)
            for clave, datos in JUEGOS.items()
        ]
        super().__init__(placeholder="¿A qué jugamos?", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Pon `jugar` tú si quieres avisar a la gente.", ephemeral=True)
            return

        clave = self.values[0]
        datos = JUEGOS[clave]
        mencion_rol = f"<@&{datos['rol_id']}>"
        canal_destino = interaction.guild.get_channel(datos["canal_id"])

        frases = [
            f"Illo {mencion_rol}, {self.autor.mention} está buscando gente para darle caña. Meteos a la cueva.",
            f"Eeeh {mencion_rol}, dice {self.autor.mention} que si os hacéis unas partidas o qué.",
            f"Atentos {mencion_rol}, {self.autor.mention} ya está listo. Id entrando a llamada que empezamos.",
            f"Venga {mencion_rol}, {self.autor.mention} está esperando gente. No os hagáis los locos."
        ]

        await interaction.message.delete()

        if canal_destino:
            await canal_destino.send(random.choice(frases))
            if canal_destino.id != interaction.channel.id:
                await interaction.followup.send(f"✅ Toque dado en {canal_destino.mention}", ephemeral=True)
        else:
            await interaction.channel.send(random.choice(frases))

class VistaJuegos(discord.ui.View):
    def __init__(self, autor):
        super().__init__(timeout=25)
        self.add_item(MenuJuegos(autor))

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except Exception:
            pass

canales_temporales = []

@bot.event
async def on_voice_state_update(member, before, after):
    if after.channel and "crear cueva" in after.channel.name.lower():
        categoria = after.channel.category
        nuevo_canal = await member.guild.create_voice_channel(
            name=f"🔊 Cueva de {member.display_name}",
            category=categoria
        )
        canales_temporales.append(nuevo_canal.id)
        await member.move_to(nuevo_canal)

    if before.channel and before.channel.id in canales_temporales:
        if len(before.channel.members) == 0:
            canales_temporales.remove(before.channel.id)
            await before.channel.delete()

@bot.event
async def on_ready():
    bot.add_view(VistaRolesPermanente())
    if not tarea_cache_fivem.is_running():
        tarea_cache_fivem.start()
    try:
        await bot.tree.sync()
    except Exception as e:
        print(f"Error al sincronizar comandos: {e}")
    print(f"Conectado como {bot.user}")

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    texto = message.content.lower().strip()

    if texto == "!panelroles" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        embed_roles = discord.Embed(
            title="🎮 ROLES DE JUEGOS Y GUÍA RÁPIDA",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.\n"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*\n\n"
                "**📌 ¿Cómo funciona lo de los juegos?**\n"
                "• **Ponte tus roles:** Dale clic a los botones de tus juegos favoritos para que te llegue aviso cuando alguien quiera jugar.\n"
                "• **Busca gente (`jugar`):** Escribe `jugar` en cualquier chat, elige el juego en el menú y el bot mencionará automáticamente a todos los que tengan ese rol en su canal correspondiente."
            ),
            color=discord.Color.purple()
        )
        embed_roles.set_footer(text="CHARLETA⭐ • Selecciona tus juegos abajo")
        await message.channel.send(embed=embed_roles, view=VistaRolesPermanente())

    elif texto == "!avisoroles" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        await message.channel.send(
            f"@everyone acordaos de darle a los botones en <#{CANAL_RANGOS_ID}> para estar atentos cuando alguien quiera jugar a algo."
        )

    elif texto == "ip":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(
            description=f"Dime {message.author.mention}, ¿a qué servidor destacado entras?\n*(Para buscar cualquier otro servidor en vivo usa `/ip buscar`)*",
            color=discord.Color.blurple()
        )
        vista = VistaIP(message.author)
        msg = await message.channel.send(content=message.author.mention, embed=embed, view=vista)
        vista.mensaje = msg

    elif texto == "jugar":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(description=f"{message.author.mention}, elige el juego para pegar el toque a la gente:", color=discord.Color.orange())
        vista = VistaJuegos(message.author)
        msg = await message.channel.send(content=message.author.mention, embed=embed, view=vista)
        vista.mensaje = msg

keep_alive()
bot.run(os.environ['TOKEN'])
