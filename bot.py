import os
import sys
import re
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error
import threading
import discord
from discord.ext import commands
from flask import Flask

sys.stdout.reconfigure(line_buffering=True)

ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743

# ==========================================
# SERVIDOR WEB KEEP-ALIVE (RENDER)
# ==========================================
app = Flask(__name__)

@app.route("/")
@app.route("/health")
def home():
    return "CharletaBot limpio activo 24/7", 200

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_flask, daemon=True).start()

# ==========================================
# CONFIGURACION Y DATOS DEL SERVIDOR
# ==========================================
CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
CANAL_GUIA_JUEGOS_ID = 1477019796787957810
CANAL_GUIA_FIVEM_ID = 1477019799489085511
CANAL_GUIA_VOZ_ID = 1477019803389821038

SERVIDORES_FIVEM = {
    "Oryzon RP": {
        "cfx_id": "ovj48byi",
        "url": "https://cfx.re/join/ovj48byi",
        "url_join": "https://cfx.re/join/ovj48byi",
        "connect": "connect ovj48byi.filter.evo-shield.com",
        "reinicios": ["06:00", "14:00", "22:00"],
        "logo": None,
        "color": 0x9B59B6,
    },
    "Check point": {
        "cfx_id": "8gdxovsw",
        "url": "https://cfx.re/join/8gdxovsw",
        "url_join": "https://cfx.re/join/8gdxovsw",
        "connect": "connect 8gdxovsw.filter.evo-filter.com",
        "reinicios": ["05:00", "13:15", "21:00"],
        "logo": None,
        "color": 0xE74C3C,
    },
    "Origen LS": {
        "cfx_id": "p6k99m",
        "url": "https://cfx.re/join/p6k99m",
        "url_join": "https://cfx.re/join/p6k99m",
        "connect": "connect cfx.re/join/p6k99m",
        "reinicios": ["06:00", "15:00", "00:00"],
        "logo": None,
        "color": 0xF1C40F,
    },
}

JUEGOS = {
    "valorant": {
        "nombre": "Valorant",
        "rol": "Valorant",
        "canal": "valorant",
        "emoji": "🎯",
        "color": 0xFF4655,
    },
    "lol": {
        "nombre": "League of Legends",
        "rol": "LoL",
        "canal": "lol",
        "emoji": "⚔️",
        "color": 0x0AC8B9,
    },
    "fivem": {
        "nombre": "FiveM",
        "rol": "FiveM",
        "canal": "fivem",
        "emoji": "🚔",
        "color": 0xF39C12,
    },
    "cs2": {
        "nombre": "CS2",
        "rol": "CS2",
        "canal": "cs2",
        "emoji": "💣",
        "color": 0xDE9B35,
    },
    "fortnite": {
        "nombre": "Fortnite",
        "rol": "Fortnite",
        "canal": "fortnite",
        "emoji": "🪂",
        "color": 0x3498DB,
    },
    "minecraft": {
        "nombre": "Minecraft",
        "rol": "Minecraft",
        "canal": "minecraft",
        "emoji": "⛏️",
        "color": 0x2ECC71,
    },
    "rocket": {
        "nombre": "Rocket League",
        "rol": "Rocket League",
        "canal": "rocket-league",
        "emoji": "🚗",
        "color": 0x2980B9,
    },
    "among": {
        "nombre": "Among Us",
        "rol": "Among Us",
        "canal": "among-us",
        "emoji": "🔪",
        "color": 0xE74C3C,
    },
    "repo": {
        "nombre": "R.E.P.O.",
        "rol": "REPO",
        "canal": "repo",
        "emoji": "🤖",
        "color": 0x9B59B6,
    },
}

ALIASES_JUEGOS = {
    "val": "valorant",
    "valo": "valorant",
    "valorant": "valorant",
    "lol": "lol",
    "league": "lol",
    "gta": "fivem",
    "fivem": "fivem",
    "rp": "fivem",
    "cs": "cs2",
    "cs2": "cs2",
    "counter": "cs2",
    "fort": "fortnite",
    "fortnite": "fortnite",
    "mc": "minecraft",
    "mine": "minecraft",
    "minecraft": "minecraft",
    "rl": "rocket",
    "rocket": "rocket",
    "among": "among",
    "amongus": "among",
    "repo": "repo",
}

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}
AVISOS_JUEGO_CONTADOR = {}
CUEVAS_ACTIVAS = {}

# ==========================================
# INICIALIZACION DEL BOT
# ==========================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# ==========================================
# FUNCIONES AUXILIARES FIVEM
# ==========================================
def consultar_servidor_fivem(cfx_id: str):
    if not cfx_id:
        return {"online": False}
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            data = raw.get("Data", {})
            clients = data.get("clients", 0)
            max_clients = data.get("sv_maxclients", 0)
            hostname = re.sub(r"\^[0-9]", "", data.get("hostname", ""))
            vars_dict = data.get("vars", {})
            cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
            return {
                "online": True,
                "jugadores": clients,
                "max": max_clients,
                "cola": cola,
                "hostname": hostname,
            }
    except Exception:
        return {"online": False}

def calcular_proximo_reinicio(lista_horas):
    if not lista_horas:
        return "Sin reinicios programados"
    ahora = datetime.datetime.now(ZONA_ES)
    candidatos = []
    for h_str in lista_horas:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += datetime.timedelta(days=1)
            candidatos.append((dt, h_str.strip()))
        except Exception:
            continue
    if not candidatos:
        return "Sin reinicios programados"
    candidatos.sort(key=lambda x: x[0])
    dt_prox, hora_txt = candidatos[0]
    diff = dt_prox - ahora
    total_min = int(diff.total_seconds() // 60)
    horas = total_min // 60
    mins = total_min % 60
    return f"`{hora_txt}` (en **{horas}h {mins}m**)"

def construir_embed_servidor(nombre: str, info: dict, datos_vivo: dict):
    color = info.get("color") or 0x2ECC71
    connect_cmd = info.get("connect", "")
    reinicios = info.get("reinicios", [])
    prox = calcular_proximo_reinicio(reinicios)

    embed = discord.Embed(
        title=f"🚔 {nombre.upper()}",
        color=color,
        timestamp=datetime.datetime.now(datetime.timezone.utc),
    )

    if datos_vivo.get("online"):
        estado_txt = f"🟢 **Online** (`{datos_vivo['jugadores']}/{datos_vivo['max']}` jugadores)"
        if str(datos_vivo.get("cola", "0")) not in ("0", "", "None"):
            estado_txt += f" • Cola: `{datos_vivo['cola']}`"
    else:
        estado_txt = "🔴 **Offline / Sin respuesta API**"

    embed.add_field(name="📡 Estado en vivo", value=estado_txt, inline=False)
    embed.add_field(name="📋 Comando F8", value=f"```\n{connect_cmd}\n```", inline=False)
    embed.add_field(name="⏰ Próximo reinicio", value=prox, inline=False)

    if info.get("logo"):
        embed.set_thumbnail(url=info["logo"])
    embed.set_footer(text="CHARLETA⭐ • FiveM Live")
    return embed

# ==========================================
# VISTAS Y DESPLEGABLES FIVEM
# ==========================================
class SelectServidoresIP(discord.ui.Select):
    def __init__(self, author_id: int):
        self.author_id = author_id
        options = []
        for nombre in SERVIDORES_FIVEM.keys():
            options.append(discord.SelectOption(label=nombre, value=nombre, emoji="🎮"))
        super().__init__(placeholder="Elige un servidor de FiveM...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Este menú no es tuyo. Escribe `ip` para abrir el tuyo.", ephemeral=True)
            return

        nombre = self.values[0]
        info = SERVIDORES_FIVEM.get(nombre)
        if not info:
            await interaction.response.send_message("❌ Ese servidor ya no está disponible.", ephemeral=True)
            return

        await interaction.response.defer()
        datos_vivo = await asyncio.to_thread(consultar_servidor_fivem, info.get("cfx_id", ""))
        embed = construir_embed_servidor(nombre, info, datos_vivo)

        view = discord.ui.View()
        url_join = info.get("url") or info.get("url_join") or ""
        if url_join.startswith("http"):
            view.add_item(discord.ui.Button(label=f"Conectar a {nombre}", url=url_join, style=discord.ButtonStyle.link, emoji="🚀"))

        await interaction.edit_original_response(content=None, embed=embed, view=view)

class ViewMenuIP(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=60)
        self.add_item(SelectServidoresIP(author_id))

# ==========================================
# VISTAS DE ROLES DE JUEGOS
# ==========================================
class RolesJuegosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for key, data in JUEGOS.items():
            btn = discord.ui.Button(
                label=data["nombre"],
                emoji=data["emoji"],
                style=discord.ButtonStyle.secondary,
                custom_id=f"rol_juego_{key}",
            )
            btn.callback = self._crear_callback(key)
            self.add_item(btn)

    def _crear_callback(self, key: str):
        async def callback(interaction: discord.Interaction):
            guild = interaction.guild
            member = interaction.user
            if not guild or not isinstance(member, discord.Member):
                return
            data = JUEGOS[key]
            rol = discord.utils.get(guild.roles, name=data["rol"])
            if rol is None:
                rol = await guild.create_role(name=data["rol"], color=discord.Color(data["color"]), mentionable=True)

            if rol in member.roles:
                await member.remove_roles(rol)
                await interaction.response.send_message(f"❌ Te has quitado el rol **{data['nombre']}**.", ephemeral=True)
            else:
                await member.add_roles(rol)
                await interaction.response.send_message(f"✅ Te has puesto el rol **{data['nombre']}**.", ephemeral=True)
        return callback

# ==========================================
# CONTROL DE CUEVAS DE VOZ TEMPORALES
# ==========================================
class ControlCuevaView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _es_dueno(self, interaction: discord.Interaction):
        canal = interaction.channel
        if not isinstance(canal, discord.VoiceChannel):
            return False
        dueno_id = CUEVAS_ACTIVAS.get(canal.id)
        return interaction.user.id == dueno_id or interaction.user.guild_permissions.administrator

    @discord.ui.button(label="Cerrar / Abrir", emoji="🔒", style=discord.ButtonStyle.secondary, custom_id="cueva_toggle_lock")
    async def toggle_lock(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de esta cueva puede gestionarla.", ephemeral=True)
            return
        canal = interaction.channel
        ow = canal.overwrites_for(interaction.guild.default_role)
        cerrado = ow.connect is False
        await canal.set_permissions(interaction.guild.default_role, connect=True if cerrado else False)
        estado = "🔓 **abierta** para todos" if cerrado else "🔒 **cerrada**"
        await interaction.response.send_message(f"Cueva {estado}.", ephemeral=True)

    @discord.ui.button(label="Límite +1", emoji="➕", style=discord.ButtonStyle.primary, custom_id="cueva_limit_plus")
    async def limit_plus(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de esta cueva puede gestionarla.", ephemeral=True)
            return
        canal = interaction.channel
        nuevo = min(99, (canal.user_limit or 0) + 1)
        await canal.edit(user_limit=nuevo)
        await interaction.response.send_message(f"👥 Límite ajustado a **{nuevo}** personas.", ephemeral=True)

    @discord.ui.button(label="Límite -1", emoji="➖", style=discord.ButtonStyle.primary, custom_id="cueva_limit_minus")
    async def limit_minus(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de esta cueva puede gestionarla.", ephemeral=True)
            return
        canal = interaction.channel
        nuevo = max(0, (canal.user_limit or 1) - 1)
        await canal.edit(user_limit=nuevo)
        txt = "sin límite" if nuevo == 0 else f"**{nuevo}** personas"
        await interaction.response.send_message(f"👥 Límite ajustado a {txt}.", ephemeral=True)

@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if after.channel and "crear cueva" in after.channel.name.lower():
        guild = member.guild
        cat = after.channel.category
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
            member: discord.PermissionOverwrite(manage_channels=True, move_members=True, connect=True),
        }
        nueva = await guild.create_voice_channel(
            name=f"🔊 Cueva de {member.display_name}",
            category=cat,
            overwrites=overwrites,
        )
        CUEVAS_ACTIVAS[nueva.id] = member.id
        try:
            await member.move_to(nueva)
            embed = discord.Embed(
                title=f"🔊 Cueva de {member.display_name}",
                description="Usa los botones de abajo para abrir/cerrar tu sala o ajustar el límite de personas.",
                color=0x5865F2,
            )
            await nueva.send(embed=embed, view=ControlCuevaView())
        except Exception:
            pass

    if before.channel and before.channel.id in CUEVAS_ACTIVAS:
        if len(before.channel.members) == 0:
            CUEVAS_ACTIVAS.pop(before.channel.id, None)
            try:
                await before.channel.delete(reason="Cueva temporal vacía")
            except Exception:
                pass

# ==========================================
# EVENTOS Y COMANDOS PRINCIPALES
# ==========================================
@bot.event
async def on_ready():
    bot.add_view(RolesJuegosView())
    bot.add_view(ControlCuevaView())
    print(f"✅ CharletaBot conectado como {bot.user}")

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = (message.content or "").strip()

    # ==========================================
    # COMANDO PRIVADO !suspense (SOLO MD DE OWNER_ID)
    # ==========================================
    if message.guild is None:
        if message.author.id == OWNER_ID and contenido.lower() == "!suspense":
            quitado_en = []
            for g in bot.guilds:
                m = g.get_member(OWNER_ID)
                if m is None:
                    try:
                        m = await g.fetch_member(OWNER_ID)
                    except Exception:
                        m = None
                if m and m.is_timed_out():
                    try:
                        await m.timeout(None, reason="Comando privado !suspense")
                        quitado_en.append(g.name)
                    except Exception as e:
                        await message.channel.send(f"❌ No pude quitarte el aislamiento en **{g.name}**: `{e}`")
                        return
            if quitado_en:
                await message.channel.send(f"✅ Aislamiento quitado en **{', '.join(quitado_en)}**.")
            else:
                await message.channel.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")
        return

    # Comando rápido: ip
    if contenido.lower() == "ip":
        try:
            await message.delete()
        except Exception:
            pass
        if not SERVIDORES_FIVEM:
            await message.channel.send("❌ No hay servidores configurados.", delete_after=6)
            return
        embed = discord.Embed(
            title="🌐 CONEXIÓN DIRECTA FIVEM",
            description="Selecciona un servidor en el menú desplegable para ver su estado en vivo, jugadores y botón de conexión.",
            color=0x3498DB,
        )
        await message.channel.send(embed=embed, view=ViewMenuIP(message.author.id))
        return

    # Comando rápido: jugar <juego>
    if contenido.lower().startswith("jugar "):
        partes = contenido.split(maxsplit=1)
        if len(partes) == 2:
            raw_juego = partes[1].strip().lower()
            clave = ALIASES_JUEGOS.get(raw_juego)
            if clave and clave in JUEGOS:
                try:
                    await message.delete()
                except Exception:
                    pass
                await gestionar_aviso_jugar(message, clave)
                return

    await bot.process_commands(message)

async def gestionar_aviso_jugar(message: discord.Message, clave_juego: str):
    guild = message.guild
    member = message.author
    data = JUEGOS[clave_juego]
    ahora = datetime.datetime.now().timestamp()

    rol = discord.utils.get(guild.roles, name=data["rol"])
    if not rol or rol not in member.roles:
        await message.channel.send(
            f"❌ {member.mention}, necesitas tener el rol **{data['nombre']}** en `#rangos` para avisar.",
            delete_after=6,
        )
        return

    cd_user = COOLDOWN_USUARIO.get(member.id, 0)
    if ahora < cd_user:
        restante = int(cd_user - ahora)
        await message.channel.send(
            f"⏳ {member.mention}, espera **{restante}s** antes de volver a lanzar un aviso.",
            delete_after=5,
        )
        return

    cd_game = COOLDOWN_JUEGO.get(clave_juego, 0)
    if ahora < cd_game:
        restante = int(cd_game - ahora)
        mins, segs = divmod(restante, 60)
        await message.channel.send(
            f"⏳ Ya se avisó hace poco para **{data['nombre']}**. Espera **{mins}m {segs}s**.",
            delete_after=6,
        )
        return

    canal_destino = discord.utils.get(guild.text_channels, name=data["canal"]) or message.channel

    COOLDOWN_USUARIO[member.id] = ahora + 90
    cont = AVISOS_JUEGO_CONTADOR.get(clave_juego, 0) + 1
    if cont >= 2:
        COOLDOWN_JUEGO[clave_juego] = ahora + 600
        AVISOS_JUEGO_CONTADOR[clave_juego] = 0
    else:
        AVISOS_JUEGO_CONTADOR[clave_juego] = cont

    embed = discord.Embed(
        title=f"{data['emoji']} ¡SE BUSCA GENTE PARA {data['nombre'].upper()}!",
        description=f"{member.mention} está buscando gente para jugar a **{data['nombre']}**.\n¡Entra a voz o responde por aquí!",
        color=data["color"],
        timestamp=datetime.datetime.now(datetime.timezone.utc),
    )
    if member.display_avatar:
        embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text="CHARLETA⭐ • Matchmaking")

    await canal_destino.send(content=rol.mention, embed=embed)

@bot.command(name="estado")
async def cmd_estado(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="📊 ESTADO EN VIVO - SERVIDORES FIVEM",
        color=0x2ECC71,
        timestamp=datetime.datetime.now(datetime.timezone.utc),
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        datos = await asyncio.to_thread(consultar_servidor_fivem, info.get("cfx_id", ""))
        if datos.get("online"):
            val = f"🟢 Online: `{datos['jugadores']}/{datos['max']}` jugadores (Cola: `{datos['cola']}`)"
        else:
            val = "🔴 Offline / Sin respuesta"
        embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)
    await ctx.send(embed=embed)

@bot.command(name="reinicios")
async def cmd_reinicios(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="⏰ PRÓXIMOS REINICIOS FIVEM",
        description="Hora oficial española (`Europe/Madrid`).",
        color=0xF1C40F,
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        reins = info.get("reinicios", [])
        prox = calcular_proximo_reinicio(reins)
        horas_txt = " • ".join(f"`{h}`" for h in reins) if reins else "Sin configurar"
        embed.add_field(name=f"🔹 {nombre}", value=f"🕒 {horas_txt}\n⏳ Próximo: {prox}", inline=False)
    await ctx.send(embed=embed)

@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def cmd_roles(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    embed = discord.Embed(
        title="🎮 SELECCIÓN DE ROLES DE JUEGOS",
        description="Pulsa los botones de abajo para ponerte o quitarte el rol de tus juegos habituales.",
        color=0x5865F2,
    )
    await ctx.send(embed=embed, view=RolesJuegosView())

@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    COOLDOWN_USUARIO.clear()
    COOLDOWN_JUEGO.clear()
    AVISOS_JUEGO_CONTADOR.clear()
    await ctx.send("✅ Cooldowns reseteados.", delete_after=5)

@bot.command(name="codigo")
@commands.has_permissions(administrator=True)
async def cmd_codigo(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    dump = json.dumps(SERVIDORES_FIVEM, indent=4, ensure_ascii=False)
    txt = f"```python\nSERVIDORES_FIVEM = {dump}\n```"
    if len(txt) <= 1950:
        await ctx.send(txt)
    else:
        await ctx.send(txt[:1900] + "\n```")

# ==========================================
# CARGA OPCIONAL DEL MÓDULO DE IA
# ==========================================
try:
    import ia_charleta
    ia_charleta.registrar_ia(
        bot,
        servidores=SERVIDORES_FIVEM,
        juegos=JUEGOS,
        cooldown_usuario=COOLDOWN_USUARIO,
        cooldown_juego=COOLDOWN_JUEGO,
    )
    print("✅ Módulo ia_charleta cargado correctamente.")
except Exception as e:
    print(f"⚠️ Error cargando ia_charleta: {e}")

# ==========================================
# ARRANQUE DEL BOT
# ==========================================
TOKEN = os.getenv("TOKEN", "").strip()
if not TOKEN:
    print("❌ ERROR: Falta la variable de entorno TOKEN en Render.")
else:
    bot.run(TOKEN)
