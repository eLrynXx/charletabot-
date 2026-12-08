import os
import re
import json
import discord
from discord import app_commands
from discord.ext import commands
import asyncio
import random
import aiohttp
from datetime import datetime, timedelta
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

# --- ARCHIVO DE DESTACADOS PERSISTENTES ---
ARCHIVO_DESTACADOS = "servidores_destacados.json"

DESTACADOS_FIJOS = {
    "ory": {
        "nombre": "Oryzon RP",
        "emoji": "🌟",
        "connect": "connect ovj48byi.filter.evo-shield.com",
        "codigo": "ovj48byi",
        "fijo": True
    },
    "check": {
        "nombre": "Check point",
        "emoji": "🚩",
        "connect": "connect 8gdxovsw.filter.evo-filter.com",
        "codigo": "8gdxovsw",
        "fijo": True
    }
}

def cargar_destacados():
    datos = dict(DESTACADOS_FIJOS)
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extra = json.load(f)
                datos.update(extra)
        except Exception:
            pass
    return datos

def guardar_extra_destacado(clave, info):
    extra = {}
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extra = json.load(f)
        except Exception:
            pass
    extra[clave] = info
    with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
        json.dump(extra, f, ensure_ascii=False, indent=2)

def borrar_extra_destacado(clave):
    if not os.path.exists(ARCHIVO_DESTACADOS):
        return False
    try:
        with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
            extra = json.load(f)
        if clave in extra:
            del extra[clave]
            with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
                json.dump(extra, f, ensure_ascii=False, indent=2)
            return True
    except Exception:
        pass
    return False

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

# --- CONTROL DE COOLDOWNS Y LÍMITES DE 'JUGAR' ---
# Cooldown por usuario: 1m 30s (90 segundos)
cooldown_usuarios = {}
# Límite por juego: máx 2 avisos -> bloqueo de 10 minutos (600 segundos)
conteo_juegos = {}
bloqueo_juegos = {}

# --- CONSULTA EN VIVO DE SERVIDOR INDIVIDUAL Y COLA ---
HEADERS_CFX = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json"
}

def limpiar_nombre_fivem(nombre_raw):
    return re.sub(r"\^[0-9]", "", nombre_raw).strip()

async def obtener_info_cfx(codigo):
    if not codigo:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{codigo}"
    try:
        async with aiohttp.ClientSession(headers=HEADERS_CFX) as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=4)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    return {
                        "nombre": limpiar_nombre_fivem(info.get("hostname", "")),
                        "jugadores": info.get("clients", 0),
                        "max": info.get("sv_maxclients", 0),
                        "endpoints": info.get("connectEndPoints", [])
                    }
    except Exception:
        pass
    return None

def calcular_estado_cola(info):
    if not info or info.get("max", 0) <= 0:
        return None
    jugadores = info["jugadores"]
    max_jug = info["max"]
    porcentaje = jugadores / max_jug

    ahora_es = datetime.now(ZoneInfo("Europe/Madrid"))
    hora = ahora_es.hour
    es_hora_punta = (hora >= 21 or hora < 2)

    if porcentaje < 0.96:
        return f"🟢 **{jugadores}/{max_jug}** • Sin cola (entras directo)"
    else:
        if es_hora_punta:
            return f"🔴 **{jugadores}/{max_jug}** • **COLA T. APROX: 1h 30m - 2h**"
        else:
            return f"🔴 **{jugadores}/{max_jug}** • **COLA T. APROX: 1h**"

def extraer_codigo_fivem(entrada):
    texto = entrada.strip()
    m1 = re.search(r"servers/detail/([a-zA-Z0-9]+)", texto)
    if m1:
        return m1.group(1).lower()
    m2 = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", texto)
    if m2:
        return m2.group(1).lower()
    m3 = re.search(r"([a-zA-Z0-9]{5,8})\.filter\.", texto)
    if m3:
        return m3.group(1).lower()
    limpio = texto.replace("connect ", "").strip()
    if re.fullmatch(r"[a-zA-Z0-9]{5,8}", limpio):
        return limpio.lower()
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
        print(f"Error sincronizando slash: {e}")
    print(f"Conectado como {bot.user}")

# --- 2. MENÚ DE DESTACADOS PARA 'IP' EN EL CHAT ---
class MenuDestacados(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        destacados = cargar_destacados()
        opciones = []
        for clave, datos in list(destacados.items())[:25]:
            emoji_val = datos.get("emoji") or "🎮"
            try:
                opciones.append(discord.SelectOption(
                    label=datos["nombre"][:100],
                    description="Ver connect, cola y botón directo",
                    emoji=emoji_val,
                    value=clave
                ))
            except Exception:
                opciones.append(discord.SelectOption(
                    label=datos["nombre"][:100],
                    description="Ver connect, cola y botón directo",
                    emoji="🎮",
                    value=clave
                ))
        super().__init__(placeholder="Elige un servidor destacado...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        destacados = cargar_destacados()
        datos = destacados.get(self.values[0])
        if not datos:
            await interaction.response.send_message("❌ Ese servidor ya no está en destacados.", ephemeral=True)
            return

        await interaction.response.defer()

        nombre = datos["nombre"]
        comando = datos["connect"]
        codigo = datos.get("codigo") or extraer_codigo_fivem(comando)

        info_vivo = await obtener_info_cfx(codigo)
        estado_txt = calcular_estado_cola(info_vivo)

        desc = f"Toma {self.autor.mention}, pégalo en el **F8** o dale al botón de abajo:\n\n`{comando}`"
        if estado_txt:
            desc = f"📊 Estado: {estado_txt}\n\n" + desc

        embed_ip = discord.Embed(
            title=f"🎮 {nombre}",
            description=desc,
            color=discord.Color.green()
        )
        embed_ip.set_footer(text="Se borra en 15s para no ensuciar.")

        vista_conectar = None
        if codigo:
            vista_conectar = discord.ui.View()
            vista_conectar.add_item(discord.ui.Button(
                label="Conectar directo a FiveM",
                emoji="🎮",
                style=discord.ButtonStyle.link,
                url=f"https://cfx.re/join/{codigo}"
            ))

        await interaction.message.edit(content=self.autor.mention, embed=embed_ip, view=vista_conectar)

        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except Exception:
            pass

class VistaIPChat(discord.ui.View):
    def __init__(self, autor):
        super().__init__(timeout=30)
        self.add_item(MenuDestacados(autor))
        self.add_item(discord.ui.Button(
            label="Buscar en la web de FiveM",
            emoji="🌐",
            style=discord.ButtonStyle.link,
            url="https://servers.fivem.net"
        ))

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except Exception:
            pass

# --- 3. COMANDOS SLASH '/ip añadir' Y '/ip quitar' (SOLO ADMINS) ---
grupo_ip = app_commands.Group(name="ip", description="Gestionar servidores destacados de FiveM")

@grupo_ip.command(name="añadir", description="(Solo Admins) Añade un servidor pegando su enlace o código de FiveM")
@app_commands.describe(
    enlace="Pega el link de FiveM (servers.fivem.net o cfx.re/join/...) o el código",
    nombre="Nombre opcional (si lo dejas vacío intentará sacarlo automático)",
    emoji="Emoji opcional (ej. 🌟, 🚓, 🔥)"
)
async def ip_anadir(interaction: discord.Interaction, enlace: str, nombre: str = None, emoji: str = "🎮"):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los administradores pueden añadir servidores destacados.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)

    codigo = extraer_codigo_fivem(enlace)
    if codigo:
        info = await obtener_info_cfx(codigo)
        endpoints = info.get("endpoints", []) if info else []
        if endpoints and len(endpoints) > 0:
            comando_final = f"connect {endpoints[0]}"
        else:
            comando_final = f"connect {codigo}"

        if nombre:
            nombre_final = nombre.strip()
        elif info and info.get("nombre"):
            nombre_final = info["nombre"][:60]
        else:
            nombre_final = f"Servidor ({codigo})"
    else:
        limpio = enlace.strip()
        comando_final = limpio if limpio.lower().startswith("connect ") else f"connect {limpio}"
        nombre_final = nombre.strip() if nombre else limpio[:50]

    clave = re.sub(r"[^a-zA-Z0-9]", "", nombre_final.lower())[:20] or f"srv{random.randint(100,999)}"
    emoji_limpio = emoji.strip()[:2] if emoji and not emoji.strip().startswith(":") else "🎮"

    guardar_extra_destacado(clave, {
        "nombre": nombre_final,
        "emoji": emoji_limpio,
        "connect": comando_final,
        "codigo": codigo,
        "fijo": False
    })

    await interaction.followup.send(
        f"✅ **{nombre_final}** añadido a los servidores destacados de `ip`.\n"
        f"Comando guardado: `{comando_final}`",
        ephemeral=True
    )

@grupo_ip.command(name="quitar", description="(Solo Admins) Quita un servidor añadido de los destacados")
@app_commands.describe(servidor="Elige el servidor que quieres quitar")
async def ip_quitar(interaction: discord.Interaction, servidor: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los administradores pueden quitar servidores destacados.", ephemeral=True)
        return

    if borrar_extra_destacado(servidor):
        await interaction.response.send_message("🗑️ Servidor eliminado de los destacados.", ephemeral=True)
    else:
        await interaction.response.send_message("❌ No se puede borrar un servidor fijo o no existe.", ephemeral=True)

@ip_quitar.autocomplete("servidor")
async def autocomplete_quitar(interaction: discord.Interaction, current: str):
    destacados = cargar_destacados()
    opciones = []
    for clave, datos in destacados.items():
        if not datos.get("fijo", False):
            if current.lower() in datos["nombre"].lower():
                opciones.append(app_commands.Choice(name=datos["nombre"][:100], value=clave))
    return opciones[:25]

bot.tree.add_command(grupo_ip)

# --- 4. MENÚ PARA AVISAR A ROLES CON FILTRO, COOLDOWN Y LÍMITE ---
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
        ahora = datetime.now()

        # 1. Comprobar si tiene el rol del juego elegido
        rol_juego = interaction.guild.get_role(datos["rol_id"])
        if not rol_juego or rol_juego not in interaction.user.roles:
            try:
                await interaction.message.delete()
            except Exception:
                pass
            await interaction.response.send_message(
                f"❌ No tienes el rol de **{datos['nombre']}**. Ve a <#{CANAL_RANGOS_ID}> y añádete el rol para poder anunciar tu juego.",
                ephemeral=True
            )
            return

        # 2. Comprobar si el juego está bloqueado por límite (10 minutos)
        fin_bloqueo = bloqueo_juegos.get(clave)
        if fin_bloqueo and ahora < fin_bloqueo:
            restante = int((fin_bloqueo - ahora).total_seconds())
            mins, segs = divmod(restante, 60)
            try:
                await interaction.message.delete()
            except Exception:
                pass
            await interaction.response.send_message(
                f"⏳ Se ha llegado al límite de anuncios para **{datos['nombre']}**. Vuelve a intentarlo en **{mins}m {segs}s**.",
                ephemeral=True
            )
            return
        elif fin_bloqueo and ahora >= fin_bloqueo:
            del bloqueo_juegos[clave]
            conteo_juegos[clave] = 0

        # 3. Comprobar cooldown del usuario (1m 30s = 90s)
        ultimo_uso = cooldown_usuarios.get(interaction.user.id)
        if ultimo_uso and (ahora - ultimo_uso).total_seconds() < 90:
            restante = int(90 - (ahora - ultimo_uso).total_seconds())
            mins, segs = divmod(restante, 60)
            try:
                await interaction.message.delete()
            except Exception:
                pass
            await interaction.response.send_message(
                f"⏳ Tranquilo, espera **{mins}m {segs}s** antes de volver a anunciar otro juego.",
                ephemeral=True
            )
            return

        # Registrar uso del usuario y conteo del juego
        cooldown_usuarios[interaction.user.id] = ahora
        conteo_juegos[clave] = conteo_juegos.get(clave, 0) + 1

        mencion_rol = f"<@&{datos['rol_id']}>"
        canal_destino = interaction.guild.get_channel(datos["canal_id"])

        frases = [
            f"Illo {mencion_rol}, {self.autor.mention} está buscando gente para darle caña. Meteos a la cueva.",
            f"Eeeh {mencion_rol}, dice {self.autor.mention} que si os hacéis unas partidas o qué.",
            f"Atentos {mencion_rol}, {self.autor.mention} ya está listo. Id entrando a llamada que empezamos.",
            f"Venga {mencion_rol}, {self.autor.mention} está esperando gente. No os hagáis los locos."
        ]

        await interaction.message.delete()

        destino = canal_destino if canal_destino else interaction.channel
        # El mensaje de la gente buscando partida SE QUEDA permanente
        await destino.send(random.choice(frases))

        if destino.id != interaction.channel.id:
            await interaction.followup.send(f"✅ Toque dado en {destino.mention}", ephemeral=True)

        # 4. Si llega al límite de 2 anuncios por juego -> bloqueo de 10 minutos
        if conteo_juegos[clave] >= 2:
            bloqueo_juegos[clave] = datetime.now() + timedelta(minutes=10)
            conteo_juegos[clave] = 0
            aviso_limite = await destino.send(
                f"⏳ Se ha llegado al límite de anuncios de **{datos['nombre']}**. Se podrá volver a avisar en **10 minutos**."
            )
            # Se queda 10 minutos (600s) visible y luego se borra solo
            asyncio.create_task(borrar_tras_espera(aviso_limite, 600))

async def borrar_tras_espera(mensaje, segundos):
    await asyncio.sleep(segundos)
    try:
        await mensaje.delete()
    except Exception:
        pass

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

    # COMANDO ADMIN: !panelroles (Solo botones de roles + guía de 'jugar')
    if texto == "!panelroles" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        embed_roles = discord.Embed(
            title="🎮 ROLES DE JUEGOS",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.\n"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*\n\n"
                "**📌 ¿Cómo avisar para jugar?**\n"
                "• Escribe **`jugar`** en cualquier chat, elige el juego en el menú y el bot avisará a la gente que tenga ese rol en su canal correspondiente.\n"
                "• Necesitas tener el rol del juego puesto para poder anunciarlo."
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

    # COMANDO ADMIN: !guiafivem (Guía separada solo para FiveM)
    elif texto == "!guiafivem" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        embed_fivem = discord.Embed(
            title="🚓 GUÍA DE FIVEM EN CHARLETA",
            description=(
                "• **`ip`** → Escríbelo en el chat para sacar al instante los servidores donde solemos entrar, ver si hay cola aproximada y entrar directo con un clic sin abrir el F8.\n"
                "• **`/ip añadir`** *(Solo Admins)* → Pega el enlace de cualquier servidor de FiveM para dejarlo guardado en la lista rápida de `ip`."
            ),
            color=discord.Color.blue()
        )
        await message.channel.send(embed=embed_fivem)

    # COMANDO ADMIN: !guiavoz (Guía separada solo para las cuevas de voz)
    elif texto == "!guiavoz" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        embed_voz = discord.Embed(
            title="🔊 CUEVAS TEMPORALES",
            description=(
                "• Si están todas las salas llenas o queréis vuestro propio hueco, entra al canal **`➕ Crear Cueva`**.\n"
                "• El bot te creará automáticamente tu propia sala (**`🔊 Cueva de [Tu Nombre]`**) y te meterá dentro.\n"
                "• Cuando os salgáis todos, la sala se borra sola para no dejar canales vacíos."
            ),
            color=discord.Color.teal()
        )
        await message.channel.send(embed=embed_voz)

    # COMANDO: ip (Destacados + botón directo)
    elif texto == "ip":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(
            description=f"Dime {message.author.mention}, ¿a qué servidor vas a entrar?\n*(Si buscas otro distinto, dale al botón web de abajo)*",
            color=discord.Color.blurple()
        )
        vista = VistaIPChat(message.author)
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
