import os
import json
import re
import unicodedata
import discord
from discord import app_commands
from discord.ext import commands
import asyncio
import random
import aiohttp
from datetime import datetime
from zoneinfo import ZoneInfo
from threading import Thread
from flask import Flask

# --- MINI SERVIDOR WEB (NO TOCAR) ---
app = Flask('')

@app.route('/')
def home():
    return "CharletaBot activo"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# --- CONFIGURACIÓN DEL BOT ---
intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
intents.guilds = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ID del canal de rangos
CANAL_RANGOS_ID = 1476985011650691172

# --- DICCIONARIO EXACTO DE JUEGOS, ROLES Y CANALES ---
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

# --- SERVIDORES DESTACADOS FIJOS + DINÁMICOS ---
DESTACADOS_FIJOS = {
    "ory": {
        "nombre": "Oryzon RP",
        "emoji": "🌟",
        "connect": "connect ovj48byi.filter.evo-shield.com",
        "cfx_id": "ovj48byi",
        "tiene_cola": False
    },
    "check": {
        "nombre": "Check point",
        "emoji": "🚩",
        "connect": "connect 8gdxovsw.filter.evo-filter.com",
        "cfx_id": "8gdxovsw",
        "tiene_cola": True
    }
}

ARCHIVO_DESTACADOS = "destacados_extra.json"

def cargar_destacados():
    todos = dict(DESTACADOS_FIJOS)
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extras = json.load(f)
                todos.update(extras)
        except Exception:
            pass
    return todos

def guardar_extra(clave, datos):
    extras = {}
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extras = json.load(f)
        except Exception:
            pass
    extras[clave] = datos
    with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
        json.dump(extras, f, ensure_ascii=False, indent=2)

def eliminar_extra(clave):
    if not os.path.exists(ARCHIVO_DESTACADOS):
        return False
    try:
        with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
            extras = json.load(f)
        if clave in extras:
            del extras[clave]
            with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
                json.dump(extras, f, ensure_ascii=False, indent=2)
            return True
    except Exception:
        pass
    return False

# --- UTILIDADES API FIVEM Y BÚSQUEDA INTELIGENTE ---
cache_fivem = {"lista": [], "ultima_actualizacion": 0}

def limpiar_nombre_fivem(texto):
    if not texto:
        return "Servidor sin nombre"
    sin_colores = re.sub(r"\^[0-9a-zA-Z]", "", texto)
    normalizado = unicodedata.normalize("NFKD", sin_colores)
    sin_tildes = "".join(c for c in normalizado if not unicodedata.combining(c))
    limpio = re.sub(r"\s+", " ", sin_tildes).strip()
    return limpio

def texto_busqueda(texto):
    limpio = limpiar_nombre_fivem(texto).lower()
    return re.sub(r"[^a-z0-9\s]", "", limpio)

async def obtener_servidores_fivem():
    ahora = asyncio.get_event_loop().time()
    if cache_fivem["lista"] and (ahora - cache_fivem["ultima_actualizacion"] < 120):
        return cache_fivem["lista"]

    url = "https://servers-frontend.fivem.net/api/servers/streamRedir/"
    headers = {"User-Agent": "Mozilla/5.0"}
    servidores = []
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=15) as resp:
                if resp.status == 200:
                    raw = await resp.read()
                    texto = raw.decode("utf-8", errors="ignore")
                    bloques = re.findall(r'\{[^{}]*"hostname"[^{}]*\}', texto)
                    for b in bloques:
                        try:
                            data = json.loads(b)
                            cfx_id = data.get("EndPoint") or data.get("id")
                            hostname = limpiar_nombre_fivem(data.get("hostname", ""))
                            clients = int(data.get("clients", 0))
                            max_clients = int(data.get("sv_maxclients", 0))
                            if cfx_id and hostname:
                                servidores.append({
                                    "id": cfx_id,
                                    "nombre": hostname[:85],
                                    "busqueda": texto_busqueda(hostname),
                                    "jugadores": clients,
                                    "max": max_clients
                                })
                        except Exception:
                            continue
    except Exception:
        pass

    if servidores:
        servidores.sort(key=lambda s: s["jugadores"], reverse=True)
        cache_fivem["lista"] = servidores
        cache_fivem["ultima_actualizacion"] = ahora

    return cache_fivem["lista"]

async def consultar_estado_servidor(cfx_id, tiene_cola=False):
    if not cfx_id:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=8) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    clients = int(info.get("clients", 0))
                    max_clients = int(info.get("sv_maxclients", 0))

                    if max_clients > 0 and clients >= max_clients - 2:
                        if tiene_cola:
                            hora_es = datetime.now(ZoneInfo("Europe/Madrid")).hour
                            if 21 <= hora_es or hora_es < 2:
                                cola_str = "COLA T. APROX: 1h 30m - 2h"
                            elif 17 <= hora_es < 21:
                                cola_str = "COLA T. APROX: 1h"
                            else:
                                cola_str = "COLA T. APROX: 15m - 30m"
                            return f"🔴 **{clients}/{max_clients}** • **{cola_str}**"
                        else:
                            return f"🔴 **{clients}/{max_clients}** • Servidor lleno"
                    else:
                        return f"🟢 **{clients}/{max_clients}** • Huecos libres (sin cola)"
    except Exception:
        pass
    return None

# --- 1. BOTONES PERMANENTES DE ROLES (#RANGOS) ---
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

@bot.event
async def on_ready():
    bot.add_view(VistaRolesPermanente())
    try:
        synced = await bot.tree.sync()
        print(f"Comandos slash sincronizados: {len(synced)}")
    except Exception as e:
        print(f"Error al sincronizar comandos slash: {e}")
    print(f"Conectado como {bot.user}")

# --- 2. MENÚ DE DESTACADOS FIVEM (COMANDO 'ip') ---
class MenuDestacados(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        self.destacados = cargar_destacados()
        opciones = []
        for clave, datos in list(self.destacados.items())[:25]:
            opciones.append(
                discord.SelectOption(
                    label=datos["nombre"],
                    description=f"Sacar connect de {datos['nombre']}",
                    emoji=datos.get("emoji", "🎮"),
                    value=clave
                )
            )
        super().__init__(placeholder="Elige un servidor destacado...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        clave = self.values[0]
        datos = self.destacados.get(clave)
        if not datos:
            await interaction.response.send_message("❌ Ese servidor ya no está en destacados.", ephemeral=True)
            return

        await interaction.response.defer()
        estado_txt = await consultar_estado_servidor(datos.get("cfx_id"), datos.get("tiene_cola", False))

        linea_estado = f"📊 Estado: {estado_txt}\n" if estado_txt else ""
        comando_fmt = f"`{datos['connect']}`"

        embed_ip = discord.Embed(
            title=f"{datos.get('emoji', '🎮')} {datos['nombre']}",
            description=f"{linea_estado}Toma {self.autor.mention}, pégalo en el **F8**:\n\n{comando_fmt}",
            color=discord.Color.green()
        )
        embed_ip.set_footer(text="Se borra en 15s para no ensuciar.")
        await interaction.edit_original_response(content=self.autor.mention, embed=embed_ip, view=None)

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

# --- 3. COMANDOS SLASH '/ip' (BUSCADOR EN VIVO + DESTACADOS) ---
grupo_ip = app_commands.Group(name="ip", description="Buscador en vivo de FiveM y gestión de servidores destacados")

async def autocompletar_servidores(interaction: discord.Interaction, current: str):
    servidores = await obtener_servidores_fivem()
    consulta = texto_busqueda(current)
    palabras = consulta.split()

    resultados = []
    for s in servidores:
        if not palabras or all(p in s["busqueda"] for p in palabras):
            semaforo = "🔴" if (s["max"] > 0 and s["jugadores"] >= s["max"]) else "🟢"
            etiqueta = f"{semaforo} {s['nombre'][:65]} ({s['jugadores']}/{s['max']})"
            resultados.append(app_commands.Choice(name=etiqueta[:100], value=s["id"]))
            if len(resultados) >= 25:
                break
    return resultados

@grupo_ip.command(name="buscar", description="Busca cualquier servidor de FiveM en tiempo real mientras escribes")
@app_commands.describe(servidor="Escribe el nombre del servidor (ej. Rolas, Drift, Carreras...)")
@app_commands.autocomplete(servidor=autocompletar_servidores)
async def ip_buscar(interaction: discord.Interaction, servidor: str):
    await interaction.response.defer(ephemeral=True)
    servidores = await obtener_servidores_fivem()
    encontrado = next((s for s in servidores if s["id"] == servidor), None)

    if encontrado:
        nombre = encontrado["nombre"]
        cfx_id = encontrado["id"]
    else:
        nombre = servidor
        cfx_id = servidor

    estado_txt = await consultar_estado_servidor(cfx_id, tiene_cola=False)
    linea_estado = f"📊 Estado: {estado_txt}\n" if estado_txt else ""

    embed = discord.Embed(
        title=f"🎮 {nombre}",
        description=f"{linea_estado}Toma {interaction.user.mention}, aquí tienes el connect para copiar en F8:\n\n`connect cfx.re/join/{cfx_id}`",
        color=discord.Color.green()
    )
    await interaction.followup.send(embed=embed, ephemeral=True)

@grupo_ip.command(name="destacar", description="Añade un servidor nuevo a la lista rápida del comando 'ip' (Solo Admins)")
@app_commands.describe(
    nombre="Nombre del servidor (ej. Rolas Academy)",
    connect="Comando connect o IP (ej. connect cfx.re/join/xxxxx)",
    emoji="Emoji opcional para el menú (ej. 🔥)"
)
async def ip_destacar(interaction: discord.Interaction, nombre: str, connect: str, emoji: str = "🎮"):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
        return

    clave = re.sub(r"[^a-z0-9]", "", nombre.lower())[:20] or f"srv_{random.randint(100,999)}"
    connect_limpio = connect.strip()
    if not connect_limpio.lower().startswith("connect "):
        connect_limpio = f"connect {connect_limpio}"

    cfx_match = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", connect_limpio)
    cfx_id = cfx_match.group(1) if cfx_match else None

    guardar_extra(clave, {
        "nombre": nombre.strip()[:50],
        "emoji": emoji.strip()[:5] or "🎮",
        "connect": connect_limpio,
        "cfx_id": cfx_id,
        "tiene_cola": False
    })
    await interaction.response.send_message(f"✅ **{nombre}** añadido a los servidores destacados de `ip`.", ephemeral=True)

@grupo_ip.command(name="quitar_destacado", description="Quita un servidor añadido de los destacados de 'ip' (Solo Admins)")
@app_commands.describe(nombre="Nombre exacto del servidor añadido que quieres quitar")
async def ip_quitar_destacado(interaction: discord.Interaction, nombre: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
        return

    clave = re.sub(r"[^a-z0-9]", "", nombre.lower())[:20]
    if eliminar_extra(clave):
        await interaction.response.send_message(f"🗑️ **{nombre}** eliminado de los destacados.", ephemeral=True)
    else:
        await interaction.response.send_message("❌ No encontré ese servidor entre los destacados añadidos (los de serie no se borran desde aquí).", ephemeral=True)

bot.tree.add_command(grupo_ip)

# --- 4. MENÚ PARA AVISAR A ROLES EN SU CANAL CORRESPONDIENTE ---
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

# --- 5. CREADOR DE CUEVAS AUTOMÁTICO ---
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

# --- EVENTO PRINCIPAL DE MENSAJES ---
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    texto = message.content.lower().strip()

    # COMANDO ADMIN: !panelroles
    if texto == "!panelroles" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        embed_roles = discord.Embed(
            title="🎮 ROLES DE JUEGOS Y GUÍA DE JUGAR",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.\n"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*\n\n"
                "**📌 ¿Cómo avisar para jugar?**\n"
                "• Escribe **`jugar`** en cualquier canal de texto.\n"
                "• Elige el juego en el desplegable que te saldrá.\n"
                "• El bot mencionará automáticamente a toda la gente que tenga ese rol dentro del canal de ese juego."
            ),
            color=discord.Color.purple()
        )
        embed_roles.set_footer(text="CHARLETA⭐ • Selecciona tus juegos abajo")
        await message.channel.send(embed=embed_roles, view=VistaRolesPermanente())

    # COMANDO ADMIN: !avisoroles
    elif texto == "!avisoroles" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        await message.channel.send(
            f"@everyone acordaos de darle a los botones en <#{CANAL_RANGOS_ID}> para estar atentos cuando alguien quiera jugar a algo."
        )

    # COMANDO: ip (Destacados rápidos)
    elif texto == "ip":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(
            description=f"Dime {message.author.mention}, ¿a cuál de nuestros servidores vas a entrar?\n*(Para buscar cualquier otro servidor en vivo usa `/ip buscar`)*",
            color=discord.Color.blurple()
        )
        vista = VistaIP(message.author)
        msg = await message.channel.send(content=message.author.mention, embed=embed, view=vista)
        vista.mensaje = msg

    # COMANDO: jugar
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
