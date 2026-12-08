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

class CharletaBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        self.add_view(VistaRolesPermanente())
        await self.tree.sync()

bot = CharletaBot()

CANAL_RANGOS_ID = 1476985011650691172
ARCHIVO_DESTACADOS = "destacados.json"

DESTACADOS_BASE = [
    {
        "id": "ory",
        "nombre": "Oryzon RP",
        "emoji": "🌟",
        "comando": "connect ovj48byi.filter.evo-shield.com",
        "cfx_id": "ovj48byi",
        "fijo": True
    },
    {
        "id": "check",
        "nombre": "Check point",
        "emoji": "🚩",
        "comando": "connect 8gdxovsw.filter.evo-filter.com",
        "cfx_id": "8gdxovsw",
        "fijo": True
    }
]

def cargar_destacados():
    lista = list(DESTACADOS_BASE)
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extra = json.load(f)
                if isinstance(extra, list):
                    lista.extend(extra)
        except Exception:
            pass
    return lista

def guardar_destacados_extra(extra_list):
    try:
        with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
            json.dump(extra_list, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error guardando destacados: {e}")

def limpiar_nombre_fivem(texto):
    if not texto:
        return ""
    return re.sub(r'\^[0-9]', '', texto).strip()

def extraer_cfx_id(entrada):
    entrada = entrada.strip()
    m1 = re.search(r'servers\.fivem\.net/servers/detail/([a-zA-Z0-9]+)', entrada)
    if m1:
        return m1.group(1).lower()
    m2 = re.search(r'cfx\.re/join/([a-zA-Z0-9]+)', entrada)
    if m2:
        return m2.group(1).lower()
    m3 = re.match(r'^(?:connect\s+)?([a-zA-Z0-9]{5,8})$', entrada, re.IGNORECASE)
    if m3:
        return m3.group(1).lower()
    return None

async def obtener_info_servidor_fivem(cfx_id):
    if not cfx_id:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json"
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=4)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    nombre_limpio = limpiar_nombre_fivem(info.get("hostname", ""))
                    endpoints = info.get("connectEndPoints", [])
                    endpoint_principal = ""
                    if isinstance(endpoints, list) and len(endpoints) > 0:
                        ep = str(endpoints[0]).strip()
                        ep = re.sub(r'^https?://', '', ep).rstrip('/')
                        endpoint_principal = ep
                    return {
                        "nombre": nombre_limpio,
                        "clients": info.get("clients", 0),
                        "max": info.get("sv_maxclients", 0),
                        "endpoint": endpoint_principal
                    }
    except Exception:
        pass
    return None

def calcular_texto_cola(clients, max_clients, es_checkpoint=False):
    if max_clients <= 0:
        return ""
    porcentaje = clients / max_clients
    ahora_es = datetime.now(ZoneInfo("Europe/Madrid"))
    hora = ahora_es.hour

    if clients < max_clients and porcentaje < 0.96:
        return f"🟢 **{clients}/{max_clients}** jugadores • Sin cola"

    if es_checkpoint:
        if hora >= 21 or hora <= 1:
            cola = "1h 30m - 2h"
        elif 17 <= hora < 21:
            cola = "1h"
        else:
            cola = "20m - 40m"
    else:
        if hora >= 21 or hora <= 1:
            cola = "30m - 1h"
        else:
            cola = "10m - 20m"

    return f"🔴 **{clients}/{max_clients}** jugadores • **COLA T. APROX: {cola}**"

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

class MenuDestacadosIP(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        self.destacados = cargar_destacados()
        opciones = []
        for srv in self.destacados[:25]:
            em = srv.get("emoji", "🎮")
            try:
                opciones.append(discord.SelectOption(
                    label=srv["nombre"][:100],
                    description=f"Conectar a {srv['nombre']}"[:100],
                    emoji=em,
                    value=srv["id"]
                ))
            except Exception:
                opciones.append(discord.SelectOption(
                    label=srv["nombre"][:100],
                    description=f"Conectar a {srv['nombre']}"[:100],
                    emoji="🎮",
                    value=srv["id"]
                ))
        super().__init__(placeholder="Elige un servidor destacado...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        elegido_id = self.values[0]
        srv = next((s for s in self.destacados if s["id"] == elegido_id), None)
        if not srv:
            await interaction.response.send_message("❌ No encontré ese servidor.", ephemeral=True)
            return

        await interaction.response.defer()

        info_vivo = await obtener_info_servidor_fivem(srv.get("cfx_id"))
        linea_estado = ""
        if info_vivo and info_vivo.get("max", 0) > 0:
            es_cp = (srv["id"] == "check")
            txt_cola = calcular_texto_cola(info_vivo["clients"], info_vivo["max"], es_checkpoint=es_cp)
            if txt_cola:
                linea_estado = f"📊 Estado: {txt_cola}\n\n"

        embed_ip = discord.Embed(
            title=f"🎮 {srv['nombre']}",
            description=f"{linea_estado}Toma {self.autor.mention}, pégalo en el **F8**:\n\n`{srv['comando']}`",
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
        super().__init__(timeout=30)
        self.add_item(MenuDestacadosIP(autor))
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

ip_group = app_commands.Group(name="ip", description="Gestionar servidores destacados de FiveM")

@ip_group.command(name="añadir", description="Añade un servidor nuevo a los destacados de ip (Solo Admins)")
@app_commands.describe(
    enlace="Pega el link de FiveM (ej. https://servers.fivem.net/servers/detail/krkbr6) o su código",
    nombre="Nombre del servidor (opcional si el bot lo detecta solo)",
    emoji="Emoji normal de teclado para el menú (ej. 🔥, 🚓, 🏎️)"
)
async def ip_anadir(interaction: discord.Interaction, enlace: str, nombre: str = None, emoji: str = "🎮"):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden añadir servidores destacados.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)

    cfx_id = extraer_cfx_id(enlace)
    info_api = await obtener_info_servidor_fivem(cfx_id) if cfx_id else None

    if cfx_id:
        if info_api and info_api.get("endpoint"):
            comando_final = f"connect {info_api['endpoint']}"
        else:
            comando_final = f"connect {cfx_id}"
    else:
        limpio = enlace.strip()
        if not limpio.lower().startswith("connect "):
            comando_final = f"connect {limpio}"
        else:
            comando_final = limpio

    nombre_final = nombre.strip() if nombre else ""
    if not nombre_final:
        if info_api and info_api.get("nombre"):
            nombre_final = info_api["nombre"][:45]
        elif cfx_id:
            nombre_final = f"Servidor {cfx_id.upper()}"
        else:
            nombre_final = "Servidor FiveM"

    emoji_limpio = emoji.strip() if emoji and not emoji.strip().startswith(":") else "🎮"

    actuales = cargar_destacados()
    extras = [s for s in actuales if not s.get("fijo")]

    nuevo_id = f"custom_{cfx_id or random.randint(1000, 9999)}"
    extras = [s for s in extras if s["id"] != nuevo_id]

    extras.append({
        "id": nuevo_id,
        "nombre": nombre_final,
        "emoji": emoji_limpio,
        "comando": comando_final,
        "cfx_id": cfx_id or "",
        "fijo": False
    })

    guardar_destacados_extra(extras)
    await interaction.followup.send(
        f"✅ **{nombre_final}** añadido a los servidores destacados de `ip`.\nComando guardado: `{comando_final}`",
        ephemeral=True
    )

@ip_group.command(name="quitar", description="Quita un servidor añadido de los destacados de ip (Solo Admins)")
@app_commands.describe(servidor="Elige el servidor que quieres quitar")
async def ip_quitar(interaction: discord.Interaction, servidor: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Solo los admins pueden quitar servidores destacados.", ephemeral=True)
        return

    actuales = cargar_destacados()
    extras = [s for s in actuales if not s.get("fijo")]

    encontrado = next((s for s in extras if s["id"] == servidor), None)
    if not encontrado:
        await interaction.response.send_message("❌ Ese servidor no se puede borrar o no existe.", ephemeral=True)
        return

    nuevos_extras = [s for s in extras if s["id"] != servidor]
    guardar_destacados_extra(nuevos_extras)
    await interaction.response.send_message(f"🗑️ **{encontrado['nombre']}** eliminado de los destacados.", ephemeral=True)

@ip_quitar.autocomplete("servidor")
async def quitar_autocomplete(interaction: discord.Interaction, current: str):
    actuales = cargar_destacados()
    extras = [s for s in actuales if not s.get("fijo")]
    return [
        app_commands.Choice(name=s["nombre"][:100], value=s["id"])
        for s in extras
        if current.lower() in s["nombre"].lower()
    ][:25]

bot.tree.add_command(ip_group)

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
            title="🎮 ROLES DE JUEGOS Y AVISOS",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.\n"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*\n\n"
                "**📌 ¿Cómo funciona el comando `jugar`?**\n"
                "• Escribe **`jugar`** en cualquier chat, elige el juego en el menú y el bot avisará automáticamente en su canal mencionando a todos los que tengan ese rol para entrar a llamada."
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
            description=f"Dime {message.author.mention}, ¿a qué servidor vas a entrar?\n*(Si buscas otro nuevo, dale al botón de abajo)*",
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
