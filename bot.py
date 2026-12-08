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
def limpiar_nombre_fivem(texto):
    if not texto:
        return "Servidor sin nombre"
    limpio = re.sub(r'\^[0-9a-zA-Z]', '', texto)
    return limpio.strip()[:80]

async def obtener_estado_servidor(cfx_id):
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=6) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    info = data.get("Data", {})
                    actuales = info.get("clients", 0)
                    maximos = info.get("sv_maxclients", 0)
                    return actuales, maximos
    except Exception:
        pass
    return None, None

def calcular_texto_estado(actuales, maximos, es_checkpoint=False):
    if actuales is None or not maximos:
        return "⚪ Estado en vivo no disponible ahora mismo"

    hora_es = datetime.now(ZoneInfo("Europe/Madrid")).hour
    lleno = actuales >= (maximos - 1)

    if not lleno:
        return f"🟢 **{actuales}/{maximos}** jugadores • Sin cola (entras directo)"

    if es_checkpoint:
        if 20 <= hora_es or hora_es <= 1:
            return f"🔴 **{actuales}/{maximos}** • **COLA T. APROX: 1h 30m - 2h**"
        elif 16 <= hora_es < 20:
            return f"🔴 **{actuales}/{maximos}** • **COLA T. APROX: 1h**"
        else:
            return f"🔴 **{actuales}/{maximos}** • **COLA T. APROX: 20m - 40m**"
    else:
        if 20 <= hora_es or hora_es <= 1:
            return f"🔴 **{actuales}/{maximos}** • **COLA T. APROX: 15m - 30m**"
        return f"🔴 **{actuales}/{maximos}** • Servidor lleno (cola corta)"

async def buscar_servidores_fivem(consulta):
    url = "https://servers-frontend.fivem.net/api/servers/streamRedir/"
    headers = {"User-Agent": "Mozilla/5.0"}
    resultados = []
    consulta_lower = consulta.lower().strip()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=10) as resp:
                if resp.status != 200:
                    return []
                raw_bytes = await resp.read()
                texto = raw_bytes.decode("utf-8", errors="ignore")
                # Extraer bloques básicos mediante coincidencia en stream de FiveM
                # Alternativa oficial JSON de búsqueda directa:
    except Exception:
        pass

    # Consulta directa a la API de búsqueda de Cfx.re
    search_url = f"https://servers-frontend.fivem.net/api/servers/search?q={consulta_lower}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(search_url, headers=headers, timeout=8) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for item in data:
                        sv_data = item.get("Data", {})
                        nombre_limpio = limpiar_nombre_fivem(sv_data.get("hostname", ""))
                        if consulta_lower in nombre_limpio.lower():
                            vars_sv = sv_data.get("vars", {})
                            locale = str(vars_sv.get("locale", "")).lower()
                            resultados.append({
                                "id": item.get("EndPoint", ""),
                                "nombre": nombre_limpio,
                                "actuales": sv_data.get("clients", 0),
                                "maximos": sv_data.get("sv_maxclients", 0),
                                "locale": locale
                            })
    except Exception:
        pass

    resultados.sort(key=lambda x: x["actuales"], reverse=True)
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

@bot.event
async def on_ready():
    bot.add_view(VistaRolesPermanente())
    print(f"Conectado como {bot.user}")

# --- 2. BUSCADOR Y ACCESOS RÁPIDOS DE FIVEM ---
FILTROS_PAIS = [
    ("TODOS", "🌍 Todos"),
    ("ES", "🇪🇸 España"),
    ("US", "🇺🇸 EEUU"),
    ("LATAM", "🌎 Latam")
]

def filtrar_por_pais(lista, filtro):
    if filtro == "TODOS":
        return lista
    filtrados = []
    for s in lista:
        loc = s["locale"]
        if filtro == "ES" and ("es-es" in loc or loc == "es"):
            filtrados.append(s)
        elif filtro == "US" and ("en-us" in loc):
            filtrados.append(s)
        elif filtro == "LATAM" and any(x in loc for x in ["es-mx", "es-ar", "es-co", "es-cl", "es-pe", "es-419"]):
            filtrados.append(s)
    return filtrados

class SelectResultadosFiveM(discord.ui.Select):
    def __init__(self, vista_padre, items_pagina):
        self.vista_padre = vista_padre
        opciones = []
        for idx, sv in enumerate(items_pagina):
            lleno = sv["maximos"] > 0 and sv["actuales"] >= sv["maximos"]
            icono = "🔴" if lleno else "🟢"
            opciones.append(
                discord.SelectOption(
                    label=sv["nombre"][:95],
                    description=f"{sv['actuales']}/{sv['maximos']} jugadores",
                    emoji=icono,
                    value=str(idx)
                )
            )
        super().__init__(placeholder="Elige el servidor...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.vista_padre.autor:
            await interaction.response.send_message("Este buscador no es tuyo, pon `ip` en el chat.", ephemeral=True)
            return

        sv = self.vista_padre.items_pagina[int(self.values[0])]
        lleno = sv["maximos"] > 0 and sv["actuales"] >= sv["maximos"]
        estado_txt = f"🔴 **{sv['actuales']}/{sv['maximos']}** (Lleno)" if lleno else f"🟢 **{sv['actuales']}/{sv['maximos']}** jugadores"

        embed = discord.Embed(
            title=f"🎮 {sv['nombre']}",
            description=(
                f"📊 Estado: {estado_txt}

"
                f"Toma {self.vista_padre.autor.mention}, pégalo en el **F8**:
"
                f"`connect cfx.re/join/{sv['id']}`"
            ),
            color=discord.Color.green()
        )
        embed.set_footer(text="Se borra en 15s para no ensuciar.")
        await interaction.response.edit_message(content=self.vista_padre.autor.mention, embed=embed, view=None)

        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except Exception:
            pass

class VistaResultadosFiveM(discord.ui.View):
    def __init__(self, autor, todos_resultados, consulta):
        super().__init__(timeout=45)
        self.autor = autor
        self.todos_resultados = todos_resultados
        self.consulta = consulta
        self.indice_pais = 0
        self.pagina = 0
        self.items_pagina = []
        self.actualizar_componentes()

    def actualizar_componentes(self):
        self.clear_items()
        codigo_pais, nombre_pais = FILTROS_PAIS[self.indice_pais]
        lista_filtrada = filtrar_por_pais(self.todos_resultados, codigo_pais)

        total_paginas = max(1, (len(lista_filtrada) + 4) // 5)
        if self.pagina >= total_paginas:
            self.pagina = 0

        inicio = self.pagina * 5
        self.items_pagina = lista_filtrada[inicio:inicio + 5]

        if self.items_pagina:
            self.add_item(SelectResultadosFiveM(self, self.items_pagina))

        btn_prev = discord.ui.Button(label="⬅️ Anterior", style=discord.ButtonStyle.secondary, disabled=(self.pagina == 0))
        btn_prev.callback = self.ir_anterior
        self.add_item(btn_prev)

        btn_pais = discord.ui.Button(label=f"Filtro: {nombre_pais}", style=discord.ButtonStyle.primary)
        btn_pais.callback = self.cambiar_pais
        self.add_item(btn_pais)

        btn_next = discord.ui.Button(label="Siguiente ➡️", style=discord.ButtonStyle.secondary, disabled=(self.pagina >= total_paginas - 1))
        btn_next.callback = self.ir_siguiente
        self.add_item(btn_next)

    def crear_embed(self):
        codigo_pais, nombre_pais = FILTROS_PAIS[self.indice_pais]
        lista_filtrada = filtrar_por_pais(self.todos_resultados, codigo_pais)
        total_paginas = max(1, (len(lista_filtrada) + 4) // 5)
        desc = f"Resultados para **{self.consulta}** ({len(lista_filtrada)} encontrados) • Filtro: **{nombre_pais}**"
        if not self.items_pagina:
            desc += "

❌ No hay servidores con ese filtro de país. Prueba a cambiar el filtro abajo."
        embed = discord.Embed(title="🔍 Buscador de FiveM", description=desc, color=discord.Color.blurple())
        embed.set_footer(text=f"Página {self.pagina + 1} de {total_paginas}")
        return embed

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
        self.indice_pais = (self.indice_pais + 1) % len(FILTROS_PAIS)
        self.pagina = 0
        self.actualizar_componentes()
        await interaction.response.edit_message(embed=self.crear_embed(), view=self)

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except Exception:
            pass

class ModalBuscadorFiveM(discord.ui.Modal, title="Buscador de FiveM"):
    nombre_sv = discord.ui.TextInput(
        label="Nombre del servidor",
        placeholder="Ej. Rolas, Drift, Carreras, Oryzon...",
        min_length=2,
        max_length=40
    )

    def __init__(self, autor, mensaje_origen):
        super().__init__()
        self.autor = autor
        self.mensaje_origen = mensaje_origen

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        consulta = self.nombre_sv.value.strip()
        resultados = await buscar_servidores_fivem(consulta)

        if not resultados:
            embed_vacio = discord.Embed(
                description=f"❌ No me sale ningún servidor con **{consulta}**, prueba con otra palabra.",
                color=discord.Color.red()
            )
            await self.mensaje_origen.edit(content=self.autor.mention, embed=embed_vacio, view=None)
            await asyncio.sleep(10)
            try:
                await self.mensaje_origen.delete()
            except Exception:
                pass
            return

        vista_res = VistaResultadosFiveM(self.autor, resultados, consulta)
        vista_res.mensaje = self.mensaje_origen
        await self.mensaje_origen.edit(content=self.autor.mention, embed=vista_res.crear_embed(), view=vista_res)

class MenuServidores(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        opciones = [
            discord.SelectOption(label="Oryzon RP", description="Acceso rápido + estado en vivo", emoji="🌟", value="ory"),
            discord.SelectOption(label="Check point", description="Acceso rápido + cola aproximada", emoji="🚩", value="check")
        ]
        super().__init__(placeholder="Accesos rápidos...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        await interaction.response.defer()

        if self.values[0] == "ory":
            nombre = "Oryzon RP"
            comando = "`connect ovj48byi.filter.evo-shield.com`"
            actuales, maximos = await obtener_estado_servidor("ovj48byi")
            estado_txt = calcular_texto_estado(actuales, maximos, es_checkpoint=False)
        else:
            nombre = "Check point"
            comando = "`connect 8gdxovsw.filter.evo-filter.com`"
            actuales, maximos = await obtener_estado_servidor("8gdxovsw")
            estado_txt = calcular_texto_estado(actuales, maximos, es_checkpoint=True)

        embed_ip = discord.Embed(
            title=f"🎮 {nombre}",
            description=(
                f"📊 Estado: {estado_txt}

"
                f"Toma {self.autor.mention}, pégalo en el **F8**:
"
                f"{comando}"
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
        super().__init__(timeout=30)
        self.autor = autor
        self.add_item(MenuServidores(autor))

        btn_buscar = discord.ui.Button(label="Buscar en FiveM", emoji="🔍", style=discord.ButtonStyle.success)
        btn_buscar.callback = self.abrir_buscador
        self.add_item(btn_buscar)

    async def abrir_buscador(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Pon `ip` tú en el chat para buscar.", ephemeral=True)
            return
        await interaction.response.send_modal(ModalBuscadorFiveM(self.autor, interaction.message))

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

    # COMANDO ADMIN: !panelroles (Solo roles + cómo usar jugar)
    if texto == "!panelroles" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except Exception:
            pass
        embed_roles = discord.Embed(
            title="🎮 ROLES DE JUEGOS",
            description=(
                "Pulsa los botones de abajo para **ponerte o quitarte** los roles de los juegos a los que sueles darle.
"
                "*(Si ya tenías el rol puesto de antes, no te preocupes que no se borra).*

"
                "**📌 ¿Cómo avisar para jugar?**
"
                "• Escribe **`jugar`** en cualquier chat, elige el juego en el menú y el bot mencionará a la gente que tenga ese rol en su canal correspondiente."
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
        embed = discord.Embed(
            title="🖥️ Conexión a FiveM",
            description=f"Dime {message.author.mention}, elige un acceso rápido o busca cualquier servidor:",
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
