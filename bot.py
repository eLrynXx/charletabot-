import os
import re
import asyncio
import random
from datetime import datetime
from zoneinfo import ZoneInfo
from threading import Thread

import aiohttp
import discord
from discord.ext import commands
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

SERVIDORES_RAPIDOS = {
    "ory": {
        "nombre": "Oryzon RP",
        "cfx": "ovj48byi",
        "connect": "connect ovj48byi.filter.evo-shield.com",
        "tiene_cola_alta": False,
    },
    "check": {
        "nombre": "Check point",
        "cfx": "8gdxovsw",
        "connect": "connect 8gdxovsw.filter.evo-filter.com",
        "tiene_cola_alta": True,
    },
}

# --- UTILIDADES DE FIVEM ---
def limpiar_nombre_fivem(texto: str) -> str:
    limpio = re.sub(r"\^[0-9a-zA-Z]", "", texto or "")
    limpio = re.sub(r"\s+", " ", limpio).strip()
    return limpio or "Servidor sin nombre"

def estimar_cola(jugadores: int, max_jugadores: int, es_checkpoint: bool) -> str:
    if max_jugadores <= 0:
        return "Sin datos en vivo"
    ratio = jugadores / max_jugadores
    if ratio < 0.96:
        return f"🟢 **{jugadores}/{max_jugadores}** • Sin cola (entras directo)"

    hora_es = datetime.now(ZoneInfo("Europe/Madrid")).hour
    if es_checkpoint:
        if 21 <= hora_es or hora_es <= 1:
            cola = "1h 30m - 2h"
        elif 17 <= hora_es < 21:
            cola = "1h - 1h 30m"
        else:
            cola = "20m - 45m"
    else:
        if 21 <= hora_es or hora_es <= 1:
            cola = "20m - 40m"
        else:
            cola = "5m - 15m"

    return f"🔴 **{jugadores}/{max_jugadores}** • **COLA T. APROX: {cola}**"

async def consultar_servidor_cfx(cfx_id: str):
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    return info.get("clients", 0), info.get("sv_maxclients", 0)
    except Exception:
        pass
    return None, None

async def buscar_servidores_fivem(termino: str):
    url = "https://servers-frontend.fivem.net/api/servers/streamRedir/"
    headers = {"User-Agent": "Mozilla/5.0"}
    termino_low = termino.lower().strip()
    resultados = []
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
                if resp.status != 200:
                    return []
                raw = await resp.read()
                texto = raw.decode("utf-8", errors="ignore")
                partes = texto.split("\x00\x00\x00")
                for bloque in partes:
                    if termino_low not in bloque.lower():
                        continue
                    m_id = re.search(r"([a-z0-9]{6,8})\x12", bloque)
                    if not m_id:
                        continue
                    cfx_id = m_id.group(1)
                    m_host = re.search(r"sv_projectName\x00([^\x00\x01-\x1f]{3,100})", bloque)
                    if not m_host:
                        m_host = re.search(r"hostname\x00([^\x00\x01-\x1f]{3,100})", bloque)
                    nombre = limpiar_nombre_fivem(m_host.group(1)) if m_host else f"Servidor {cfx_id}"
                    if termino_low not in nombre.lower():
                        continue
                    m_locale = re.search(r"locale\x00([a-zA-Z]{2}[-_][a-zA-Z]{2})", bloque)
                    locale = m_locale.group(1).lower() if m_locale else ""
                    m_clients = re.search(r'"clients"\s*:\s*(\d+)', bloque)
                    m_max = re.search(r'"sv_maxclients"\s*:\s*(\d+)', bloque)
                    jugadores = int(m_clients.group(1)) if m_clients else 0
                    max_jug = int(m_max.group(1)) if m_max else 0
                    resultados.append({
                        "id": cfx_id,
                        "nombre": nombre[:80],
                        "jugadores": jugadores,
                        "max": max_jug,
                        "locale": locale,
                    })
    except Exception:
        return []

    unicos = {}
    for r in resultados:
        if r["id"] not in unicos or r["jugadores"] > unicos[r["id"]]["jugadores"]:
            unicos[r["id"]] = r

    lista = list(unicos.values())
    lista.sort(key=lambda x: x["jugadores"], reverse=True)
    return lista

# --- 1. BOTONES PERMANENTES DE ROLES (#RANGOS) ---
class BotonRol(discord.ui.Button):
    def __init__(self, clave, datos):
        super().__init__(
            label=datos["nombre"],
            emoji=datos["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_{clave}",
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
    print(f"Conectado como {bot.user}")

# --- 2. SISTEMA DE IP + BUSCADOR FIVEM ---
class ModalBuscarFiveM(discord.ui.Modal, title="Buscador de FiveM"):
    busqueda = discord.ui.TextInput(
        label="Nombre del servidor",
        placeholder="Escribe el nombre (ej. Rolas, Drift, Carreras...)",
        min_length=2,
        max_length=40,
    )

    def __init__(self, autor, mensaje_origen):
        super().__init__()
        self.autor = autor
        self.mensaje_origen = mensaje_origen

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        termino = self.busqueda.value.strip()
        servidores = await buscar_servidores_fivem(termino)

        if not servidores:
            embed_vacio = discord.Embed(
                title="🔍 Sin resultados",
                description=f"No me sale ningún servidor con **{termino}**, prueba con otra palabra.",
                color=discord.Color.red(),
            )
            await self.mensaje_origen.edit(content=self.autor.mention, embed=embed_vacio, view=None)
            await asyncio.sleep(10)
            try:
                await self.mensaje_origen.delete()
            except Exception:
                pass
            return

        vista_resultados = VistaResultadosFiveM(self.autor, termino, servidores, self.mensaje_origen)
        embed_res = vista_resultados.construir_embed()
        await self.mensaje_origen.edit(content=self.autor.mention, embed=embed_res, view=vista_resultados)

class SelectResultadosFiveM(discord.ui.Select):
    def __init__(self, vista_padre):
        self.vista_padre = vista_padre
        filtrados = vista_padre.obtener_filtrados()
        inicio = vista_padre.pagina * 5
        chunk = filtrados[inicio:inicio + 5]

        opciones = []
        for srv in chunk:
            lleno = srv["max"] > 0 and srv["jugadores"] >= srv["max"]
            emoji_estado = "🔴" if lleno else "🟢"
            desc = f"{srv['jugadores']}/{srv['max']} jugadores • ID: {srv['id']}"
            opciones.append(
                discord.SelectOption(
                    label=srv["nombre"][:95],
                    description=desc[:95],
                    emoji=emoji_estado,
                    value=srv["id"],
                )
            )

        if not opciones:
            opciones.append(
                discord.SelectOption(
                    label="Sin servidores con este filtro",
                    description="Cambia el filtro de país abajo",
                    emoji="⚠️",
                    value="none",
                )
            )

        super().__init__(placeholder="Elige un servidor de la lista...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.vista_padre.autor:
            await interaction.response.send_message("Este buscador no es tuyo, pon `ip` en el chat.", ephemeral=True)
            return

        cfx_id = self.values[0]
        if cfx_id == "none":
            await interaction.response.defer()
            return

        srv = next((s for s in self.vista_padre.todos if s["id"] == cfx_id), None)
        nombre = srv["nombre"] if srv else f"Servidor {cfx_id}"
        lleno = srv and srv["max"] > 0 and srv["jugadores"] >= srv["max"]
        emoji_estado = "🔴" if lleno else "🟢"
        info_jug = f"{emoji_estado} **{srv['jugadores']}/{srv['max']}** jugadores" if srv else ""

        embed_final = discord.Embed(
            title=f"🎮 {nombre}",
            description=f"{info_jug}\n\nToma {self.vista_padre.autor.mention}, pégalo en el **F8**:\n\n`connect {cfx_id}`",
            color=discord.Color.green(),
        )
        embed_final.set_footer(text="Se borra en 15s para no ensuciar.")
        await interaction.response.edit_message(content=self.vista_padre.autor.mention, embed=embed_final, view=None)

        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except Exception:
            pass

class VistaResultadosFiveM(discord.ui.View):
    FILTROS = [
        ("todos", "🌍 Todos"),
        ("es", "🇪🇸 España"),
        ("us", "🇺🇸 EEUU"),
        ("latam", "🌎 Latam"),
    ]

    def __init__(self, autor, termino, todos, mensaje_origen):
        super().__init__(timeout=60)
        self.autor = autor
        self.termino = termino
        self.todos = todos
        self.mensaje_origen = mensaje_origen
        self.pagina = 0
        self.idx_filtro = 0
        self.actualizar_componentes()

    def obtener_filtrados(self):
        clave = self.FILTROS[self.idx_filtro][0]
        if clave == "todos":
            return self.todos
        if clave == "es":
            return [s for s in self.todos if "es-es" in s["locale"] or s["locale"].endswith("-es")]
        if clave == "us":
            return [s for s in self.todos if "en-us" in s["locale"] or s["locale"].endswith("-us")]
        if clave == "latam":
            paises = ("-mx", "-ar", "-co", "-cl", "-pe", "-ve", "-uy", "-ec", "-do")
            return [s for s in self.todos if any(p in s["locale"] for p in paises)]
        return self.todos

    def construir_embed(self):
        filtrados = self.obtener_filtrados()
        total_pags = max(1, (len(filtrados) + 4) // 5)
        nombre_filtro = self.FILTROS[self.idx_filtro][1]
        embed = discord.Embed(
            title=f"🔍 Resultados para '{self.termino}'",
            description=(
                f"Encontrados: **{len(filtrados)}** servidores • Filtro: **{nombre_filtro}**\n"
                f"Página **{self.pagina + 1}/{total_pags}** (ordenados de más a menos jugadores)"
            ),
            color=discord.Color.blurple(),
        )
        return embed

    def actualizar_componentes(self):
        self.clear_items()
        self.add_item(SelectResultadosFiveM(self))

        filtrados = self.obtener_filtrados()
        total_pags = max(1, (len(filtrados) + 4) // 5)

        btn_ant = discord.ui.Button(label="⬅️ Anterior", style=discord.ButtonStyle.secondary, disabled=(self.pagina <= 0))
        btn_sig = discord.ui.Button(label="Siguiente ➡️", style=discord.ButtonStyle.secondary, disabled=(self.pagina >= total_pags - 1))
        btn_pais = discord.ui.Button(label=f"País: {self.FILTROS[self.idx_filtro][1]}", style=discord.ButtonStyle.primary)

        async def cb_ant(interaction: discord.Interaction):
            if interaction.user != self.autor:
                await interaction.response.send_message("Este menú no es tuyo.", ephemeral=True)
                return
            self.pagina -= 1
            self.actualizar_componentes()
            await interaction.response.edit_message(embed=self.construir_embed(), view=self)

        async def cb_sig(interaction: discord.Interaction):
            if interaction.user != self.autor:
                await interaction.response.send_message("Este menú no es tuyo.", ephemeral=True)
                return
            self.pagina += 1
            self.actualizar_componentes()
            await interaction.response.edit_message(embed=self.construir_embed(), view=self)

        async def cb_pais(interaction: discord.Interaction):
            if interaction.user != self.autor:
                await interaction.response.send_message("Este menú no es tuyo.", ephemeral=True)
                return
            self.idx_filtro = (self.idx_filtro + 1) % len(self.FILTROS)
            self.pagina = 0
            self.actualizar_componentes()
            await interaction.response.edit_message(embed=self.construir_embed(), view=self)

        btn_ant.callback = cb_ant
        btn_sig.callback = cb_sig
        btn_pais.callback = cb_pais

        self.add_item(btn_ant)
        self.add_item(btn_sig)
        self.add_item(btn_pais)

    async def on_timeout(self):
        try:
            await self.mensaje_origen.delete()
        except Exception:
            pass

class MenuServidoresRapidos(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        opciones = [
            discord.SelectOption(label="Oryzon RP", description="Acceso rápido • Oryzon RP", emoji="🌟", value="ory"),
            discord.SelectOption(label="Check point", description="Acceso rápido • Check point (ver cola)", emoji="🚩", value="check"),
        ]
        super().__init__(placeholder="Accesos rápidos...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        await interaction.response.defer()
        srv = SERVIDORES_RAPIDOS[self.values[0]]
        jugadores, max_jug = await consultar_servidor_cfx(srv["cfx"])

        linea_estado = ""
        if jugadores is not None and max_jug:
            estado_txt = estimar_cola(jugadores, max_jug, srv["tiene_cola_alta"])
            linea_estado = f"📊 Estado: {estado_txt}\n\n"

        embed_ip = discord.Embed(
            title=f"🎮 {srv['nombre']}",
            description=f"{linea_estado}Toma {self.autor.mention}, pégalo en el **F8**:\n\n`{srv['connect']}`",
            color=discord.Color.green(),
        )
        embed_ip.set_footer(text="Se borra en 15s para no ensuciar.")
        await interaction.message.edit(content=self.autor.mention, embed=embed_ip, view=None)

        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except Exception:
            pass

class VistaIPInicio(discord.ui.View):
    def __init__(self, autor):
        super().__init__(timeout=30)
        self.autor = autor
        self.mensaje = None
        self.add_item(MenuServidoresRapidos(autor))

        btn_buscar = discord.ui.Button(label="🔍 Buscar en FiveM", style=discord.ButtonStyle.success)

        async def cb_buscar(interaction: discord.Interaction):
            if interaction.user != self.autor:
                await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat.", ephemeral=True)
                return
            await interaction.response.send_modal(ModalBuscarFiveM(self.autor, interaction.message))

        btn_buscar.callback = cb_buscar
        self.add_item(btn_buscar)

    async def on_timeout(self):
        try:
            if self.mensaje:
                await self.mensaje.delete()
        except Exception:
            pass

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
            f"Venga {mencion_rol}, {self.autor.mention} está esperando gente. No os hagáis los locos.",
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
        self.mensaje = None
        self.add_item(MenuJuegos(autor))

    async def on_timeout(self):
        try:
            if self.mensaje:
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
            category=categoria,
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

    # COMANDO ADMIN: !panelroles (Solo roles y cómo usar jugar)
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
                "**📌 ¿Cómo funciona?**\n"
                "• Dale a los botones de tus juegos favoritos para recibir aviso cuando alguien quiera jugar.\n"
                "• Escribe **`jugar`** en cualquier chat, elige el juego en el menú y el bot avisará automáticamente en su canal a todos los que tengan ese rol."
            ),
            color=discord.Color.purple(),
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
        embed = discord.Embed(
            title="🖥️ Conexión a FiveM",
            description=f"Dime {message.author.mention}, elige un acceso rápido o busca cualquier servidor:",
            color=discord.Color.blurple(),
        )
        vista = VistaIPInicio(message.author)
        msg = await message.channel.send(content=message.author.mention, embed=embed, view=vista)
        vista.mensaje = msg

    # COMANDO: jugar
    elif texto == "jugar":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(
            description=f"{message.author.mention}, elige el juego para pegar el toque a la gente:",
            color=discord.Color.orange(),
        )
        vista = VistaJuegos(message.author)
        msg = await message.channel.send(content=message.author.mention, embed=embed, view=vista)
        vista.mensaje = msg

keep_alive()
bot.run(os.environ['TOKEN'])
