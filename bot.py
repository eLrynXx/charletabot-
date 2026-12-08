import os
import re
import json
import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import random
from datetime import datetime
from zoneinfo import ZoneInfo
from threading import Thread
from flask import Flask
import aiohttp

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

CANAL_RANGOS_ID = 1476985011650691172
ARCHIVO_DESTACADOS = "destacados_fivem.json"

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

# --- GESTIÓN DE SERVIDORES DESTACADOS ---
DESTACADOS_FIJOS = {
    "ory": {
        "nombre": "Oryzon RP",
        "emoji": "🌟",
        "connect": "connect ovj48byi.filter.evo-shield.com",
        "cfx_id": "ovj48byi",
        "fijo": True
    },
    "check": {
        "nombre": "Check point",
        "emoji": "🚩",
        "connect": "connect 8gdxovsw.filter.evo-filter.com",
        "cfx_id": "8gdxovsw",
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

def guardar_destacados_extra(todos):
    extra = {k: v for k, v in todos.items() if not v.get("fijo", False)}
    with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
        json.dump(extra, f, ensure_ascii=False, indent=2)

def extraer_codigo_fivem(entrada: str):
    texto = entrada.strip()
    m_url = re.search(r"(?:servers\.fivem\.net/servers/detail/|cfx\.re/join/)([a-zA-Z0-9]+)", texto, re.IGNORECASE)
    if m_url:
        cod = m_url.group(1).lower()
        return cod, f"connect {cod}"
    if texto.lower().startswith("connect "):
        resto = texto[8:].strip()
        cod = resto.split(".")[0].lower() if "." in resto else resto.lower()
        return cod, f"connect {resto}"
    if re.fullmatch(r"[a-zA-Z0-9]{5,12}", texto):
        cod = texto.lower()
        return cod, f"connect {cod}"
    return "", f"connect {texto}"

async def consultar_info_servidor(cfx_id: str):
    if not cfx_id:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json"
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=4) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    nombre_raw = info.get("hostname", "")
                    nombre_limpio = re.sub(r"\^[0-9]", "", nombre_raw).strip()
                    clients = info.get("clients")
                    max_clients = info.get("sv_maxclients")
                    return {
                        "nombre": nombre_limpio,
                        "clients": clients,
                        "max_clients": max_clients
                    }
    except Exception:
        pass
    return None

def calcular_estado_y_cola(clients, max_clients):
    if clients is None or max_clients is None or max_clients == 0:
        return "⚪ Estado no disponible en este momento"
    ocupacion = clients / max_clients
    if ocupacion < 0.96:
        return f"🟢 **{clients}/{max_clients}** jugadores • Sin cola (entras directo)"
    hora_es = datetime.now(ZoneInfo("Europe/Madrid")).hour
    if 21 <= hora_es or hora_es <= 1:
        cola = "1h 30m - 2h"
    elif 18 <= hora_es < 21:
        cola = "1h aprox"
    else:
        cola = "15m - 30m"
    return f"🔴 **{clients}/{max_clients}** jugadores • **COLA T. APROX: {cola}**"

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
        print(f"Error al sincronizar slash: {e}")
    print(f"Conectado como {bot.user}")

# --- 2. MENÚ DE IPS DESTACADAS (COMANDO DE CHAT: ip) ---
class MenuDestacados(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        destacados = cargar_destacados()
        opciones = []
        for clave, datos in list(destacados.items())[:25]:
            opciones.append(
                discord.SelectOption(
                    label=datos["nombre"][:100],
                    description=f"Sacar connect de {datos['nombre']}"[:100],
                    emoji=datos.get("emoji", "🎮"),
                    value=clave
                )
            )
        super().__init__(placeholder="¿A cuál le damos hoy?", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        await interaction.response.defer()
        destacados = cargar_destacados()
        clave = self.values[0]
        if clave not in destacados:
            await interaction.followup.send("❌ Ese servidor ya no está en destacados.", ephemeral=True)
            return

        srv = destacados[clave]
        info = await consultar_info_servidor(srv.get("cfx_id", ""))
        if info and info["clients"] is not None:
            estado_txt = calcular_estado_y_cola(info["clients"], info["max_clients"])
            linea_estado = f"📊 Estado: {estado_txt}\n\n"
        else:
            linea_estado = ""

        embed_ip = discord.Embed(
            title=f"{srv.get('emoji', '🎮')} {srv['nombre']}",
            description=f"{linea_estado}Toma {self.autor.mention}, pégalo en el **F8**:\n\n`{srv['connect']}`",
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
        self.add_item(
            discord.ui.Button(
                label="Buscar en la web de FiveM",
                emoji="🌐",
                style=discord.ButtonStyle.link,
                url="https://servers.fivem.net"
            )
        )

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except Exception:
            pass

# --- COMANDOS SLASH /ip (SOLO ADMINS PARA GESTIONAR DESTACADOS) ---
grupo_ip = app_commands.Group(name="ip", description="Gestionar servidores destacados de FiveM")

@grupo_ip.command(name="añadir", description="Añade un servidor a destacados pegando su enlace o código de FiveM (Solo Admins)")
@app_commands.describe(
    enlace="Pega el link de FiveM (ej. https://servers.fivem.net/servers/detail/8gdxovsw) o el código",
    nombre="Nombre opcional (si lo dejas vacío, intenta sacarlo solo de FiveM)",
    emoji="Emoji opcional para el menú (por defecto 🎮)"
)
async def ip_anadir(interaction: discord.Interaction, enlace: str, nombre: str = None, emoji: str = "🎮"):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    cfx_id, comando_connect = extraer_codigo_fivem(enlace)

    nombre_final = nombre.strip() if nombre else None
    if not nombre_final and cfx_id:
        info = await consultar_info_servidor(cfx_id)
        if info and info["nombre"]:
            nombre_final = info["nombre"][:60]

    if not nombre_final:
        nombre_final = f"Servidor {cfx_id}" if cfx_id else "Servidor FiveM"

    destacados = cargar_destacados()
    clave = cfx_id if cfx_id else f"srv_{random.randint(1000, 9999)}"

    destacados[clave] = {
        "nombre": nombre_final,
        "emoji": emoji.strip() or "🎮",
        "connect": comando_connect,
        "cfx_id": cfx_id,
        "fijo": False
    }
    guardar_destacados_extra(destacados)

    await interaction.followup.send(
        f"✅ **{nombre_final}** añadido a los servidores destacados de `ip`.\n"
        f"Comando guardado: `{comando_connect}`",
        ephemeral=True
    )

@grupo_ip.command(name="quitar", description="Quita un servidor añadido de los destacados (Solo Admins)")
@app_commands.describe(servidor="Elige el servidor que quieres quitar")
async def ip_quitar(interaction: discord.Interaction, servidor: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
        return

    destacados = cargar_destacados()
    if servidor not in destacados or destacados[servidor].get("fijo", False):
        await interaction.response.send_message("❌ No se puede quitar ese servidor o no existe.", ephemeral=True)
        return

    eliminado = destacados.pop(servidor)
    guardar_destacados_extra(destacados)
    await interaction.response.send_message(
        f"🗑️ **{eliminado['nombre']}** eliminado de los destacados.",
        ephemeral=True
    )

@ip_quitar.autocomplete("servidor")
async def autocomplete_quitar(interaction: discord.Interaction, current: str):
    destacados = cargar_destacados()
    opciones = []
    for clave, datos in destacados.items():
        if datos.get("fijo", False):
            continue
        if current.lower() in datos["nombre"].lower():
            opciones.append(app_commands.Choice(name=datos["nombre"][:100], value=clave))
    return opciones[:25]

bot.tree.add_command(grupo_ip)

# --- 3. MENÚ PARA AVISAR A ROLES EN SU CANAL CORRESPONDIENTE ---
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

# --- 4. CREADOR DE CUEVAS AUTOMÁTICO ---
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
            title="🎮 ROLES DE JUEGOS Y AVISOS",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.\n"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*\n\n"
                "**📌 ¿Cómo funciona lo de `jugar`?**\n"
                "• Escribe **`jugar`** en cualquier chat del servidor.\n"
                "• Tu mensaje se borrará y te saldrá un desplegable para elegir el juego.\n"
                "• Al elegirlo, el bot enviará un aviso directo en el canal de ese juego mencionando a todos los que tengan el rol puesto."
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

    # COMANDO: ip
    elif texto == "ip":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(description=f"Dime {message.author.mention}, ¿a qué servidor vas a entrar?", color=discord.Color.blurple())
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
