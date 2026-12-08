import os
import re
import json
import time
import asyncio
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from threading import Thread

import discord
from discord import app_commands
from discord.ext import commands, tasks
from flask import Flask

# ==========================================
# SERVIDOR WEB FLASK (ANTI-SUSPENSIÓN RENDER)
# ==========================================
app = Flask(__name__)

@app.route("/")
def home():
    return "CharletaBot v13 activo y funcionando 24/7."

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

def iniciar_web():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

# ==========================================
# CONFIGURACIÓN E IDS DEL SERVIDOR
# ==========================================
ZONA_HORARIA = ZoneInfo("Europe/Madrid")
CANAL_RANGOS_ID = 1476985011650691172
ROL_CODIGO_ID = 1472622190624116784

JUEGOS = {
    "FiveM": {
        "emoji": "🚓",
        "rol_id": 1476985696345653329,
        "canal_id": 1576186355883573478,
        "color": 0xF39C12,
    },
    "Fortnite": {
        "emoji": "🔫",
        "rol_id": 1476985762120466494,
        "canal_id": 1576186563652616233,
        "color": 0x3498DB,
    },
    "REPO": {
        "emoji": "📦",
        "rol_id": 1476985945147441234,
        "canal_id": 1576186718791401653,
        "color": 0xE67E22,
    },
    "Minecraft": {
        "emoji": "🧱",
        "rol_id": 1476985951866847273,
        "canal_id": 1576187423681945620,
        "color": 0x2ECC71,
    },
    "Valorant": {
        "emoji": "🎯",
        "rol_id": 1476985509787078799,
        "canal_id": 1576187070710284318,
        "color": 0xFF4655,
    },
    "Phasmofobia": {
        "emoji": "👻",
        "rol_id": 1476985886032920707,
        "canal_id": 1576187755627548823,
        "color": 0x9B59B6,
    },
    "Dead By Daylight": {
        "emoji": "🔪",
        "rol_id": 1476985598425170073,
        "canal_id": 1579660494694907934,
        "color": 0xC0392B,
    },
    "LoL": {
        "emoji": "⚔️",
        "rol_id": 1476986107706085376,
        "canal_id": 1576187605362540635,
        "color": 0x1ABC9C,
    },
    "Among Us": {
        "emoji": "🚀",
        "rol_id": 1573324656167878708,
        "canal_id": 1573327916698439720,
        "color": 0xE74C3C,
    },
}

# --- INICIO_SERVIDORES_CONFIG ---
SERVIDORES_FIVEM = {
    "Oryzon RP": {
        "codigo": "ovj48byi",
        "connect": "connect evo-shield.com",
        "reinicios": ["08:00", "20:00"],
        "logo": "https://cdn.discordapp.com/attachments/1473438583279976540/1579817101764460574/image0.jpg?ex=6b1936d4&is=6b17e554&hm=52ff3d5d84a5be643637ede60068a312faa2f19ca88bbee292d1fce9ebf78c28&",
        "color": 0xFFFFFF,
    },
    "Check point": {
        "codigo": "8gdxovsw",
        "connect": "connect evo-filter.com",
        "reinicios": ["05:00", "15:00", "20:00"],
        "logo": "https://cdn.discordapp.com/attachments/1473438583279976540/1579816858167681114/image0.jpg?ex=6b19369a&is=6b17e51a&hm=9df6979350cbbf2a4d930921e1f675f58396de4db3fbf654f2493d655eae0082&",
        "color": 0x9B30FF,
    },
    "Origen LS": {
        "codigo": "krkbr6",
        "connect": "connect krkbr6",
        "reinicios": ["08:00"],
        "logo": "https://cdn.discordapp.com/attachments/1473438583279976540/1579817597661356082/origen-icon-1024.png?ex=6b19374a&is=6b17e5ca&hm=e651d972afa1c36e192f31713b4a203e30f5f696731d5d53bf6ded9cf19a2525&",
        "color": 0xE91E63,
    },
}
# --- FIN_SERVIDORES_CONFIG ---

# ==========================================
# UTILIDADES DE TEXTO Y TIPOGRAFÍA ʀᴀɴɢᴏꜱ
# ==========================================
SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ"
)

def a_small_caps(texto: str) -> str:
    return texto.translate(SMALL_CAPS_MAP)

# ==========================================
# ESTADO EN MEMORIA (COOLDOWNS Y CUEVAS)
# ==========================================
cooldown_usuario = {}          # user_id -> timestamp fin (90s)
historial_avisos_juego = {}    # juego -> list de timestamps recientes
bloqueo_juego_hasta = {}       # juego -> timestamp fin (600s)
cuevas_activas = {}            # channel_id -> owner_id
avisos_reinicio_enviados = set()  # "fecha_hora_servidor"

# ==========================================
# INICIALIZACIÓN DEL BOT
# ==========================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

class CharletaBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents, help_command=None)

    async def setup_hook(self):
        self.add_view(PanelRolesView())
        await self.tree.sync()

bot = CharletaBot()

# ==========================================
# CONSULTA API DE FIVEM
# ==========================================
def consultar_api_fivem(codigo: str):
    url = f"https://servers-frontend.fivem.net/api/servers/single/{codigo}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CharletaBot/13.0",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
            data = raw.get("Data", {})
            vars_sv = data.get("vars", {})
            clientes = data.get("clients", 0)
            max_clientes = data.get("sv_maxclients", 0)
            endpoints = data.get("connectEndPoints", [])
            cola_str = None
            for k, v in vars_sv.items():
                if "queue" in k.lower() or "cola" in k.lower():
                    cola_str = str(v)
                    break
            return {
                "online": True,
                "clientes": clientes,
                "max": max_clientes,
                "endpoints": endpoints,
                "cola_raw": cola_str,
            }
    except Exception:
        return {"online": False}

def calcular_info_cola(info: dict):
    ahora = datetime.now(ZONA_HORARIA)
    hora = ahora.hour
    es_hora_punta = (16 <= hora <= 23) or (0 <= hora <= 2)
    if not info.get("online"):
        return "🔴 OFFLINE", "No disponible"
    clientes = info.get("clientes", 0)
    max_c = info.get("max", 0)
    cola_raw = info.get("cola_raw")
    if max_c > 0 and clientes < max_c:
        return "NO (0 en cola)", "Entras directo"
    if cola_raw and cola_raw.isdigit():
        num_cola = int(cola_raw)
        if num_cola == 0:
            return "NO (0 en cola)", "Entras directo"
        estimado = "1h - 2h aprox." if es_hora_punta else "15m - 40m aprox."
        return f"SÍ ({num_cola} en cola)", f"COLA T. APROX: {estimado}"
    estimado = "1h - 2h aprox." if es_hora_punta else "15m - 40m aprox."
    return "SÍ (NaN)", f"COLA T. APROX: {estimado}"

# ==========================================
# VISTA PERMANENTE DE ROLES (!panelroles)
# ==========================================
class BotonRolJuego(discord.ui.Button):
    def __init__(self, nombre_juego: str, emoji: str, rol_id: int):
        super().__init__(
            label=nombre_juego,
            emoji=emoji,
            style=discord.ButtonStyle.secondary,
            custom_id=f"charleta_rol_{rol_id}",
        )
        self.nombre_juego = nombre_juego
        self.rol_id = rol_id

    async def callback(self, interaction: discord.Interaction):
        rol = interaction.guild.get_role(self.rol_id)
        if not rol:
            await interaction.response.send_message(
                "No encuentro ese rol en el servidor, avisa a un admin.", ephemeral=True
            )
            return
        if rol in interaction.user.roles:
            await interaction.user.remove_roles(rol)
            await interaction.response.send_message(
                f"Te he quitado el rol de **{self.nombre_juego}**.", ephemeral=True
            )
        else:
            await interaction.user.add_roles(rol)
            await interaction.response.send_message(
                f"¡Listo! Ya tienes el rol de **{self.nombre_juego}** para enterarte cuando se arme partida.",
                ephemeral=True,
            )

class PanelRolesView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for nombre, datos in JUEGOS.items():
            self.add_item(BotonRolJuego(nombre, datos["emoji"], datos["rol_id"]))

# ==========================================
# DESPLEGABLE IP Y ESTADO FIVEM
# ==========================================
class SelectServidorIP(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=nombre,
                description=f"Ver IP y conectar a {nombre}",
                emoji="🚓",
            )
            for nombre in SERVIDORES_FIVEM.keys()
        ]
        super().__init__(
            placeholder="Elige un servidor destacado de FiveM...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        nombre = self.values[0]
        datos = SERVIDORES_FIVEM.get(nombre)
        if not datos:
            await interaction.response.send_message("Ese servidor ya no está en la lista.", ephemeral=True)
            return

        codigo = datos["codigo"]
        cmd_connect = datos["connect"]
        info = await asyncio.to_thread(consultar_api_fivem, codigo)
        estado_cola, tiempo_cola = calcular_info_cola(info)

        if info.get("online"):
            estado_txt = f"🟢 **ONLINE** ({info['clientes']}/{info['max']} jugadores)"
        else:
            estado_txt = "🔴 **OFFLINE o iniciando**"

        embed = discord.Embed(
            title=f"🚓 {nombre}",
            description=(
                f"**Consola F8:**\n```{cmd_connect}```\n"
                f"**Estado:** {estado_txt}\n"
                f"**Cola:** {estado_cola} • `{tiempo_cola}`\n\n"
                f"*Este mensaje se borra solo en 15 segundos.*"
            ),
            color=datos.get("color", 0x2ECC71),
        )
        if datos.get("logo"):
            embed.set_thumbnail(url=datos["logo"])

        vista_link = discord.ui.View()
        vista_link.add_item(
            discord.ui.Button(
                label="Conectar directo a FiveM",
                emoji="🎮",
                style=discord.ButtonStyle.link,
                url=f"https://cfx.re/join/{codigo}",
            )
        )
        await interaction.response.edit_message(content=None, embed=embed, view=vista_link)
        await asyncio.sleep(15)
        try:
            await interaction.delete_original_response()
        except Exception:
            pass

class VistaMenuIP(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=30)
        self.add_item(SelectServidorIP())
        self.add_item(
            discord.ui.Button(
                label="Buscar en la web de FiveM",
                emoji="🌐",
                style=discord.ButtonStyle.link,
                url="https://fivem.net",
            )
        )

class SelectServidorEstado(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=nombre,
                description=f"Consultar jugadores y cola en {nombre}",
                emoji="📊",
            )
            for nombre in SERVIDORES_FIVEM.keys()
        ]
        super().__init__(
            placeholder="Elige servidor para ver su estado en vivo...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        nombre = self.values[0]
        datos = SERVIDORES_FIVEM.get(nombre)
        if not datos:
            await interaction.response.send_message("Servidor no encontrado.", ephemeral=True)
            return

        info = await asyncio.to_thread(consultar_api_fivem, datos["codigo"])
        estado_cola, tiempo_cola = calcular_info_cola(info)

        if info.get("online"):
            estado_str = "🟢 ONLINE"
            jugadores_str = f"**{info['clientes']} / {info['max']}**"
            color_emb = datos.get("color", 0x2ECC71)
        else:
            estado_str = "🔴 OFFLINE"
            jugadores_str = "**0 / 0**"
            color_emb = 0xE74C3C

        embed = discord.Embed(
            title=f"📡 Estado en directo: {nombre}",
            color=color_emb,
        )
        embed.add_field(name="Estado", value=estado_str, inline=True)
        embed.add_field(name="Jugadores", value=jugadores_str, inline=True)
        embed.add_field(name="Cola", value=f"{estado_cola}\n`{tiempo_cola}`", inline=False)
        embed.set_footer(text="Se borra automáticamente en 20 segundos")
        if datos.get("logo"):
            embed.set_thumbnail(url=datos["logo"])

        await interaction.response.edit_message(content=None, embed=embed, view=None)
        await asyncio.sleep(20)
        try:
            await interaction.delete_original_response()
        except Exception:
            pass

class VistaMenuEstado(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=30)
        self.add_item(SelectServidorEstado())

# ==========================================
# DESPLEGABLE PARA BUSCAR PARTIDA (jugar)
# ==========================================
class SelectJugar(discord.ui.Select):
    def __init__(self, autor_id: int):
        self.autor_id = autor_id
        options = [
            discord.SelectOption(
                label=nombre,
                description=f"Avisar para jugar a {nombre}",
                emoji=datos["emoji"],
            )
            for nombre, datos in JUEGOS.items()
        ]
        super().__init__(
            placeholder="¿A qué le damos hoy? Elige un juego...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "Este menú lo abrió otro colega, escribe `jugar` tú mismo.", ephemeral=True
            )
            return

        juego = self.values[0]
        datos = JUEGOS[juego]
        ahora = time.time()

        # 1. Comprobar que el usuario tenga el rol del juego
        rol_juego = interaction.guild.get_role(datos["rol_id"])
        if not rol_juego or rol_juego not in interaction.user.roles:
            await interaction.response.send_message(
                f"Ey, no tienes el rol de **{juego}**. Pásate por <#{CANAL_RANGOS_ID}>, ponte el botón y ya podrás avisar.",
                ephemeral=True,
            )
            return

        # 2. Comprobar bloqueo global del juego (2 avisos -> 10 min)
        fin_bloqueo_juego = bloqueo_juego_hasta.get(juego, 0)
        if ahora < fin_bloqueo_juego:
            restante = int(fin_bloqueo_juego - ahora)
            mins, segs = divmod(restante, 60)
            await interaction.response.send_message(
                f"⏳ El aviso de **{juego}** está descansando porque ya se mandaron 2 seguidos. Vuelve a intentarlo en **{mins}m {segs}s**.",
                ephemeral=True,
            )
            return

        # 3. Comprobar cooldown personal (1m 30s)
        fin_cd_user = cooldown_usuario.get(interaction.user.id, 0)
        if ahora < fin_cd_user:
            restante = int(fin_cd_user - ahora)
            mins, segs = divmod(restante, 60)
            await interaction.response.send_message(
                f"⏳ Tranqui, espera **{mins}m {segs}s** antes de volver a lanzar otro aviso.",
                ephemeral=True,
            )
            return

        # Cerrar el menú desplegable limpio para evitar el fallo de carga de Discord
        await interaction.response.defer()
        try:
            await interaction.delete_original_response()
        except Exception:
            pass

        # Registrar cooldowns
        cooldown_usuario[interaction.user.id] = ahora + 90
        lista_hist = historial_avisos_juego.get(juego, [])
        lista_hist = [t for t in lista_hist if ahora - t < 600]
        lista_hist.append(ahora)
        historial_avisos_juego[juego] = lista_hist

        canal_destino = interaction.guild.get_channel(datos["canal_id"])
        if canal_destino:
            embed_partida = discord.Embed(
                title=f"{datos['emoji']} ¡Se busca gente para {juego}!",
                description=(
                    f"{interaction.user.mention} está buscando colegas para echar unas partidas a **{juego}**.\n\n"
                    f"¡Métete a voz o responde por aquí si te apuntas!"
                ),
                color=datos["color"],
            )
            if interaction.user.display_avatar:
                embed_partida.set_thumbnail(url=interaction.user.display_avatar.url)
            embed_partida.set_footer(text=f"Pedido por {interaction.user.display_name} • CharletaBot")

            await canal_destino.send(content=f"{rol_juego.mention}", embed=embed_partida)

            # Si ya van 2 avisos en menos de 10 minutos, activar bloqueo de 10 minutos
            if len(lista_hist) >= 2:
                bloqueo_juego_hasta[juego] = ahora + 600
                historial_avisos_juego[juego] = []
                aviso_temp = await canal_destino.send(
                    f"⏸️ *Se han mandado 2 avisos seguidos de **{juego}**. El botón descansa 10 minutos para no saturar.*"
                )
                asyncio.create_task(borrar_mensaje_tras(aviso_temp, 600))

async def borrar_mensaje_tras(mensaje: discord.Message, segundos: int):
    await asyncio.sleep(segundos)
    try:
        await mensaje.delete()
    except Exception:
        pass

class VistaMenuJugar(discord.ui.View):
    def __init__(self, autor_id: int):
        super().__init__(timeout=30)
        self.add_item(SelectJugar(autor_id))

# ==========================================
# PANEL DE CONTROL DE CUEVAS TEMPORALES
# ==========================================
class SelectLimiteCueva(discord.ui.Select):
    def __init__(self, canal_voz: discord.VoiceChannel):
        self.canal_voz = canal_voz
        opciones = [
            discord.SelectOption(label="Sin límite", value="0", emoji="♾️"),
            discord.SelectOption(label="2 personas", value="2", emoji="👥"),
            discord.SelectOption(label="3 personas", value="3", emoji="👥"),
            discord.SelectOption(label="4 personas", value="4", emoji="👥"),
            discord.SelectOption(label="5 personas", value="5", emoji="👥"),
            discord.SelectOption(label="10 personas", value="10", emoji="👥"),
        ]
        super().__init__(placeholder="Cambiar límite de colegas...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        owner_id = cuevas_activas.get(self.canal_voz.id)
        if interaction.user.id != owner_id:
            await interaction.response.send_message("Solo el dueño de la cueva puede tocar esto.", ephemeral=True)
            return
        limite = int(self.values[0])
        await self.canal_voz.edit(user_limit=limite)
        txt = "sin límite" if limite == 0 else f"a **{limite} personas**"
        await interaction.response.send_message(f"Límite de la sala cambiado {txt}.", ephemeral=True)

class SelectExpulsarCueva(discord.ui.Select):
    def __init__(self, canal_voz: discord.VoiceChannel, miembros: list):
        self.canal_voz = canal_voz
        opciones = [
            discord.SelectOption(label=m.display_name, value=str(m.id), emoji="👢")
            for m in miembros
        ]
        super().__init__(placeholder="Elige a quién echar de la sala...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        target_id = int(self.values[0])
        miembro = self.canal_voz.guild.get_member(target_id)
        if miembro and miembro.voice and miembro.voice.channel == self.canal_voz:
            await miembro.move_to(None)
            await interaction.response.send_message(f"Has sacado a **{miembro.display_name}** de tu cueva.", ephemeral=True)
        else:
            await interaction.response.send_message("Esa persona ya no está dentro.", ephemeral=True)

class PanelCuevaView(discord.ui.View):
    def __init__(self, canal_voz: discord.VoiceChannel):
        super().__init__(timeout=None)
        self.canal_voz = canal_voz
        self.cerrada = False
        self.add_item(SelectLimiteCueva(canal_voz))

    @discord.ui.button(label="Cerrar / Abrir sala", emoji="🔒", style=discord.ButtonStyle.primary)
    async def toggle_lock(self, interaction: discord.Interaction, button: discord.ui.Button):
        owner_id = cuevas_activas.get(self.canal_voz.id)
        if interaction.user.id != owner_id:
            await interaction.response.send_message("Solo el creador de la cueva puede abrirla o cerrarla.", ephemeral=True)
            return
        self.cerrada = not self.cerrada
        everyone = interaction.guild.default_role
        overwrite = self.canal_voz.overwrites_for(everyone)
        overwrite.connect = not self.cerrada
        await self.canal_voz.set_permissions(everyone, overwrite=overwrite)
        estado = "🔒 **cerrada** (nadie más puede entrar)" if self.cerrada else "🔓 **abierta** para todos"
        await interaction.response.send_message(f"La cueva ahora está {estado}.", ephemeral=True)

    @discord.ui.button(label="Expulsar", emoji="👢", style=discord.ButtonStyle.danger)
    async def kick_member(self, interaction: discord.Interaction, button: discord.ui.Button):
        owner_id = cuevas_activas.get(self.canal_voz.id)
        if interaction.user.id != owner_id:
            await interaction.response.send_message("Solo el creador de la cueva puede expulsar gente.", ephemeral=True)
            return
        otros = [m for m in self.canal_voz.members if m.id != owner_id and not m.bot]
        if not otros:
            await interaction.response.send_message("No hay nadie más dentro de tu cueva ahora mismo.", ephemeral=True)
            return
        vista_kick = discord.ui.View(timeout=30)
        vista_kick.add_item(SelectExpulsarCueva(self.canal_voz, otros))
        await interaction.response.send_message("Selecciona a quién quieres sacar:", view=vista_kick, ephemeral=True)

@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    # Crear cueva al entrar al canal activador
    if after.channel and "crear cueva" in after.channel.name.lower():
        categoria = after.channel.category
        nombre_sala = f"🔊 Cueva de {member.display_name}"
        nueva_cueva = await member.guild.create_voice_channel(
            name=nombre_sala,
            category=categoria,
            reason="Cueva temporal creada por usuario",
        )
        await nueva_cueva.set_permissions(member, connect=True, manage_channels=True)
        cuevas_activas[nueva_cueva.id] = member.id
        await member.move_to(nueva_cueva)

        embed_cueva = discord.Embed(
            title=f"🛋️ Bienvenido a tu cueva, {member.display_name}",
            description=(
                "Usa los botones de abajo para gestionar tu sala:\n"
                "• **🔒 Cerrar / Abrir sala:** Bloquea el acceso para que nadie entre sin permiso.\n"
                "• **👥 Límite:** Pon un máximo de colegas en la sala.\n"
                "• **👢 Expulsar:** Saca a alguien de la llamada si hace falta.\n\n"
                "*Cuando salgáis todos, la cueva se borrará sola.*"
            ),
            color=0x5865F2,
        )
        await nueva_cueva.send(content=member.mention, embed=embed_cueva, view=PanelCuevaView(nueva_cueva))

    # Borrar cueva cuando se queda vacía
    if before.channel and before.channel.id in cuevas_activas:
        canal_viejo = before.channel
        if len(canal_viejo.members) == 0:
            cuevas_activas.pop(canal_viejo.id, None)
            try:
                await canal_viejo.delete(reason="Cueva temporal vacía")
            except Exception:
                pass

# ==========================================
# TAREA EN SEGUNDO PLANO: AVISO REINICIOS 30 MIN ANTES
# ==========================================
@tasks.loop(seconds=30)
async def comprobar_reinicios_loop():
    ahora = datetime.now(ZONA_HORARIA)
    objetivo = ahora + timedelta(minutes=30)
    hora_objetivo_str = objetivo.strftime("%H:%M")
    clave_fecha = ahora.strftime("%Y-%m-%d")

    servidores_a_avisar = []
    for nombre, datos in SERVIDORES_FIVEM.items():
        if hora_objetivo_str in datos.get("reinicios", []):
            clave_unica = f"{clave_fecha}_{hora_objetivo_str}_{nombre}"
            if clave_unica not in avisos_reinicio_enviados:
                avisos_reinicio_enviados.add(clave_unica)
                servidores_a_avisar.append((nombre, datos))

    if not servidores_a_avisar:
        return

    nombre_canal_objetivo = f"⏰・{a_small_caps('reinicios-fivem')}"
    for guild in bot.guilds:
        canal_reinicios = discord.utils.get(guild.text_channels, name=nombre_canal_objetivo)
        if not canal_reinicios:
            canal_reinicios = discord.utils.get(
                guild.text_channels,
                name=a_small_caps("reinicios-fivem"),
            )
        if canal_reinicios:
            for nombre, datos in servidores_a_avisar:
                embed = discord.Embed(
                    title=f"⏰ ¡Aviso de reinicio en 30 minutos! ({hora_objetivo_str})",
                    description=(
                        f"🔸 **{nombre}** se va a reiniciar en **30 minutos**.\n\n"
                        f"*Id guardando coches, cerrando roles y preparándoos por si toca chupar cola luego.*"
                    ),
                    color=datos.get("color", 0xFF9900),
                )
                if datos.get("logo"):
                    embed.set_thumbnail(url=datos["logo"])
                embed.set_footer(text="Hora española (Europe/Madrid) • CharletaBot")
                await canal_reinicios.send(embed=embed)

# ==========================================
# COMANDOS SLASH (/ip añadir y /ip quitar)
# ==========================================
ip_group = app_commands.Group(name="ip", description="Gestión de servidores destacados de FiveM")

@ip_group.command(name="añadir", description="Añade un servidor de FiveM a la lista destacada (Solo Admins)")
@app_commands.describe(
    nombre="Nombre del servidor (ej. Origen LS)",
    enlace="Enlace de FiveM (cfx.re/join/... o servers.fivem.net/servers/detail/...)",
)
@app_commands.checks.has_permissions(administrator=True)
async def ip_anadir(interaction: discord.Interaction, nombre: str, enlace: str):
    match = re.search(r"(?:join/|detail/)([a-zA-Z0-9]+)", enlace)
    codigo = match.group(1) if match else enlace.strip().split("/")[-1]
    if not codigo:
        await interaction.response.send_message("No pude sacar el código del enlace, revísalo.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    info = await asyncio.to_thread(consultar_api_fivem, codigo)
    endpoints = info.get("endpoints", [])
    if endpoints and isinstance(endpoints, list) and len(endpoints) > 0:
        cmd_connect = f"connect {endpoints[0]}"
    else:
        cmd_connect = f"connect {codigo}"

    SERVIDORES_FIVEM[nombre] = {
        "codigo": codigo,
        "connect": cmd_connect,
        "reinicios": SERVIDORES_FIVEM.get(nombre, {}).get("reinicios", []),
        "logo": SERVIDORES_FIVEM.get(nombre, {}).get("logo", ""),
        "color": 0x2ECC71,
    }
    await interaction.followup.send(
        f"✅ Servidor **{nombre}** añadido correctamente (`{cmd_connect}`).\n"
        f"*Recuerda usar `!codigo` cuando acabes tus cambios para llevarte el archivo actualizado.*",
        ephemeral=True,
    )

@ip_group.command(name="quitar", description="Quita un servidor de la lista destacada (Solo Admins)")
@app_commands.describe(nombre="Nombre exacto del servidor a quitar")
@app_commands.checks.has_permissions(administrator=True)
async def ip_quitar(interaction: discord.Interaction, nombre: str):
    encontrado = None
    for k in list(SERVIDORES_FIVEM.keys()):
        if k.lower() == nombre.lower():
            encontrado = k
            break
    if not encontrado:
        await interaction.response.send_message(f"No encontré ningún servidor llamado **{nombre}**.", ephemeral=True)
        return
    SERVIDORES_FIVEM.pop(encontrado)
    await interaction.response.send_message(f"🗑️ Servidor **{encontrado}** eliminado de la lista.", ephemeral=True)

bot.tree.add_command(ip_group)

# ==========================================
# LISTENERS DE MENSAJES SIN PREFIJO (ip, jugar, estado, reinicios)
# ==========================================
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    contenido = message.content.strip().lower()

    if contenido == "ip":
        try:
            await message.delete()
        except Exception:
            pass
        msg = await message.channel.send(
            "🚓 **Servidores destacados de FiveM** — Elige uno para ver su IP y estado:",
            view=VistaMenuIP(),
        )
        asyncio.create_task(borrar_mensaje_tras(msg, 30))
        return

    if contenido == "jugar":
        try:
            await message.delete()
        except Exception:
            pass
        msg = await message.channel.send(
            f"🎮 {message.author.mention}, elige a qué juego le damos hoy:",
            view=VistaMenuJugar(message.author.id),
        )
        asyncio.create_task(borrar_mensaje_tras(msg, 30))
        return

    if contenido in ("estado", "!estado"):
        try:
            await message.delete()
        except Exception:
            pass
        msg = await message.channel.send(
            "📡 **Consulta en vivo de servidores** — Elige cuál quieres mirar:",
            view=VistaMenuEstado(),
        )
        asyncio.create_task(borrar_mensaje_tras(msg, 30))
        return

    if contenido in ("reinicios", "!reinicios"):
        try:
            await message.delete()
        except Exception:
            pass
        await enviar_embed_reinicios(message.channel)
        return

    await bot.process_commands(message)

async def enviar_embed_reinicios(canal: discord.TextChannel):
    ahora = datetime.now(ZONA_HORARIA)
    embed = discord.Embed(
        title="⏰ Próximos reinicios de FiveM",
        description="Cálculo en tiempo real según la hora española (`Europe/Madrid`):",
        color=0x00B0F4,
    )
    for nombre, datos in SERVIDORES_FIVEM.items():
        horas = datos.get("reinicios", [])
        if not horas:
            embed.add_field(name=f"🚓 {nombre}", value="Sin horarios configurados.", inline=False)
            continue

        mejor_delta = None
        proxima_hora_str = ""
        for h_str in horas:
            hh, mm = map(int, h_str.split(":"))
            candidato = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if candidato <= ahora:
                candidato += timedelta(days=1)
            delta = candidato - ahora
            if mejor_delta is None or delta < mejor_delta:
                mejor_delta = delta
                proxima_hora_str = h_str

        total_mins = int(mejor_delta.total_seconds() // 60)
        h_rest, m_rest = divmod(total_mins, 60)
        embed.add_field(
            name=f"🚓 {nombre}",
            value=f"Próximo a las **{proxima_hora_str}** (en **{h_rest}h {m_rest}m**)\nHorarios: `{', '.join(horas)}`",
            inline=False,
        )

    embed.set_footer(text="Este mensaje se borra solo en 15 segundos")
    msg = await canal.send(embed=embed)
    asyncio.create_task(borrar_mensaje_tras(msg, 15))

# ==========================================
# COMANDOS DE ADMINISTRACIÓN Y UTILIDAD
# ==========================================
@bot.command(name="panelroles")
@commands.has_permissions(administrator=True)
async def cmd_panelroles(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="🎮 Elige tus juegos en CHARLETA⭐",
        description=(
            "Pulsa en los botones de abajo para ponerte o quitarte el rol de los juegos a los que le das.\n\n"
            "• **¿Cómo funciona?** Cuando tengas el rol de un juego, recibirás aviso en su canal cada vez que un colega busque gente.\n"
            "• **¿Quieres buscar partida tú?** Escribe **`jugar`** en cualquier chat normal y elige el juego en el menú."
        ),
        color=0xF1C40F,
    )
    await ctx.send(embed=embed, view=PanelRolesView())

@bot.command(name="avisoroles")
@commands.has_permissions(administrator=True)
async def cmd_avisoroles(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ctx.send(
        f"@everyone acordaos de darle a los botones en <#{CANAL_RANGOS_ID}> para estar atentos cuando alguien quiera jugar a algo."
    )

@bot.command(name="guiafivem")
@commands.has_permissions(administrator=True)
async def cmd_guiafivem(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="🚓 Todo sobre nuestros servidores de FiveM",
        description=(
            "• Escribe **`ip`** en el chat para ver nuestros servidores destacados, copiar el `connect` para el F8 o entrar directo con el botón verde.\n"
            "• Escribe **`!estado`** para ver en directo si el server está online, cuánta gente hay dentro y si toca chupar cola.\n"
            "• Escribe **`!reinicios`** para saber exactamente cuánto falta para el próximo reinicio.\n"
            "• *(Admins)* Podéis meter o quitar servidores de la lista con **`/ip añadir`** y **`/ip quitar`**."
        ),
        color=0x2ECC71,
    )
    await ctx.send(embed=embed)

@bot.command(name="guiavoz")
@commands.has_permissions(administrator=True)
async def cmd_guiavoz(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="🔊 Crea tu propia sala de voz al instante",
        description=(
            "• Entra al canal **➕ Crear Cueva** y el bot te montará una sala privada con tu nombre al momento.\n"
            "• Abre el chat de texto de tu propia cueva y tendrás un panel con botones para **🔒 cerrar o abrir** la sala, **👥 poner límite de gente** o **👢 echar a alguien** si hace falta.\n"
            "• Cuando salgáis todos, la sala se borra sola."
        ),
        color=0x5865F2,
    )
    await ctx.send(embed=embed)

@bot.command(name="montarguias")
@commands.has_permissions(administrator=True)
async def cmd_montarguias(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    canal_rangos = ctx.guild.get_channel(CANAL_RANGOS_ID)
    categoria = canal_rangos.category if canal_rangos else ctx.channel.category

    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
        ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
    }

    canales_definicion = [
        (
            f"📖・{a_small_caps('guia-juegos')}",
            discord.Embed(
                title="🎮 ¿Cómo buscar gente para echar unas partidas?",
                description=(
                    f"1. Pásate por <#{CANAL_RANGOS_ID}> y ponte los roles de los juegos a los que sueles darle.\n"
                    "2. Escribe **`jugar`** en cualquier chat normal y elige el juego en el menú.\n"
                    "3. El bot avisará automáticamente a toda la gente que tenga ese rol en su canal correspondiente.\n\n"
                    "*(Para no saturar el server, si se mandan 2 avisos seguidos de un mismo juego, el botón descansa 10 minutillos).*"
                ),
                color=0xF1C40F,
            ),
        ),
        (
            f"🚓・{a_small_caps('guia-fivem')}",
            discord.Embed(
                title="🚓 Todo sobre nuestros servidores de FiveM",
                description=(
                    "• Escribe **`ip`** en el chat para ver nuestros servidores destacados, copiar el `connect` para el F8 o entrar directo con el botón verde.\n"
                    "• Escribe **`!estado`** para ver en directo si el server está online, cuánta gente hay dentro y si toca chupar cola.\n"
                    "• Escribe **`!reinicios`** para saber exactamente cuánto falta para el próximo reinicio.\n"
                    "• *(Admins)* Podéis meter o quitar servidores de la lista con **`/ip añadir`** y **`/ip quitar`**."
                ),
                color=0x2ECC71,
            ),
        ),
        (
            f"🔊・{a_small_caps('guia-voz')}",
            discord.Embed(
                title="🔊 Crea tu propia sala de voz al instante",
                description=(
                    "• Entra al canal **➕ Crear Cueva** y el bot te montará una sala privada con tu nombre al momento.\n"
                    "• Abre el chat de texto de tu propia cueva y tendrás un panel con botones para **🔒 cerrar o abrir** la sala, **👥 poner límite de gente** o **👢 echar a alguien** si hace falta.\n"
                    "• Cuando salgáis todos, la cueva se borrará sola."
                ),
                color=0x5865F2,
            ),
        ),
        (
            f"⏰・{a_small_caps('reinicios-fivem')}",
            discord.Embed(
                title="⏰ Avisos automáticos de reinicio",
                description=(
                    "En este canal avisaré automáticamente **30 minutos antes** de que se reinicie cada servidor de FiveM.\n\n"
                    "Si quieres consultar cuánto falta en cualquier momento, escribe **`!reinicios`** en cualquier chat."
                ),
                color=0xFF9900,
            ),
        ),
    ]

    creados = []
    for nombre_canal, embed_inicial in canales_definicion:
        existente = discord.utils.get(ctx.guild.text_channels, name=nombre_canal)
        if not existente:
            nuevo = await ctx.guild.create_text_channel(
                name=nombre_canal,
                category=categoria,
                overwrites=overwrites,
                reason="Montaje automático de guías y reinicios",
            )
            await nuevo.send(embed=embed_inicial)
            creados.append(nuevo.mention)
        else:
            creados.append(f"{existente.mention} *(ya existía)*")

    aviso = await ctx.send(f"✅ Canales listos en la categoría de Bienvenidos: {', '.join(creados)}")
    asyncio.create_task(borrar_mensaje_tras(aviso, 10))

@bot.command(name="crearcanal")
@commands.has_permissions(administrator=True)
async def cmd_crearcanal(ctx: commands.Context, *, argumentos: str):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    partes = argumentos.split("|", 1)
    nombre_raw = partes[0].strip()
    texto_mensaje = partes[1].strip() if len(partes) > 1 else None

    tokens = nombre_raw.split(" ", 1)
    if len(tokens) == 2 and not tokens[0].isalnum():
        emoji_prefijo, resto_nombre = tokens[0], tokens[1]
        nombre_final = f"{emoji_prefijo}・{a_small_caps(resto_nombre.replace(' ', '-'))}"
    else:
        nombre_final = a_small_caps(nombre_raw.replace(" ", "-"))

    canal_rangos = ctx.guild.get_channel(CANAL_RANGOS_ID)
    categoria = canal_rangos.category if canal_rangos else ctx.channel.category

    nuevo = await ctx.guild.create_text_channel(
        name=nombre_final,
        category=categoria,
        reason=f"Canal creado por {ctx.author}",
    )
    if texto_mensaje:
        embed = discord.Embed(description=texto_mensaje, color=0x5865F2)
        await nuevo.send(embed=embed)

    aviso = await ctx.send(f"✅ Canal creado: {nuevo.mention}")
    asyncio.create_task(borrar_mensaje_tras(aviso, 8))

@bot.group(name="reinicio", invoke_without_command=True)
@commands.has_permissions(administrator=True)
async def cmd_reinicio_grupo(ctx: commands.Context):
    aviso = await ctx.send("Usa `!reinicio añadir [servidor] [horas] [logo_opcional]` o `!reinicio quitar [servidor]`.")
    asyncio.create_task(borrar_mensaje_tras(aviso, 10))

@cmd_reinicio_grupo.command(name="añadir")
@commands.has_permissions(administrator=True)
async def cmd_reinicio_anadir(ctx: commands.Context, servidor: str, *, resto: str):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    tokens = resto.replace(",", " ").split()
    horas_validas = []
    logo_url = None
    for t in tokens:
        if t.startswith("http://") or t.startswith("https://"):
            logo_url = t
        elif re.match(r"^\d{1,2}:\d{2}$", t):
            hh, mm = map(int, t.split(":"))
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                horas_validas.append(f"{hh:02d}:{mm:02d}")

    if not horas_validas:
        aviso = await ctx.send("❌ Pon al menos una hora válida en formato `HH:MM` (ej. `08:00 20:00`).")
        asyncio.create_task(borrar_mensaje_tras(aviso, 8))
        return

    clave_real = servidor
    for k in SERVIDORES_FIVEM.keys():
        if k.lower() == servidor.lower():
            clave_real = k
            break

    if clave_real not in SERVIDORES_FIVEM:
        SERVIDORES_FIVEM[clave_real] = {
            "codigo": clave_real.lower().replace(" ", ""),
            "connect": f"connect {clave_real}",
            "reinicios": horas_validas,
            "logo": logo_url or "",
            "color": 0xFF9900,
        }
    else:
        SERVIDORES_FIVEM[clave_real]["reinicios"] = horas_validas
        if logo_url:
            SERVIDORES_FIVEM[clave_real]["logo"] = logo_url

    aviso = await ctx.send(
        f"✅ Reinicios de **{clave_real}** configurados a las **{', '.join(horas_validas)}** (avisaré 30 min antes)."
    )
    asyncio.create_task(borrar_mensaje_tras(aviso, 10))

@cmd_reinicio_grupo.command(name="quitar")
@commands.has_permissions(administrator=True)
async def cmd_reinicio_quitar(ctx: commands.Context, *, servidor: str):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    clave_real = None
    for k in SERVIDORES_FIVEM.keys():
        if k.lower() == servidor.lower():
            clave_real = k
            break

    if not clave_real:
        aviso = await ctx.send(f"❌ No encontré el servidor **{servidor}**.")
        asyncio.create_task(borrar_mensaje_tras(aviso, 8))
        return

    SERVIDORES_FIVEM[clave_real]["reinicios"] = []
    aviso = await ctx.send(f"🗑️ Horarios de reinicio de **{clave_real}** eliminados.")
    asyncio.create_task(borrar_mensaje_tras(aviso, 8))

@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx: commands.Context, *, juego: str = None):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    if not juego:
        cooldown_usuario.clear()
        historial_avisos_juego.clear()
        bloqueo_juego_hasta.clear()
        aviso = await ctx.send("✅ Todos los cooldowns (de usuarios y de juegos) han sido reseteados.")
        asyncio.create_task(borrar_mensaje_tras(aviso, 5))
        return

    encontrado = None
    for k in JUEGOS.keys():
        if k.lower() == juego.lower():
            encontrado = k
            break

    if not encontrado:
        aviso = await ctx.send(f"❌ No existe ningún juego llamado **{juego}**.")
        asyncio.create_task(borrar_mensaje_tras(aviso, 5))
        return

    bloqueo_juego_hasta.pop(encontrado, None)
    historial_avisos_juego.pop(encontrado, None)
    aviso = await ctx.send(f"✅ Cooldown de **{encontrado}** reseteado.")
    asyncio.create_task(borrar_mensaje_tras(aviso, 5))

@bot.command(name="vercd")
@commands.has_permissions(administrator=True)
async def cmd_vercd(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    ahora = time.time()
    lineas = []
    for juego, fin in bloqueo_juego_hasta.items():
        if ahora < fin:
            mins, segs = divmod(int(fin - ahora), 60)
            lineas.append(f"• **{juego}**: le quedan `{mins}m {segs}s`")

    texto = "\n".join(lineas) if lineas else "No hay ningún juego bloqueado ahora mismo."
    try:
        await ctx.author.send(f"⏳ **Estado de bloqueos de juegos:**\n{texto}")
    except Exception:
        aviso = await ctx.send(f"⏳ **Estado de bloqueos:**\n{texto}")
        asyncio.create_task(borrar_mensaje_tras(aviso, 10))

@bot.command(name="ayuda")
async def cmd_ayuda(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="📘 Guía rápida de CharletaBot",
        color=0x3498DB,
    )
    embed.add_field(
        name="👥 Comandos para todos",
        value=(
            "• `ip` — Muestra los servidores destacados de FiveM, su estado y botón de conexión directa.\n"
            "• `!estado` — Consulta en vivo jugadores y cola de nuestros servidores.\n"
            "• `!reinicios` — Muestra cuánto falta para el próximo reinicio de cada servidor.\n"
            "• `jugar` — Avisa a los colegas que tengan el rol de un juego para echar partidas.\n"
            "• **➕ Crear Cueva** — Entra al canal de voz y se crea tu sala temporal con panel de control."
        ),
        inline=False,
    )
    if ctx.author.guild_permissions.administrator:
        embed.add_field(
            name="🛠️ Comandos de Administración",
            value=(
                "• `!panelroles` / `!avisoroles` — Publica o recuerda el panel de roles de juegos.\n"
                "• `!montarguias` — Crea los canales de guías y reinicios en Bienvenidos.\n"
                "• `!crearcanal [emoji] [nombre] | [texto]` — Crea un canal nuevo con tipografía `ʀᴀɴɢᴏꜱ`.\n"
                "• `!guiafivem` / `!guiavoz` — Publica las guías individuales.\n"
                "• `/ip añadir` / `/ip quitar` — Añade o quita servidores de FiveM.\n"
                "• `!reinicio añadir` / `!reinicio quitar` — Configura las horas de reinicio.\n"
                "• `!resetcd [juego opcional]` / `!vercd` — Gestiona los tiempos de espera de `jugar`.\n"
                "• `!codigo` — Exporta el archivo `.txt` actualizado con todos los cambios hechos."
            ),
            inline=False,
        )
    embed.set_footer(text="Este mensaje se borra solo en 25 segundos")
    msg = await ctx.send(embed=embed)
    asyncio.create_task(borrar_mensaje_tras(msg, 25))

# ==========================================
# COMANDO !codigo (EXCLUSIVO ROL 1472622190624116784)
# ==========================================
@bot.command(name="codigo")
async def cmd_codigo(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    tiene_rol = any(r.id == ROL_CODIGO_ID for r in ctx.author.roles)
    if not tiene_rol:
        return

    try:
        with open(__file__, "r", encoding="utf-8") as f:
            codigo_fuente = f.read()

        bloque_actualizado = (
            "# --- INICIO_SERVIDORES_CONFIG ---\n"
            f"SERVIDORES_FIVEM = {json.dumps(SERVIDORES_FIVEM, indent=4, ensure_ascii=False)}\n"
            "# --- FIN_SERVIDORES_CONFIG ---"
        )

        patron = r"# --- INICIO_SERVIDORES_CONFIG ---.*?# --- FIN_SERVIDORES_CONFIG ---"
        codigo_final = re.sub(patron, bloque_actualizado, codigo_fuente, flags=re.DOTALL)

        ruta_temp = "/tmp/bot_charletabot_actualizado.txt"
        with open(ruta_temp, "w", encoding="utf-8") as f_out:
            f_out.write(codigo_final)

        archivo_discord = discord.File(ruta_temp, filename="bot_charletabot_actualizado.txt")
        try:
            await ctx.author.send(
                "📋 Aquí tienes el código completo de **CharletaBot** actualizado con todos los servidores y reinicios que tienes activos ahora mismo:",
                file=archivo_discord,
            )
            aviso = await ctx.send(f"📩 {ctx.author.mention}, te he mandado el `.txt` actualizado por mensaje privado.")
            asyncio.create_task(borrar_mensaje_tras(aviso, 6))
        except discord.Forbidden:
            await ctx.send(
                f"📋 {ctx.author.mention}, tienes los mensajes privados cerrados, así que te dejo el archivo por aquí:",
                file=discord.File(ruta_temp, filename="bot_charletabot_actualizado.txt"),
            )
    except Exception as e:
        aviso = await ctx.send(f"❌ Error al generar el archivo de código: `{e}`")
        asyncio.create_task(borrar_mensaje_tras(aviso, 10))

# ==========================================
# ARRANQUE DEL BOT
# ==========================================
@bot.event
async def on_ready():
    if not comprobar_reinicios_loop.is_running():
        comprobar_reinicios_loop.start()
    print(f"✅ CharletaBot v13 conectado como {bot.user}")

if __name__ == "__main__":
    iniciar_web()
    token = os.environ.get("DISCORD_TOKEN") or os.environ.get("TOKEN")
    if not token:
        raise RuntimeError("Falta la variable de entorno DISCORD_TOKEN o TOKEN.")
    bot.run(token)
