import os
import re
import json
import time
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from threading import Thread
from flask import Flask
import discord
from discord.ext import commands, tasks
from discord import app_commands

# ==========================================
# SERVIDOR WEB ANTI-SUSPENSIÓN (RENDER)
# ==========================================
app = Flask('')

@app.route('/')
def home():
    return "CharletaBot v16 activo 24/7"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

# ==========================================
# CONFIGURACIÓN PRINCIPAL DEL BOT
# ==========================================
TOKEN = os.environ.get("TOKEN")
TZ_MADRID = ZoneInfo("Europe/Madrid")

CANAL_RANGOS_ID = 1476985011650691172
ROL_CODIGO_ID = 1472622190624116784

JUEGOS = {
    "FiveM": {"emoji": "🚓", "rol": 1476985696345653329, "canal": 1576186355883573478, "color": 0x00A8FF},
    "Fortnite": {"emoji": "🔫", "rol": 1476985762120466494, "canal": 1576186563652616233, "color": 0x9B59B6},
    "REPO": {"emoji": "📦", "rol": 1476985945147441234, "canal": 1576186718791401653, "color": 0xE67E22},
    "Minecraft": {"emoji": "🧱", "rol": 1476985951866847273, "canal": 1576187423681945620, "color": 0x2ECC71},
    "Valorant": {"emoji": "🎯", "rol": 1476985509787078799, "canal": 1576187070710284318, "color": 0xFF4655},
    "Phasmofobia": {"emoji": "👻", "rol": 1476985886032920707, "canal": 1576187755627548823, "color": 0x34495E},
    "Dead By Daylight": {"emoji": "🔪", "rol": 1476985598425170073, "canal": 1579660494694907934, "color": 0xC0392B},
    "LoL": {"emoji": "⚔️", "rol": 1476986107706085376, "canal": 1576187605362540635, "color": 0xF1C40F},
    "Among Us": {"emoji": "🚀", "rol": 1573324656167878708, "canal": 1573327916698439720, "color": 0xE74C3C}
}

# --- INICIO DATOS SERVIDORES ---
SERVIDORES_FIVEM = {
    "Oryzon RP": {
        "codigo": "ovj48byi",
        "connect": "connect https://evo-shield.com",
        "reinicios": ["08:00", "20:00"],
        "logo": "https://cdn.discordapp.com/attachments/1473438583279976540/1579817101764460574/image0.jpg?ex=6b1936d4&is=6b17e554&hm=52ff3d5d84a5be643637ede60068a312faa2f19ca88bbee292d1fce9ebf78c28&",
        "discord_canal": "https://discord.com/channels/1011690430477369374/1447099346502946999",
        "color": 0xFFFFFF
    },
    "Check point": {
        "codigo": "8gdxovsw",
        "connect": "connect https://evo-filter.com",
        "reinicios": ["05:00", "13:32", "15:00", "20:00"],
        "logo": "https://cdn.discordapp.com/attachments/1473438583279976540/1579816858167681114/image0.jpg?ex=6b19369a&is=6b17e51a&hm=9df6979350cbbf2a4d930921e1f675f58396de4db3fbf654f2493d655eae0082&",
        "discord_canal": "https://discord.com/channels/1101257031664549991/1383569531275837591",
        "color": 0x9B30FF
    },
    "Origen LS": {
        "codigo": "krkbr6",
        "connect": "connect krkbr6",
        "reinicios": ["08:00"],
        "logo": "https://cdn.discordapp.com/attachments/1473438583279976540/1579817597661356082/origen-icon-1024.png?ex=6b19374a&is=6b17e5ca&hm=e651d972afa1c36e192f31713b4a203e30f5f696731d5d53bf6ded9cf19a2525&",
        "discord_canal": "https://discord.com/channels/718506945031700591/1285820107020439612",
        "color": 0xE91E63
    }
}
# --- FIN DATOS SERVIDORES ---

# ==========================================
# UTILIDADES
# ==========================================
SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ ",
    "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ-"
)

def a_letra_guapa(texto: str) -> str:
    return texto.translate(SMALL_CAPS_MAP)

def es_canal_reinicios(nombre_canal: str) -> bool:
    n = nombre_canal.lower()
    return "reinicios" in n or "ʀᴇɪɴɪᴄɪᴏꜱ" in nombre_canal

def proximo_reinicio_str(horas: list, ahora_dt: datetime) -> str:
    if not horas:
        return "Sin horarios configurados"
    mejor_diff = None
    mejor_hora = None
    for h_str in horas:
        hh, mm = map(int, h_str.split(":"))
        cand = ahora_dt.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if cand <= ahora_dt:
            cand += timedelta(days=1)
        diff = cand - ahora_dt
        if mejor_diff is None or diff < mejor_diff:
            mejor_diff = diff
            mejor_hora = h_str
    total_mins = int(mejor_diff.total_seconds() // 60)
    h_rest, m_rest = divmod(total_mins, 60)
    return f"A las **{mejor_hora}** (faltan **{h_rest}h {m_rest}m**)"

def construir_botones_servidor(datos: dict) -> discord.ui.View:
    view = discord.ui.View()
    view.add_item(discord.ui.Button(
        label="🎮 Conectar directo a FiveM",
        style=discord.ButtonStyle.success,
        url=f"https://cfx.re/join/{datos['codigo']}"
    ))
    if datos.get("discord_canal"):
        view.add_item(discord.ui.Button(
            label="💬 Canal estado Discord",
            style=discord.ButtonStyle.link,
            url=datos["discord_canal"]
        ))
    view.add_item(discord.ui.Button(
        label="📊 Ver jugadores en FiveM",
        style=discord.ButtonStyle.link,
        url=f"https://servers.fivem.net/servers/detail/{datos['codigo']}"
    ))
    return view

# ==========================================
# INICIALIZACIÓN DEL BOT
# ==========================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# Control de tiempos de espera para 'jugar'
cooldown_usuario = {}
historial_avisos_juego = {}
bloqueo_juego_hasta = {}

# Control de reinicios
canal_reinicios_fijo_id = None
avisos_enviados_hoy = set()
reinicios_en_curso = {}
lotes_reinicio_pendientes = {}

# ==========================================
# VISTAS Y BOTONES PERSISTENTES (ROLES)
# ==========================================
class BotonRolJuego(discord.ui.Button):
    def __init__(self, nombre_juego: str, info: dict):
        super().__init__(
            label=nombre_juego,
            emoji=info["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{nombre_juego.lower().replace(' ', '_')}"
        )
        self.nombre_juego = nombre_juego
        self.rol_id = info["rol"]

    async def callback(self, interaction: discord.Interaction):
        rol = interaction.guild.get_role(self.rol_id)
        if not rol:
            return await interaction.response.send_message("No encuentro ese rol en el server.", ephemeral=True)
        if rol in interaction.user.roles:
            await interaction.user.remove_roles(rol)
            await interaction.response.send_message(f"❌ Te has quitado el rol de **{self.nombre_juego}**.", ephemeral=True)
        else:
            await interaction.user.add_roles(rol)
            await interaction.response.send_message(f"✅ Ya tienes el rol de **{self.nombre_juego}**. Te avisaremos cuando se monte partida.", ephemeral=True)

class PanelRolesView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for nombre, info in JUEGOS.items():
            self.add_item(BotonRolJuego(nombre, info))

# ==========================================
# MENÚS PARA 'IP' Y '!SERVIDORES'
# ==========================================
class SelectServidorIP(discord.ui.Select):
    def __init__(self):
        opciones = [
            discord.SelectOption(label=nombre, description=f"Ver conexión y estado de {nombre}", emoji="🎮")
            for nombre in SERVIDORES_FIVEM.keys()
        ]
        super().__init__(placeholder="Elige un servidor destacado...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        nombre = self.values[0]
        datos = SERVIDORES_FIVEM.get(nombre)
        if not datos:
            return await interaction.response.send_message("Servidor no encontrado.", ephemeral=True)

        ahora_dt = datetime.now(TZ_MADRID)
        prox_txt = proximo_reinicio_str(datos.get("reinicios", []), ahora_dt)
        aviso_dc = (
            f"⚠️ *Confirmad en el [canal oficial de Discord de {nombre}]({datos['discord_canal']}) que está abierto por si hay mantenimiento o incidencia.*"
            if datos.get("discord_canal")
            else "⚠️ *Confirmad en su Discord oficial si está abierto o en mantenimiento.*"
        )

        embed = discord.Embed(
            title=f"🚓 {nombre}",
            description=(
                f"**Comando F8:**
```{datos['connect']}```
"
                f"**Próximo reinicio:** {prox_txt}

"
                f"{aviso_dc}"
            ),
            color=datos.get("color", 0x00A8FF)
        )
        if datos.get("logo"):
            embed.set_thumbnail(url=datos["logo"])
        embed.set_footer(text="Este mensaje se borra solo en 20 segundos")

        await interaction.response.send_message(embed=embed, view=construir_botones_servidor(datos))
        msg = await interaction.original_response()
        await asyncio.sleep(20)
        try:
            await msg.delete()
        except Exception:
            pass

class VistaIP(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=30)
        if SERVIDORES_FIVEM:
            self.add_item(SelectServidorIP())
        self.add_item(discord.ui.Button(
            label="🌐 Buscar en la web de FiveM",
            style=discord.ButtonStyle.link,
            url="https://fivem.net"
        ))

# ==========================================
# MENÚ PARA 'JUGAR'
# ==========================================
class SelectJugar(discord.ui.Select):
    def __init__(self, autor: discord.Member):
        self.autor = autor
        opciones = [
            discord.SelectOption(label=nombre, emoji=info["emoji"], description=f"Avisar para jugar a {nombre}")
            for nombre, info in JUEGOS.items()
        ]
        super().__init__(placeholder="¿A qué le damos hoy?", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.autor.id:
            return await interaction.response.send_message("Este menú no es tuyo, escribe `jugar` en el chat para abrir el tuyo.", ephemeral=True)

        juego = self.values[0]
        info = JUEGOS[juego]
        ahora = time.time()

        rol = interaction.guild.get_role(info["rol"])
        if rol not in interaction.user.roles:
            try:
                await interaction.message.delete()
            except Exception:
                pass
            return await interaction.response.send_message(
                f"No tienes el rol de **{juego}** puesto. Pásate por <#{CANAL_RANGOS_ID}> y píllatelo primero.",
                ephemeral=True
            )

        fin_bloqueo = bloqueo_juego_hasta.get(juego, 0)
        if ahora < fin_bloqueo:
            restante = int(fin_bloqueo - ahora)
            mins, secs = divmod(restante, 60)
            try:
                await interaction.message.delete()
            except Exception:
                pass
            return await interaction.response.send_message(
                f"⏳ El aviso de **{juego}** está descansando para no saturar. Vuelve a intentarlo en **{mins}m {secs}s**.",
                ephemeral=True
            )

        ultimo_uso = cooldown_usuario.get(interaction.user.id, 0)
        if ahora - ultimo_uso < 90:
            restante = int(90 - (ahora - ultimo_uso))
            mins, secs = divmod(restante, 60)
            try:
                await interaction.message.delete()
            except Exception:
                pass
            return await interaction.response.send_message(
                f"Tranquilo fiera, espera **{mins}m {secs}s** antes de lanzar otro aviso.",
                ephemeral=True
            )

        canal_destino = interaction.guild.get_channel(info["canal"])
        if not canal_destino:
            return await interaction.response.send_message("No encuentro el canal de ese juego.", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        try:
            await interaction.message.delete()
        except Exception:
            pass

        embed = discord.Embed(
            title=f"{info['emoji']} ¡Se busca gente para {juego}!",
            description=f"**{interaction.user.display_name}** está montando partida ahora mismo.
¿Quién se apunta a echar unas?",
            color=info["color"],
            timestamp=datetime.now(TZ_MADRID)
        )
        embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
        embed.set_footer(text="CharletaBot • Entra a voz o responde por aquí")

        await canal_destino.send(content=f"<@&{info['rol']}>", embed=embed)

        cooldown_usuario[interaction.user.id] = ahora
        lista_ts = [t for t in historial_avisos_juego.get(juego, []) if ahora - t < 600]
        lista_ts.append(ahora)
        historial_avisos_juego[juego] = lista_ts

        if len(lista_ts) >= 2:
            bloqueo_juego_hasta[juego] = ahora + 600
            historial_avisos_juego[juego] = []
            aviso_bloqueo = await canal_destino.send(
                f"⏸️ Ya se han mandado 2 avisos seguidos para **{juego}**. El botón descansa **10 minutos** para no hacer spam."
            )
            asyncio.create_task(borrar_tras_tiempo(aviso_bloqueo, 600))

async def borrar_tras_tiempo(mensaje: discord.Message, segundos: int):
    await asyncio.sleep(segundos)
    try:
        await mensaje.delete()
    except Exception:
        pass

class VistaJugar(discord.ui.View):
    def __init__(self, autor: discord.Member):
        super().__init__(timeout=30)
        self.add_item(SelectJugar(autor))

# ==========================================
# PANEL DE CONTROL DE CUEVAS TEMPORALES
# ==========================================
class SelectExpulsarCueva(discord.ui.Select):
    def __init__(self, canal_voz: discord.VoiceChannel, dueno_id: int):
        self.canal_voz = canal_voz
        self.dueno_id = dueno_id
        opciones = [
            discord.SelectOption(label=m.display_name, value=str(m.id), emoji="👢")
            for m in canal_voz.members if m.id != dueno_id
        ]
        if not opciones:
            opciones = [discord.SelectOption(label="No hay nadie más en la sala", value="none")]
        super().__init__(placeholder="Expulsar a alguien de tu cueva...", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.dueno_id:
            return await interaction.response.send_message("Solo el dueño de la cueva puede tocar esto.", ephemeral=True)
        if self.values[0] == "none":
            return await interaction.response.send_message("No hay nadie para echar.", ephemeral=True)
        miembro = interaction.guild.get_member(int(self.values[0]))
        if miembro and miembro.voice and miembro.voice.channel == self.canal_voz:
            await miembro.move_to(None)
            await interaction.response.send_message(f"👢 Has sacado a **{miembro.display_name}** de tu cueva.", ephemeral=True)
        else:
            await interaction.response.send_message("Ese usuario ya no está en la sala.", ephemeral=True)

class VistaControlCueva(discord.ui.View):
    def __init__(self, canal_voz: discord.VoiceChannel, dueno_id: int):
        super().__init__(timeout=None)
        self.canal_voz = canal_voz
        self.dueno_id = dueno_id
        self.cerrada = False
        self.limites = [0, 2, 3, 4, 5, 10]
        self.idx_limite = 0

    @discord.ui.button(label="🔒 Cerrar / Abrir", style=discord.ButtonStyle.secondary)
    async def toggle_lock(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.dueno_id:
            return await interaction.response.send_message("Solo el dueño de la cueva puede cerrarla o abrirla.", ephemeral=True)
        self.cerrada = not self.cerrada
        await self.canal_voz.set_permissions(interaction.guild.default_role, connect=not self.cerrada)
        estado = "🔒 **CERRADA** (nadie más puede entrar)" if self.cerrada else "🔓 **ABIERTA** (puede entrar cualquiera)"
        await interaction.response.send_message(f"La sala ahora está {estado}.", ephemeral=True)

    @discord.ui.button(label="👥 Cambiar límite", style=discord.ButtonStyle.primary)
    async def cambiar_limite(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.dueno_id:
            return await interaction.response.send_message("Solo el dueño de la cueva puede cambiar el límite.", ephemeral=True)
        self.idx_limite = (self.idx_limite + 1) % len(self.limites)
        nuevo_lim = self.limites[self.idx_limite]
        await self.canal_voz.edit(user_limit=nuevo_lim)
        txt = "Sin límite" if nuevo_lim == 0 else f"{nuevo_lim} personas"
        await interaction.response.send_message(f"👥 Límite de la sala ajustado a: **{txt}**.", ephemeral=True)

    @discord.ui.button(label="👢 Expulsar", style=discord.ButtonStyle.danger)
    async def abrir_expulsar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.dueno_id:
            return await interaction.response.send_message("Solo el dueño de la cueva puede expulsar gente.", ephemeral=True)
        vista_exp = discord.ui.View(timeout=30)
        vista_exp.add_item(SelectExpulsarCueva(self.canal_voz, self.dueno_id))
        await interaction.response.send_message("Elige a quién quieres sacar de la sala:", view=vista_exp, ephemeral=True)

# ==========================================
# TAREA AUTOMÁTICA DE REINICIOS (30m -> 1m + FIN + SEPARADOR)
# ==========================================
@tasks.loop(seconds=15)
async def vigilar_reinicios():
    ahora_dt = datetime.now(TZ_MADRID)
    fecha_str = ahora_dt.strftime("%d/%m/%Y")
    hora_actual_str = ahora_dt.strftime("%H:%M")
    avisos_minutos = [30, 15, 5, 4, 3, 2, 1]

    canal_reinicios = None
    if canal_reinicios_fijo_id:
        canal_reinicios = bot.get_channel(canal_reinicios_fijo_id)
    if not canal_reinicios:
        for guild in bot.guilds:
            for ch in guild.text_channels:
                if es_canal_reinicios(ch.name):
                    canal_reinicios = ch
                    break
            if canal_reinicios:
                break

    if not canal_reinicios:
        return

    # 1. Comprobar cuenta atrás y hora exacta de reinicio
    for nombre_sv, datos in SERVIDORES_FIVEM.items():
        for h_str in datos.get("reinicios", []):
            try:
                hh, mm = map(int, h_str.split(":"))
                objetivo_dt = ahora_dt.replace(hour=hh, minute=mm, second=0, microsecond=0)

                # Avisos previos (30m, 15m, 5m, 4m, 3m, 2m, 1m)
                for m_aviso in avisos_minutos:
                    dt_aviso = objetivo_dt - timedelta(minutes=m_aviso)
                    if dt_aviso.strftime("%H:%M") == hora_actual_str:
                        clave = (fecha_str, h_str, m_aviso, nombre_sv)
                        if clave not in avisos_enviados_hoy:
                            avisos_enviados_hoy.add(clave)
                            embed = discord.Embed(
                                title=f"⏰ ¡Aviso de reinicio en {m_aviso} min! ({h_str})",
                                description=(
                                    f"🔸 **{nombre_sv}** se va a reiniciar en **{m_aviso} minuto{'s' if m_aviso > 1 else ''}**.

"
                                    f"*Id guardando coches, cerrando roles y preparándoos.*"
                                ),
                                color=datos.get("color", 0xFF9900),
                                timestamp=ahora_dt
                            )
                            if datos.get("logo"):
                                embed.set_thumbnail(url=datos["logo"])
                            embed.set_footer(text="Hora española (Europe/Madrid) • CharletaBot")
                            await canal_reinicios.send(embed=embed)

                # Hora exacta del reinicio (0m)
                if objetivo_dt.strftime("%H:%M") == hora_actual_str:
                    clave_zero = (fecha_str, h_str, 0, nombre_sv)
                    if clave_zero not in avisos_enviados_hoy:
                        avisos_enviados_hoy.add(clave_zero)
                        embed_now = discord.Embed(
                            title=f"🔄 ¡{nombre_sv} se está reiniciando ahora mismo! ({h_str})",
                            description="El servidor está en proceso de reinicio. En unos 3 minutos os avisaré por aquí para entrar.",
                            color=0xE74C3C,
                            timestamp=ahora_dt
                        )
                        if datos.get("logo"):
                            embed_now.set_thumbnail(url=datos["logo"])
                        embed_now.set_footer(text="Hora española (Europe/Madrid) • CharletaBot")
                        await canal_reinicios.send(embed=embed_now)

                        lote_id = f"{fecha_str}_{h_str}"
                        lotes_reinicio_pendientes.setdefault(lote_id, set()).add(nombre_sv)
                        reinicios_en_curso[f"{lote_id}_{nombre_sv}"] = {
                            "servidor": nombre_sv,
                            "hora_objetivo": h_str,
                            "fecha": fecha_str,
                            "lote_id": lote_id,
                            "inicio_ts": time.time()
                        }
            except Exception:
                continue

    # 2. A los 3 minutos (180s) avisar de fin de reinicio + link Discord + banner separador
    for key_reg, reg in list(reinicios_en_curso.items()):
        if time.time() - reg["inicio_ts"] < 180:
            continue

        del reinicios_en_curso[key_reg]
        nombre_sv = reg["servidor"]
        lote_id = reg["lote_id"]
        datos = SERVIDORES_FIVEM.get(nombre_sv, {})

        aviso_dc = (
            f"⚠️ *Confirmad en el [canal oficial de Discord de {nombre_sv}]({datos['discord_canal']}) que ya está abierto por si hubiera algún mantenimiento o incidencia técnica.*"
            if datos.get("discord_canal")
            else f"⚠️ *Confirmad en el Discord oficial de {nombre_sv} si ya está abierto o hay mantenimiento.*"
        )

        embed_on = discord.Embed(
            title=f"🟢 ¡Reinicio finalizado en {nombre_sv}! ({reg['hora_objetivo']})",
            description=(
                f"Ya debería estar levantado y listo para entrar:
"
                f"```{datos.get('connect', '')}```
"
                f"{aviso_dc}"
            ),
            color=0x2ECC71,
            timestamp=ahora_dt
        )
        if datos.get("logo"):
            embed_on.set_thumbnail(url=datos["logo"])
        embed_on.set_footer(text="¡Para dentro! • CharletaBot")

        await canal_reinicios.send(embed=embed_on, view=construir_botones_servidor(datos))

        pendientes = lotes_reinicio_pendientes.get(lote_id, set())
        pendientes.discard(nombre_sv)
        if not pendientes and lote_id in lotes_reinicio_pendientes:
            del lotes_reinicio_pendientes[lote_id]
            hora_fin_str = ahora_dt.strftime("%H:%M")
            embed_sep = discord.Embed(
                description=(
                    f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"
                    f"✅ **REINICIOS COMPLETADOS — {fecha_str} a las {hora_fin_str}**
"
                    f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                ),
                color=0x2B2D31
            )
            await canal_reinicios.send(embed=embed_sep)

@vigilar_reinicios.before_loop
async def before_vigilar():
    await bot.wait_until_ready()

# ==========================================
# EVENTOS DEL BOT
# ==========================================
@bot.event
async def on_ready():
    bot.add_view(PanelRolesView())
    if not vigilar_reinicios.is_running():
        vigilar_reinicios.start()
    try:
        await bot.tree.sync()
    except Exception as e:
        print(f"Error sincronizando slash commands: {e}")
    print(f"✅ CharletaBot v16 conectado como {bot.user}")

@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if after.channel and "crear cueva" in after.channel.name.lower():
        categoria = after.channel.category
        nueva_sala = await member.guild.create_voice_channel(
            name=f"🔊 Cueva de {member.display_name}",
            category=categoria
        )
        await member.move_to(nueva_sala)
        embed_cueva = discord.Embed(
            title=f"🔊 Cueva de {member.display_name}",
            description="Usa estos botones para controlar tu sala privada:
• **🔒 Cerrar / Abrir:** Bloquea o abre el acceso.
• **👥 Cambiar límite:** Ajusta cuánta gente cabe.
• **👢 Expulsar:** Saca a alguien de tu sala.",
            color=0x00A8FF
        )
        await nueva_sala.send(content=member.mention, embed=embed_cueva, view=VistaControlCueva(nueva_sala, member.id))

    if before.channel and before.channel.name.startswith("🔊 Cueva de ") and len(before.channel.members) == 0:
        try:
            await before.channel.delete()
        except Exception:
            pass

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
        embed = discord.Embed(
            title="🚓 Servidores Destacados de FiveM",
            description="Elige un servidor en el desplegable para ver su `connect`, entrar directo o abrir su canal oficial:",
            color=0x00A8FF
        )
        return await message.channel.send(embed=embed, view=VistaIP())

    if contenido == "jugar":
        try:
            await message.delete()
        except Exception:
            pass
        embed = discord.Embed(
            title="🎮 ¿A qué le damos hoy?",
            description="Elige el juego en el menú desplegable para avisar a la gente que tenga ese rol:",
            color=0x2ECC71
        )
        return await message.channel.send(embed=embed, view=VistaJugar(message.author))

    if contenido in ["servidores", "estado"]:
        return await cmd_servidores(await bot.get_context(message))

    if contenido == "reinicios":
        return await cmd_reinicios(await bot.get_context(message))

    await bot.process_commands(message)

# ==========================================
# COMANDOS DE USUARIO Y ADMINISTRACIÓN
# ==========================================
@bot.command(name="servidores", aliases=["estado"])
async def cmd_servidores(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ahora_dt = datetime.now(TZ_MADRID)
    embed = discord.Embed(
        title="🚓 Servidores Destacados — Info y Horarios",
        description="Aquí tienes los comandos F8, próximos reinicios y enlaces oficiales de estado:",
        color=0x00A8FF,
        timestamp=ahora_dt
    )
    for nombre_sv, datos in SERVIDORES_FIVEM.items():
        prox = proximo_reinicio_str(datos.get("reinicios", []), ahora_dt)
        dc_link = f"[Canal de estado en Discord]({datos['discord_canal']})" if datos.get("discord_canal") else "Sin enlace Discord"
        fivem_link = f"[Ficha FiveM](https://servers.fivem.net/servers/detail/{datos['codigo']})"
        embed.add_field(
            name=f"🔹 {nombre_sv}",
            value=(
                f"**F8:** `{datos['connect']}`
"
                f"**Próximo reinicio:** {prox}
"
                f"**Comprobar estado:** {dc_link} • {fivem_link}"
            ),
            inline=False
        )
    embed.set_footer(text="Se borra automáticamente en 25 segundos")
    msg = await ctx.send(embed=embed)
    await asyncio.sleep(25)
    try:
        await msg.delete()
    except Exception:
        pass

@bot.command(name="reinicios")
async def cmd_reinicios(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ahora_dt = datetime.now(TZ_MADRID)
    embed = discord.Embed(
        title="⏰ Próximos reinicios de FiveM",
        description="Cuenta atrás calculada en hora española (`Europe/Madrid`):",
        color=0x00B0F4,
        timestamp=ahora_dt
    )
    for nombre_sv, datos in SERVIDORES_FIVEM.items():
        horas = datos.get("reinicios", [])
        prox = proximo_reinicio_str(horas, ahora_dt)
        horas_txt = ", ".join(horas) if horas else "Ninguno"
        embed.add_field(
            name=f"🔹 {nombre_sv}",
            value=f"{prox}
*Horarios fijos: {horas_txt}*",
            inline=False
        )

    embed.set_footer(text="Este mensaje se borra solo en 15 segundos")
    msg = await ctx.send(embed=embed)
    await asyncio.sleep(15)
    try:
        await msg.delete()
    except Exception:
        pass

@bot.command(name="canalreinicios")
@commands.has_permissions(administrator=True)
async def cmd_canalreinicios(ctx: commands.Context):
    global canal_reinicios_fijo_id
    try:
        await ctx.message.delete()
    except Exception:
        pass
    canal_reinicios_fijo_id = ctx.channel.id
    aviso = await ctx.send(f"✅ Este canal ({ctx.channel.mention}) queda fijado para recibir todos los avisos de reinicios.")
    await borrar_tras_tiempo(aviso, 6)

@bot.command(name="panelroles")
@commands.has_permissions(administrator=True)
async def cmd_panelroles(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="🎮 Elige tus juegos para recibir avisos",
        description=(
            "Pulsa en los botones de abajo para ponerte o quitarte el rol de cada juego.

"
            "**¿Cómo buscar gente para jugar?**
"
            "• Escribe **`jugar`** en cualquier chat normal y elige el juego en el menú.
"
            "• El bot avisará automáticamente a toda la gente que tenga ese rol en su canal."
        ),
        color=0x5865F2
    )
    await ctx.send(embed=embed, view=PanelRolesView())

@bot.command(name="avisoroles")
@commands.has_permissions(administrator=True)
async def cmd_avisoroles(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ctx.send(f"@everyone acordaos de darle a los botones en <#{CANAL_RANGOS_ID}> para estar atentos cuando alguien quiera jugar a algo.")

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
            "• Escribe **`ip`** en el chat para ver nuestros servidores destacados, copiar el `connect` para el F8 o entrar directo con el botón verde.
"
            "• Escribe **`!servidores`** para ver todos los servidores, sus horarios y los enlaces a sus canales oficiales de Discord.
"
            "• Escribe **`!reinicios`** para saber exactamente cuánto falta para el próximo reinicio.
"
            "• *(Admins)* Podéis meter o quitar servidores de la lista con **`/ip añadir`** y **`/ip quitar`**."
        ),
        color=0x00A8FF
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
            "• Entra al canal **➕ Crear Cueva** y el bot te montará una sala privada con tu nombre al momento.
"
            "• Abre el chat de texto de tu propia cueva y tendrás un panel con botones para **🔒 cerrar o abrir** la sala, **👥 poner límite de gente** o **👢 echar a alguien** si hace falta.
"
            "• Cuando salgáis todos, la sala se borra sola."
        ),
        color=0x9B59B6
    )
    await ctx.send(embed=embed)

@bot.command(name="montarguias")
@commands.has_permissions(administrator=True)
async def cmd_montarguias(ctx: commands.Context):
    global canal_reinicios_fijo_id
    try:
        await ctx.message.delete()
    except Exception:
        pass
    canal_rangos = ctx.guild.get_channel(CANAL_RANGOS_ID)
    categoria = canal_rangos.category if canal_rangos else ctx.channel.category

    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
    }

    canales_a_crear = [
        ("📖・" + a_letra_guapa("guia-juegos"), discord.Embed(
            title="🎮 ¿Cómo buscar gente para echar unas partidas?",
            description=(
                f"1. Pásate por <#{CANAL_RANGOS_ID}> y ponte los roles de los juegos a los que sueles darle.
"
                "2. Escribe **`jugar`** en cualquier chat normal y elige el juego en el menú.
"
                "3. El bot avisará automáticamente a toda la gente que tenga ese rol en su canal correspondiente.

"
                "*(Para no saturar el server, si se mandan 2 avisos seguidos de un mismo juego, el botón descansa 10 minutillos).*"
            ),
            color=0x2ECC71
        )),
        ("🚓・" + a_letra_guapa("guia-fivem"), discord.Embed(
            title="🚓 Todo sobre nuestros servidores de FiveM",
            description=(
                "• Escribe **`ip`** en el chat para ver nuestros servidores destacados, copiar el `connect` para el F8 o entrar directo con el botón verde.
"
                "• Escribe **`!servidores`** para ver todos los servidores, sus horarios y sus canales oficiales de estado.
"
                "• Escribe **`!reinicios`** para saber exactamente cuánto falta para el próximo reinicio.
"
                "• *(Admins)* Podéis meter o quitar servidores de la lista con **`/ip añadir`** y **`/ip quitar`**."
            ),
            color=0x00A8FF
        )),
        ("🔊・" + a_letra_guapa("guia-voz"), discord.Embed(
            title="🔊 Crea tu propia sala de voz al instante",
            description=(
                "• Entra al canal **➕ Crear Cueva** y el bot te montará una sala privada con tu nombre al momento.
"
                "• Abre el chat de texto de tu propia cueva y tendrás un panel con botones para **🔒 cerrar o abrir** la sala, **👥 poner límite de gente** o **👢 echar a alguien** si hace falta.
"
                "• Cuando salgáis todos, la sala se borra sola."
            ),
            color=0x9B59B6
        )),
        ("⏰・" + a_letra_guapa("reinicios-fivem"), discord.Embed(
            title="⏰ Canal automático de reinicios FiveM",
            description="Aquí llegarán avisos automáticos a los **30m, 15m, 5m, 4m, 3m, 2m y 1m** antes de cada reinicio, el aviso cuando finalice y el enlace directo al Discord oficial de cada servidor.",
            color=0xFF9900
        ))
    ]

    existentes = {c.name: c for c in ctx.guild.text_channels}
    creados = []
    for nombre_canal, emb in canales_a_crear:
        if nombre_canal not in existentes:
            nuevo = await ctx.guild.create_text_channel(name=nombre_canal, category=categoria, overwrites=overwrites)
            await nuevo.send(embed=emb)
            creados.append(nuevo.mention)
            if es_canal_reinicios(nombre_canal):
                canal_reinicios_fijo_id = nuevo.id
        else:
            if es_canal_reinicios(nombre_canal):
                canal_reinicios_fijo_id = existentes[nombre_canal].id

    resumen = f"✅ Canales creados: {', '.join(creados)}" if creados else "ℹ️ Todos esos canales ya estaban creados."
    aviso = await ctx.send(resumen)
    await borrar_tras_tiempo(aviso, 6)

@bot.command(name="crearcanal")
@commands.has_permissions(administrator=True)
async def cmd_crearcanal(ctx: commands.Context, *, argumentos: str):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    partes = [p.strip() for p in argumentos.split("|", 1)]
    cabecera = partes[0]
    mensaje_inicial = partes[1] if len(partes) > 1 else None

    tokens = cabecera.split(" ", 1)
    if len(tokens) == 2 and not tokens[0].isalnum():
        nombre_final = f"{tokens[0]}・{a_letra_guapa(tokens[1])}"
    else:
        nombre_final = a_letra_guapa(cabecera)

    canal_rangos = ctx.guild.get_channel(CANAL_RANGOS_ID)
    categoria = canal_rangos.category if canal_rangos else ctx.channel.category
    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
    }
    nuevo = await ctx.guild.create_text_channel(name=nombre_final, category=categoria, overwrites=overwrites)
    if mensaje_inicial:
        await nuevo.send(embed=discord.Embed(description=mensaje_inicial, color=0x00A8FF))

    aviso = await ctx.send(f"✅ Canal creado: {nuevo.mention}")
    await borrar_tras_tiempo(aviso, 5)

@bot.command(name="reinicio")
@commands.has_permissions(administrator=True)
async def cmd_reinicio(ctx: commands.Context, accion: str, *, resto: str):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    accion = accion.lower()
    if accion == "añadir":
        horas = re.findall(r"\b\d{1,2}:\d{2}\b", resto)
        urls = re.findall(r"https?://\S+", resto)
        nombre_sv = re.sub(r"\b\d{1,2}:\d{2}\b|https?://\S+", "", resto).strip()

        clave_real = next((k for k in SERVIDORES_FIVEM if k.lower() == nombre_sv.lower()), nombre_sv)
        if clave_real not in SERVIDORES_FIVEM:
            aviso = await ctx.send(f"❌ No encuentro el servidor **{nombre_sv}** en destacados. Añádelo primero con `/ip añadir`.")
            return await borrar_tras_tiempo(aviso, 6)

        SERVIDORES_FIVEM[clave_real]["reinicios"] = [h.zfill(5) for h in horas]
        for u in urls:
            if "discord.com/channels" in u:
                SERVIDORES_FIVEM[clave_real]["discord_canal"] = u
            else:
                SERVIDORES_FIVEM[clave_real]["logo"] = u

        aviso = await ctx.send(f"✅ Reinicios de **{clave_real}** actualizados a: `{', '.join(SERVIDORES_FIVEM[clave_real]['reinicios'])}`")
        await borrar_tras_tiempo(aviso, 6)

    elif accion == "quitar":
        clave_real = next((k for k in SERVIDORES_FIVEM if k.lower() == resto.strip().lower()), None)
        if clave_real:
            SERVIDORES_FIVEM[clave_real]["reinicios"] = []
            aviso = await ctx.send(f"🗑️ Reinicios eliminados para **{clave_real}**.")
        else:
            aviso = await ctx.send(f"❌ No encuentro el servidor **{resto.strip()}**.")
        await borrar_tras_tiempo(aviso, 6)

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
        aviso = await ctx.send("✅ Todos los cooldowns (usuarios y juegos) han sido reseteados.")
    else:
        clave = next((j for j in JUEGOS if j.lower() == juego.strip().lower()), None)
        if clave:
            historial_avisos_juego.pop(clave, None)
            bloqueo_juego_hasta.pop(clave, None)
            aviso = await ctx.send(f"✅ Cooldown reseteado para **{clave}**.")
        else:
            aviso = await ctx.send(f"❌ No existe el juego **{juego}**.")
    await borrar_tras_tiempo(aviso, 5)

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
            mins, secs = divmod(int(fin - ahora), 60)
            lineas.append(f"• **{juego}**: bloqueado ({mins}m {secs}s restantes)")
    texto = "\n".join(lineas) if lineas else "✅ No hay ningún juego bloqueado ahora mismo."
    try:
        await ctx.author.send(f"📊 **Estado actual de cooldowns:**\n{texto}")
    except Exception:
        aviso = await ctx.send(texto)
        await borrar_tras_tiempo(aviso, 8)

@bot.command(name="ayuda")
async def cmd_ayuda(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(title="📖 Comandos de CharletaBot", color=0x5865F2)
    embed.add_field(
        name="👥 Comandos para todos",
        value=(
            "• **`ip`** — Ver servidores destacados de FiveM y entrar directo.
"
            "• **`!servidores`** — Info completa, próximos reinicios y enlaces de estado.
"
            "• **`!reinicios`** — Ver cuánto falta para el próximo reinicio.
"
            "• **`jugar`** — Avisar a la gente con rol para echar partidas."
        ),
        inline=False
    )
    if ctx.author.guild_permissions.administrator:
        embed.add_field(
            name="🛠️ Comandos de Administración",
            value=(
                "• **`!panelroles`** / **`!avisoroles`** — Gestión del panel de roles.
"
                "• **`!montarguias`** / **`!crearcanal`** — Crear canales con letra `ʀᴀɴɢᴏꜱ`.
"
                "• **`!canalreinicios`** — Fijar el canal actual para los avisos de reinicio.
"
                "• **`!guiafivem`** / **`!guiavoz`** — Publicar guías rápidas.
"
                "• **`/ip añadir`** / **`/ip quitar`** — Gestionar servidores FiveM.
"
                "• **`!reinicio añadir`** / **`!reinicio quitar`** — Configurar horas de reinicio.
"
                "• **`!resetcd`** / **`!vercd`** — Controlar tiempos de espera.
"
                "• **`!codigo`** — Exportar el código actualizado en `.txt`."
            ),
            inline=False
        )
    aviso = await ctx.send(embed=embed)
    await borrar_tras_tiempo(aviso, 20)

@bot.command(name="codigo")
async def cmd_codigo(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    if not any(r.id == ROL_CODIGO_ID for r in ctx.author.roles):
        return

    with open(__file__, "r", encoding="utf-8") as f:
        codigo_actual = f.read()

    nuevo_bloque = f"# --- INICIO DATOS SERVIDORES ---\nSERVIDORES_FIVEM = {json.dumps(SERVIDORES_FIVEM, indent=4, ensure_ascii=False)}\n# --- FIN DATOS SERVIDORES ---"
    codigo_actualizado = re.sub(
        r"# --- INICIO DATOS SERVIDORES ---.*?# --- FIN DATOS SERVIDORES ---",
        nuevo_bloque,
        codigo_actual,
        flags=re.DOTALL
    )

    ruta_tmp = "/tmp/bot_charletabot_actualizado.txt"
    with open(ruta_tmp, "w", encoding="utf-8") as f:
        f.write(codigo_actualizado)

    archivo_discord = discord.File(ruta_tmp, filename="bot_charletabot_actualizado.txt")
    try:
        await ctx.author.send("📦 Aquí tienes el código completo actualizado con todos los cambios hechos desde Discord:", file=archivo_discord)
    except Exception:
        await ctx.send(f"{ctx.author.mention} tienes los mensajes privados cerrados, te lo dejo por aquí:", file=discord.File(ruta_tmp, filename="bot_charletabot_actualizado.txt"))

# ==========================================
# SLASH COMMANDS (/ip añadir y /ip quitar)
# ==========================================
ip_group = app_commands.Group(name="ip", description="Gestionar servidores destacados de FiveM")

@ip_group.command(name="añadir", description="Añade un servidor de FiveM a la lista destacada")
@app_commands.checks.has_permissions(administrator=True)
async def ip_anadir(interaction: discord.Interaction, nombre: str, enlace_fivem: str, discord_canal_url: str = "", logo_url: str = ""):
    match = re.search(r"(?:detail/|join/)([a-zA-Z0-9]+)", enlace_fivem)
    codigo = match.group(1) if match else enlace_fivem.strip().split("/")[-1]
    connect_cmd = f"connect {codigo}"

    SERVIDORES_FIVEM[nombre] = {
        "codigo": codigo,
        "connect": connect_cmd,
        "reinicios": SERVIDORES_FIVEM.get(nombre, {}).get("reinicios", []),
        "logo": logo_url.strip(),
        "discord_canal": discord_canal_url.strip(),
        "color": 0x00A8FF
    }
    await interaction.response.send_message(f"✅ Servidor **{nombre}** añadido con `{connect_cmd}` (código `{codigo}`).", ephemeral=True)

@ip_group.command(name="quitar", description="Quita un servidor de la lista destacada")
@app_commands.checks.has_permissions(administrator=True)
async def ip_quitar(interaction: discord.Interaction, nombre: str):
    clave = next((k for k in SERVIDORES_FIVEM if k.lower() == nombre.strip().lower()), None)
    if clave:
        del SERVIDORES_FIVEM[clave]
        await interaction.response.send_message(f"🗑️ Servidor **{clave}** eliminado.", ephemeral=True)
    else:
        await interaction.response.send_message(f"❌ No encuentro ningún servidor llamado **{nombre}**.", ephemeral=True)

bot.tree.add_command(ip_group)

# ==========================================
# ARRANQUE
# ==========================================
if __name__ == "__main__":
    keep_alive()
    if TOKEN:
        bot.run(TOKEN)
    else:
        print("❌ ERROR: No se encontró la variable de entorno TOKEN.")
