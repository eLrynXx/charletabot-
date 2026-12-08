import os
import discord
from discord.ext import commands
import asyncio
import random
import re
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

# --- FUNCIONES DE API FIVEM Y COLA ---
def limpiar_nombre_fivem(nombre):
    return re.sub(r'\^[0-9]', '', nombre).strip()

async def obtener_estado_servidor(codigo_cfx):
    url = f"https://servers-frontend.fivem.net/api/servers/single/{codigo_cfx}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=8) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    jugadores = info.get("clients", 0)
                    max_jugadores = info.get("sv_maxclients", 0)
                    return jugadores, max_jugadores
    except Exception:
        pass
    return None, None

def calcular_cola_aprox(jugadores, max_jugadores):
    if jugadores is None or max_jugadores is None or max_jugadores == 0:
        return "⚪ Estado no disponible ahora mismo"

    porcentaje = jugadores / max_jugadores
    hora_es = datetime.now(ZoneInfo("Europe/Madrid")).hour

    if porcentaje < 0.96:
        return f"🟢 **{jugadores}/{max_jugadores}** • Sin cola (entras directo)"
    else:
        if 21 <= hora_es or hora_es < 2:
            cola = "1h 30m - 2h"
        elif 17 <= hora_es < 21:
            cola = "45m - 1h"
        else:
            cola = "15m - 30m"
        return f"🔴 **{jugadores}/{max_jugadores}** • **COLA T. APROX: {cola}**"

async def buscar_servidores_fivem(termino):
    url = "https://servers-frontend.fivem.net/api/servers/streamRedir/"
    headers = {"User-Agent": "Mozilla/5.0"}
    resultados = []
    termino_low = termino.lower()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=12) as resp:
                if resp.status == 200:
                    raw = await resp.read()
                    texto = raw.decode("latin-1", errors="ignore")
                    bloques = texto.split("\x00\x00\x00")
                    for b in bloques:
                        if termino_low in b.lower():
                            m_id = re.search(r'([a-z0-9]{6})', b)
                            m_host = re.search(r'"hostname":"([^"]+)"', b)
                            m_cli = re.search(r'"clients":(\d+)', b)
                            m_max = re.search(r'"sv_maxclients":(\d+)', b)
                            m_loc = re.search(r'"locale":"([^"]+)"', b)
                            if m_id and m_host:
                                nombre_limpio = limpiar_nombre_fivem(m_host.group(1))
                                if termino_low in nombre_limpio.lower():
                                    cli = int(m_cli.group(1)) if m_cli else 0
                                    mx = int(m_max.group(1)) if m_max else 0
                                    loc = m_loc.group(1).lower() if m_loc else ""
                                    resultados.append({
                                        "id": m_id.group(1),
                                        "nombre": nombre_limpio[:85],
                                        "clients": cli,
                                        "max": mx,
                                        "locale": loc
                                    })
    except Exception:
        pass

    unicos = {r["id"]: r for r in resultados}.values()
    return sorted(unicos, key=lambda x: x["clients"], reverse=True)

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
    print(f"Conectado como {bot.user}")

# --- 2. BUSCADOR Y ACCESOS RÁPIDOS DE FIVEM ---
class ModalBuscarFiveM(discord.ui.Modal, title="Buscador de FiveM"):
    busqueda = discord.ui.TextInput(
        label="Nombre del servidor",
        placeholder="Escribe el nombre (ej. Rolas, Drift, Carreras...)",
        min_length=2,
        max_length=40
    )

    def __init__(self, autor, mensaje_origen):
        super().__init__()
        self.autor = autor
        self.mensaje_origen = mensaje_origen

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        termino = self.busqueda.value.strip()
        resultados = await buscar_servidores_fivem(termino)

        if not resultados:
            embed_vacio = discord.Embed(
                description=f"❌ No me sale ningún servidor con **{termino}**, prueba con otra palabra.",
                color=discord.Color.red()
            )
            await self.mensaje_origen.edit(embed=embed_vacio, view=None)
            await asyncio.sleep(8)
            try:
                await self.mensaje_origen.delete()
            except Exception:
                pass
            return

        vista_res = VistaResultadosFiveM(self.autor, termino, resultados)
        vista_res.mensaje = self.mensaje_origen
        await self.mensaje_origen.edit(embed=vista_res.crear_embed(), view=vista_res)

class SelectResultadosFiveM(discord.ui.Select):
    def __init__(self, vista_padre, items_pagina):
        self.vista_padre = vista_padre
        opciones = []
        for srv in items_pagina:
            lleno = srv["max"] > 0 and srv["clients"] >= srv["max"]
            icono = "🔴" if lleno else "🟢"
            opciones.append(
                discord.SelectOption(
                    label=srv["nombre"][:95],
                    description=f"{icono} {srv['clients']}/{srv['max']} jugadores",
                    value=srv["id"]
                )
            )
        super().__init__(placeholder="Elige el servidor para sacar el connect...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.vista_padre.autor:
            await interaction.response.send_message("Este buscador no es tuyo, pon `ip` para abrir el tuyo.", ephemeral=True)
            return

        codigo = self.values[0]
        srv = next((s for s in self.vista_padre.filtrados if s["id"] == codigo), None)
        nombre = srv["nombre"] if srv else codigo
        jug, mx = await obtener_estado_servidor(codigo)
        estado_txt = calcular_cola_aprox(jug, mx)

        embed_final = discord.Embed(
            title=f"🎮 {nombre}",
            description=f"📊 Estado: {estado_txt}\n\nToma {self.vista_padre.autor.mention}, pégalo en el **F8**:\n\n`connect {codigo}`",
            color=discord.Color.green()
        )
        embed_final.set_footer(text="Se borra en 15s para no ensuciar.")
        await interaction.response.edit_message(content=self.vista_padre.autor.mention, embed=embed_final, view=None)

        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except Exception:
            pass

class VistaResultadosFiveM(discord.ui.View):
    def __init__(self, autor, termino, todos):
        super().__init__(timeout=45)
        self.autor = autor
        self.termino = termino
        self.todos = todos
        self.filtros = ["Todos", "España", "EEUU", "Latinoamérica"]
        self.idx_filtro = 0
        self.pagina = 0
        self.por_pagina = 5
        self.filtrados = []
        self.actualizar_componentes()

    def aplicar_filtro(self):
        f = self.filtros[self.idx_filtro]
        if f == "Todos":
            self.filtrados = self.todos
        elif f == "España":
            self.filtrados = [s for s in self.todos if "es" in s["locale"]]
        elif f == "EEUU":
            self.filtrados = [s for s in self.todos if "en-us" in s["locale"] or "us" in s["locale"]]
        elif f == "Latinoamérica":
            paises_lat = ("es-mx", "es-ar", "es-co", "es-cl", "es-pe", "es-ve", "es-419")
            self.filtrados = [s for s in self.todos if any(p in s["locale"] for p in paises_lat)]

    def crear_embed(self):
        total = len(self.filtrados)
        max_pag = max(1, (total - 1) // self.por_pagina + 1)
        f_actual = self.filtros[self.idx_filtro]
        return discord.Embed(
            title=f"🔍 Resultados para: {self.termino}",
            description=f"Filtro: **{f_actual}** • Encontrados: **{total}** (Página {self.pagina + 1}/{max_pag})",
            color=discord.Color.blurple()
        )

    def actualizar_componentes(self):
        self.clear_items()
        self.aplicar_filtro()
        inicio = self.pagina * self.por_pagina
        items_pagina = self.filtrados[inicio:inicio + self.por_pagina]

        if items_pagina:
            self.add_item(SelectResultadosFiveM(self, items_pagina))

        btn_prev = discord.ui.Button(label="⬅️ Anterior", style=discord.ButtonStyle.secondary, disabled=(self.pagina == 0))
        btn_prev.callback = self.ir_anterior
        self.add_item(btn_prev)

        btn_pais = discord.ui.Button(label=f"🌍 País: {self.filtros[self.idx_filtro]}", style=discord.ButtonStyle.primary)
        btn_pais.callback = self.cambiar_pais
        self.add_item(btn_pais)

        hay_mas = (inicio + self.por_pagina) < len(self.filtrados)
        btn_next = discord.ui.Button(label="Siguiente ➡️", style=discord.ButtonStyle.secondary, disabled=(not hay_mas))
        btn_next.callback = self.ir_siguiente
        self.add_item(btn_next)

    async def ir_anterior(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo.", ephemeral=True)
            return
        self.pagina = max(0, self.pagina - 1)
        self.actualizar_componentes()
        await interaction.response.edit_message(embed=self.crear_embed(), view=self)

    async def ir_siguiente(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo.", ephemeral=True)
            return
        self.pagina += 1
        self.actualizar_componentes()
        await interaction.response.edit_message(embed=self.crear_embed(), view=self)

    async def cambiar_pais(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo.", ephemeral=True)
            return
        self.idx_filtro = (self.idx_filtro + 1) % len(self.filtros)
        self.pagina = 0
        self.actualizar_componentes()
        await interaction.response.edit_message(embed=self.crear_embed(), view=self)

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except Exception:
            pass

class MenuServidores(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        opciones = [
            discord.SelectOption(label="Oryzon RP", description="Acceso rápido • Oryzon RP", emoji="🌟", value="ory"),
            discord.SelectOption(label="Check point", description="Acceso rápido • Check point", emoji="🚩", value="check")
        ]
        super().__init__(placeholder="Accesos rápidos...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        await interaction.response.defer()
        if self.values[0] == "ory":
            nombre = "Oryzon RP"
            codigo = "ovj48byi"
            comando = "`connect ovj48byi.filter.evo-shield.com`"
        else:
            nombre = "Check point"
            codigo = "8gdxovsw"
            comando = "`connect 8gdxovsw.filter.evo-filter.com`"

        jug, mx = await obtener_estado_servidor(codigo)
        estado_txt = calcular_cola_aprox(jug, mx)

        embed_ip = discord.Embed(
            title=f"🎮 {nombre}",
            description=f"📊 Estado: {estado_txt}\n\nToma {self.autor.mention}, pégalo en el **F8**:\n\n{comando}",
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
        self.autor = autor
        self.add_item(MenuServidores(autor))

        btn_buscar = discord.ui.Button(label="🔍 Buscar en FiveM", style=discord.ButtonStyle.success)
        btn_buscar.callback = self.abrir_buscador
        self.add_item(btn_buscar)

    async def abrir_buscador(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Pon `ip` en el chat para abrir tu buscador.", ephemeral=True)
            return
        await interaction.response.send_modal(ModalBuscarFiveM(self.autor, interaction.message))

    async def on_timeout(self):
        try:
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
            title="🎮 ROLES DE JUEGOS Y GUÍA",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.
"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*

"
                "**📌 ¿Cómo funciona?**
"
                "• **Ponerte roles:** Toca los botones de abajo según los juegos que tengas.
"
                "• **`jugar`:** Escríbelo en cualquier chat, elige el juego en el menú y el bot avisará directamente en su canal mencionando a los que tengan ese rol."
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
        embed = discord.Embed(description=f"Dime {message.author.mention}, elige acceso rápido o busca un servidor:", color=discord.Color.blurple())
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
