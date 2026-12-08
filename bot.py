import os
import re
import json
import unicodedata
import discord
from discord import app_commands
from discord.ext import commands
import asyncio
import random
from datetime import datetime
from zoneinfo import ZoneInfo
import aiohttp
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

# --- CONFIGURACION DEL BOT ---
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

# --- GESTION DE SERVIDORES DESTACADOS ---
DESTACADOS_BASE = [
    {
        "id": "ory",
        "nombre": "Oryzon RP",
        "emoji": "🌟",
        "connect": "connect ovj48byi.filter.evo-shield.com",
        "cfx_id": "ovj48byi",
        "cola_pesada": False
    },
    {
        "id": "check",
        "nombre": "Check point",
        "emoji": "🚩",
        "connect": "connect 8gdxovsw.filter.evo-filter.com",
        "cfx_id": "8gdxovsw",
        "cola_pesada": True
    }
]

def cargar_destacados():
    lista = list(DESTACADOS_BASE)
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extras = json.load(f)
                lista.extend(extras)
        except Exception:
            pass
    return lista

def guardar_extra_destacado(nuevo):
    extras = []
    if os.path.exists(ARCHIVO_DESTACADOS):
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extras = json.load(f)
        except Exception:
            pass
    extras.append(nuevo)
    with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
        json.dump(extras, f, ensure_ascii=False, indent=2)

def eliminar_extra_destacado(srv_id):
    if not os.path.exists(ARCHIVO_DESTACADOS):
        return False
    try:
        with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
            extras = json.load(f)
        filtrados = [x for x in extras if x["id"] != srv_id]
        if len(filtrados) == len(extras):
            return False
        with open(ARCHIVO_DESTACADOS, "w", encoding="utf-8") as f:
            json.dump(filtrados, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

def limpiar_nombre_fivem(texto):
    sin_colores = re.sub(r"\^[0-9]", "", texto or "")
    normalizado = unicodedata.normalize("NFKD", sin_colores)
    sin_tildes = "".join(c for c in normalizado if not unicodedata.combining(c))
    limpio = re.sub(r"\s+", " ", sin_tildes).strip()
    return limpio

def calcular_cola_estimada(jugadores, max_jugadores, es_cola_pesada):
    ahora_es = datetime.now(ZoneInfo("Europe/Madrid"))
    hora = ahora_es.hour
    lleno = jugadores >= (max_jugadores - 2) if max_jugadores > 0 else False

    if not lleno:
        return f"🟢 **{jugadores}/{max_jugadores}** • Sin cola (entras directo)"

    if es_cola_pesada:
        if 21 <= hora or hora < 1:
            return f"🔴 **{jugadores}/{max_jugadores}** • **COLA T. APROX: 1h 30m - 2h**"
        elif 18 <= hora < 21:
            return f"🔴 **{jugadores}/{max_jugadores}** • **COLA T. APROX: 1h**"
        else:
            return f"🔴 **{jugadores}/{max_jugadores}** • **COLA T. APROX: 20m - 40m**"
    else:
        return f"🔴 **{jugadores}/{max_jugadores}** • **COLA T. APROX: 15m - 30m**"

async def consultar_estado_cfx(cfx_id):
    if not cfx_id:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=4)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    return info.get("clients", 0), info.get("sv_maxclients", 0)
    except Exception:
        pass
    return None

# --- API BATTLEMETRICS PARA BUSQUEDA EN VIVO ---
CACHE_BM = {}

async def buscar_servidores_bm(texto_busqueda):
    clave = texto_busqueda.lower().strip()
    if len(clave) < 2:
        return []
    ahora = datetime.now().timestamp()
    if clave in CACHE_BM:
        ts, datos = CACHE_BM[clave]
        if ahora - ts < 60:
            return datos

    url = "https://api.battlemetrics.com/servers"
    params = {
        "filter[game]": "fivem",
        "filter[search]": clave,
        "sort": "-players",
        "page[size]": "20"
    }
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    resultados = []
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=2.5)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for item in data.get("data", []):
                        attr = item.get("attributes", {})
                        nombre_raw = attr.get("name", "Sin nombre")
                        nombre_limpio = limpiar_nombre_fivem(nombre_raw)
                        jugadores = attr.get("players", 0)
                        max_jug = attr.get("maxPlayers", 0)
                        ip = attr.get("ip")
                        puerto = attr.get("port")
                        detalles = attr.get("details", {})
                        cfx_id = detalles.get("cfxId") or detalles.get("joinId")

                        if cfx_id:
                            connect_cmd = f"connect cfx.re/join/{cfx_id}"
                        elif ip and puerto:
                            connect_cmd = f"connect {ip}:{puerto}"
                        else:
                            continue

                        resultados.append({
                            "nombre": nombre_limpio[:65],
                            "jugadores": jugadores,
                            "max": max_jug,
                            "connect": connect_cmd
                        })
                    CACHE_BM[clave] = (ahora, resultados)
    except Exception as e:
        print(f"Error BattleMetrics: {e}")
    return resultados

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

# --- 2. MENU RAPIDO DE DESTACADOS (COMANDO: ip) ---
class MenuDestacados(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        self.lista = cargar_destacados()
        opciones = [
            discord.SelectOption(
                label=srv["nombre"],
                description=f"Conectar a {srv['nombre']}",
                emoji=srv.get("emoji", "🎮"),
                value=srv["id"]
            )
            for srv in self.lista[:25]
        ]
        super().__init__(placeholder="Elige un servidor destacado...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        await interaction.response.defer()
        elegido = next((s for s in self.lista if s["id"] == self.values[0]), None)
        if not elegido:
            return

        estado_txt = ""
        info_vivo = await consultar_estado_cfx(elegido.get("cfx_id"))
        if info_vivo:
            jug, max_j = info_vivo
            cola_str = calcular_cola_estimada(jug, max_j, elegido.get("cola_pesada", False))
            estado_txt = f"📊 Estado: {cola_str}\n\n"

        embed_ip = discord.Embed(
            title=f"{elegido.get('emoji', '🎮')} {elegido['nombre']}",
            description=(
                f"{estado_txt}"
                f"Toma {self.autor.mention}, pégalo en el **F8**:\n\n"
                f"`{elegido['connect']}`"
            ),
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

# --- 3. COMANDO DE BARRA /ip (BUSCADOR EN VIVO + DESTACADOS) ---
class GrupoIP(app_commands.Group):
    def __init__(self):
        super().__init__(name="ip", description="Buscador en vivo de FiveM y servidores destacados")

    @app_commands.command(name="buscar", description="Busca cualquier servidor de FiveM en tiempo real")
    @app_commands.describe(servidor="Escribe el nombre del servidor (ej. Origen, Rolas, Drift...)")
    async def buscar(self, interaction: discord.Interaction, servidor: str):
        if servidor.startswith("INVALIDO_") or not servidor.strip():
            await interaction.response.send_message(
                "❌ No se encontraron servidores con ese nombre. Escribe al menos 2 letras reales del servidor.",
                ephemeral=True
            )
            return

        cmd = servidor if servidor.startswith("connect ") else f"connect {servidor}"
        embed = discord.Embed(
            title="🎮 Servidor encontrado en FiveM",
            description=f"Toma {interaction.user.mention}, aquí tienes el connect para copiar en **F8**:\n\n`{cmd}`",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @buscar.autocomplete("servidor")
    async def buscar_autocomplete(self, interaction: discord.Interaction, current: str):
        texto = current.strip()
        if len(texto) < 2:
            return [
                app_commands.Choice(
                    name="✍️ Escribe al menos 2 letras del servidor...",
                    value="INVALIDO_CORTO"
                )
            ]

        coincidencias = await buscar_servidores_bm(texto)
        if not coincidencias:
            return [
                app_commands.Choice(
                    name=f"❌ Sin resultados para '{texto[:25]}'",
                    value="INVALIDO_VACIO"
                )
            ]

        opciones = []
        for s in coincidencias[:25]:
            lleno = s["jugadores"] >= s["max"] if s["max"] > 0 else False
            icono = "🔴" if lleno else "🟢"
            etiqueta = f"{icono} [{s['jugadores']}/{s['max']}] {s['nombre']}"[:100]
            opciones.append(app_commands.Choice(name=etiqueta, value=s["connect"][:100]))
        return opciones

    @app_commands.command(name="destacar", description="[Admin] Añade un servidor al menú rápido de ip")
    @app_commands.describe(
        nombre="Nombre que saldrá en el menú (ej. Origen RP)",
        ip_o_connect="IP o comando connect (ej. connect cfx.re/join/xxxxx)",
        emoji="Emoji opcional (ej. 🔥)"
    )
    async def destacar(self, interaction: discord.Interaction, nombre: str, ip_o_connect: str, emoji: str = "🎮"):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
            return

        cmd = ip_o_connect.strip()
        if not cmd.startswith("connect "):
            cmd = f"connect {cmd}"

        cfx_match = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", cmd)
        cfx_id = cfx_match.group(1) if cfx_match else None

        nuevo_id = f"custom_{int(datetime.now().timestamp())}"
        guardar_extra_destacado({
            "id": nuevo_id,
            "nombre": nombre[:50],
            "emoji": emoji[:5],
            "connect": cmd,
            "cfx_id": cfx_id,
            "cola_pesada": False
        })
        await interaction.response.send_message(
            f"✅ **{nombre}** añadido a los servidores destacados de `ip`.",
            ephemeral=True
        )

    @app_commands.command(name="quitar_destacado", description="[Admin] Quita un servidor añadido de los destacados")
    @app_commands.describe(servidor="Elige el servidor que quieres quitar")
    async def quitar_destacado(self, interaction: discord.Interaction, servidor: str):
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ Solo los admins pueden tocar los destacados.", ephemeral=True)
            return

        if eliminar_extra_destacado(servidor):
            await interaction.response.send_message("✅ Servidor eliminado de los destacados.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ No se puede quitar un servidor fijo o no existe.", ephemeral=True)

    @quitar_destacado.autocomplete("servidor")
    async def quitar_autocomplete(self, interaction: discord.Interaction, current: str):
        if not os.path.exists(ARCHIVO_DESTACADOS):
            return []
        try:
            with open(ARCHIVO_DESTACADOS, "r", encoding="utf-8") as f:
                extras = json.load(f)
            return [
                app_commands.Choice(name=x["nombre"], value=x["id"])
                for x in extras if current.lower() in x["nombre"].lower()
            ][:25]
        except Exception:
            return []

# --- 4. MENU PARA AVISAR A ROLES EN SU CANAL CORRESPONDIENTE ---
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

# --- 5. CREADOR DE CUEVAS AUTOMATICO ---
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

# --- EVENTO ON_READY ---
@bot.event
async def on_ready():
    bot.add_view(VistaRolesPermanente())
    if not bot.tree.get_command("ip"):
        bot.tree.add_command(GrupoIP())
    try:
        await bot.tree.sync()
    except Exception as e:
        print(f"Error sync tree: {e}")
    print(f"Conectado como {bot.user}")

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
            title="🎮 ROLES DE JUEGOS",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.\n"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*\n\n"
                "**📌 ¿Cómo funciona el aviso para jugar?**\n"
                "• Escribe **`jugar`** en cualquier chat, elige el juego en el menú que te sale y el bot avisará automáticamente en su canal correspondiente mencionando a todos los que tengan ese rol."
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

    # COMANDO: ip (Destacados rapidos)
    elif texto == "ip":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(
            description=f"Dime {message.author.mention}, ¿a cuál de los destacados vas a entrar?\n*(Para buscar cualquier otro servidor usa `/ip buscar`)*",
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
