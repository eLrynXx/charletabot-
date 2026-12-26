import os
import re
import sys
import json
import time
import asyncio
import datetime
from threading import Thread
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error
from flask import Flask
import discord
from discord.ext import commands

try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

# --- SERVIDOR WEB PARA RENDER (24/7) ---
app = Flask(__name__)

@app.route("/")
def home():
    return "CharletaBot limpio activo 24/7"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def iniciar_web():
    t = Thread(target=run_web, daemon=True)
    t.start()

# --- CONFIGURACION DEL BOT ---
TOKEN = os.getenv("TOKEN")
ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
CANAL_GUIA_VOZ_ID = 1476985015719166086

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
        "reinicios": ["05:00", "13:00", "21:00"],
        "logo": None,
        "color": 0x3498DB,
    },
    "Origen LS": {
        "cfx_id": "p8885y",
        "url": "https://cfx.re/join/p8885y",
        "url_join": "https://cfx.re/join/p8885y",
        "connect": "connect cfx.re/join/p8885y",
        "reinicios": ["08:00", "16:00", "00:00"],
        "logo": None,
        "color": 0xE67E22,
    },
}

JUEGOS = {
    "valorant": {"rol": "Valorant", "canal": "valorant", "emoji": "🎯", "color": 0xFF4655},
    "lol": {"rol": "League of Legends", "canal": "lol", "emoji": "⚔️", "color": 0x0AC8B9},
    "cs2": {"rol": "CS2", "canal": "cs2", "emoji": "💣", "color": 0xDE9B35},
    "fortnite": {"rol": "Fortnite", "canal": "fortnite", "emoji": "🏗️", "color": 0x9D4DBB},
    "gta": {"rol": "GTA V", "canal": "gta-fivem", "emoji": "🚔", "color": 0x2ECC71},
    "fivem": {"rol": "GTA V", "canal": "gta-fivem", "emoji": "🚔", "color": 0x2ECC71},
    "minecraft": {"rol": "Minecraft", "canal": "minecraft", "emoji": "⛏️", "color": 0x55FF55},
    "rocket": {"rol": "Rocket League", "canal": "rocket-league", "emoji": "🚗", "color": 0x0088FF},
    "repo": {"rol": "REPO", "canal": "repo", "emoji": "👻", "color": 0xE74C3C},
}

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}
SALAS_TEMP = {}

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


# --- FUNCIONES AUXILIARES FIVEM ---
def consultar_api_fivem(cfx_id: str):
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
                "nombre": hostname,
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


def construir_embed_servidor(nombre: str, info: dict, api_data: dict):
    color = info.get("color") or 0x2ECC71
    online = api_data.get("online", False)
    estado_txt = "🟢 ONLINE" if online else "🔴 OFFLINE / MANTENIMIENTO"
    embed = discord.Embed(
        title=f"🚔 {nombre}",
        description=f"**Estado:** {estado_txt}",
        color=color if online else 0xE74C3C,
    )
    if online:
        jugadores = api_data.get("jugadores", 0)
        max_j = api_data.get("max", 0)
        cola = api_data.get("cola", "0")
        embed.add_field(name="👥 Jugadores", value=f"**{jugadores} / {max_j}**", inline=True)
        embed.add_field(name="⏳ Cola", value=f"**{cola}**", inline=True)
    prox = calcular_proximo_reinicio(info.get("reinicios", []))
    embed.add_field(name="⏰ Próximo reinicio", value=prox, inline=True)
    connect_cmd = info.get("connect") or f"connect {info.get('url', '')}"
    embed.add_field(name="💻 Conexión rápida (F8)", value=f"```{connect_cmd}```", inline=False)
    if info.get("logo"):
        embed.set_thumbnail(url=info["logo"])
    embed.set_footer(text="CHARLETA⭐ • Consulta en tiempo real")
    return embed


# --- VISTAS DE FIVEM ---
class SelectServidorIP(discord.ui.Select):
    def __init__(self, author_id: int):
        self.author_id = author_id
        options = []
        for nombre in list(SERVIDORES_FIVEM.keys())[:25]:
            options.append(discord.SelectOption(label=nombre, value=nombre, emoji="🎮"))
        if not options:
            options.append(discord.SelectOption(label="Sin servidores", value="none"))
        super().__init__(placeholder="Elige un servidor de FiveM...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Este menú no es tuyo. Escribe `ip` para abrir el tuyo.", ephemeral=True)
            return
        nombre = self.values[0]
        if nombre == "none" or nombre not in SERVIDORES_FIVEM:
            await interaction.response.send_message("⚠️ Servidor no disponible.", ephemeral=True)
            return

        await interaction.response.defer()
        info = SERVIDORES_FIVEM[nombre]
        api_data = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        embed = construir_embed_servidor(nombre, info, api_data)

        view = discord.ui.View(timeout=120)
        url_btn = info.get("url") or info.get("url_join") or ""
        if url_btn.startswith("http"):
            view.add_item(discord.ui.Button(label=f"Conectar a {nombre}", url=url_btn, style=discord.ButtonStyle.link, emoji="🚀"))

        await interaction.edit_original_response(content=None, embed=embed, view=view)


class MenuServidoresView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=60)
        self.add_item(SelectServidorIP(author_id))


# --- VISTAS DE ROLES DE JUEGOS ---
class BotonRolJuego(discord.ui.Button):
    def __init__(self, clave: str, datos: dict):
        super().__init__(
            label=datos["rol"],
            emoji=datos["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{clave}",
        )
        self.rol_nombre = datos["rol"]

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return
        rol = discord.utils.get(guild.roles, name=self.rol_nombre)
        if rol is None:
            try:
                rol = await guild.create_role(name=self.rol_nombre, mentionable=True)
            except Exception:
                await interaction.response.send_message("❌ No tengo permisos para crear el rol.", ephemeral=True)
                return
        if rol in member.roles:
            await member.remove_roles(rol)
            await interaction.response.send_message(f"➖ Rol **{rol.name}** quitado.", ephemeral=True)
        else:
            await member.add_roles(rol)
            await interaction.response.send_message(f"✅ Rol **{rol.name}** añadido.", ephemeral=True)


class PanelRolesView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        vistos = set()
        for clave, datos in JUEGOS.items():
            if datos["rol"] in vistos:
                continue
            vistos.add(datos["rol"])
            self.add_item(BotonRolJuego(clave, datos))


# --- VISTAS DE CONTROL DE SALAS DE VOZ ---
class ControlCuevaView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _es_dueno(self, interaction: discord.Interaction):
        canal = interaction.channel
        if not isinstance(canal, discord.VoiceChannel):
            return False
        dueno_id = SALAS_TEMP.get(canal.id)
        if dueno_id == interaction.user.id:
            return True
        ow = canal.overwrites_for(interaction.user)
        return bool(ow.manage_channels or interaction.user.guild_permissions.administrator)

    @discord.ui.button(label="Cerrar / Abrir", emoji="🔒", style=discord.ButtonStyle.secondary, custom_id="cueva_lock_toggle")
    async def toggle_lock(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de la sala puede usar estos controles.", ephemeral=True)
            return
        canal = interaction.channel
        ow = canal.overwrites_for(interaction.guild.default_role)
        if ow.connect is False:
            await canal.set_permissions(interaction.guild.default_role, connect=True)
            await interaction.response.send_message("🔓 Sala **abierta** para todos.", ephemeral=True)
        else:
            await canal.set_permissions(interaction.guild.default_role, connect=False)
            await interaction.response.send_message("🔒 Sala **cerrada**.", ephemeral=True)

    @discord.ui.button(label="+1 Límite", emoji="➕", style=discord.ButtonStyle.primary, custom_id="cueva_limit_plus")
    async def limit_plus(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de la sala puede usar estos controles.", ephemeral=True)
            return
        canal = interaction.channel
        nuevo = min(99, (canal.user_limit or 0) + 1)
        await canal.edit(user_limit=nuevo)
        await interaction.response.send_message(f"👥 Límite ajustado a **{nuevo}**.", ephemeral=True)

    @discord.ui.button(label="-1 Límite", emoji="➖", style=discord.ButtonStyle.primary, custom_id="cueva_limit_minus")
    async def limit_minus(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de la sala puede usar estos controles.", ephemeral=True)
            return
        canal = interaction.channel
        actual = canal.user_limit or 0
        nuevo = max(0, actual - 1)
        await canal.edit(user_limit=nuevo)
        txt = "sin límite" if nuevo == 0 else f"**{nuevo}**"
        await interaction.response.send_message(f"👥 Límite ajustado a {txt}.", ephemeral=True)


# --- EVENTOS DEL BOT ---
@bot.event
async def on_ready():
    bot.add_view(PanelRolesView())
    bot.add_view(ControlCuevaView())
    print(f"✅ CharletaBot conectado como {bot.user}")


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    guild = member.guild
    if after.channel and ("crear cueva" in after.channel.name.lower() or "crear sala" in after.channel.name.lower()):
        categoria = after.channel.category
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(connect=True, view_channel=True),
            member: discord.PermissionOverwrite(connect=True, manage_channels=True, move_members=True),
            guild.me: discord.PermissionOverwrite(connect=True, manage_channels=True, move_members=True, send_messages=True),
        }
        nueva_sala = await guild.create_voice_channel(
            name=f"🔊 Cueva de {member.display_name}",
            category=categoria,
            overwrites=overwrites,
        )
        SALAS_TEMP[nueva_sala.id] = member.id
        try:
            await member.move_to(nueva_sala)
        except Exception:
            pass
        embed_ctrl = discord.Embed(
            title=f"🎛️ Panel de {nueva_sala.name}",
            description="Usa los botones para cerrar/abrir la sala o ajustar el límite de usuarios.",
            color=0x5865F2,
        )
        try:
            await nueva_sala.send(content=member.mention, embed=embed_ctrl, view=ControlCuevaView())
        except Exception:
            pass

    if before.channel and before.channel.id in SALAS_TEMP:
        if len(before.channel.members) == 0:
            SALAS_TEMP.pop(before.channel.id, None)
            try:
                await before.channel.delete(reason="Sala temporal vacía")
            except Exception:
                pass


# --- COMANDOS PRIVADOS POR MD (EXCLUSIVOS OWNER_ID) ---
async def _gestionar_comando_privado(message: discord.Message):
    if message.author.id != OWNER_ID:
        return False

    contenido = (message.content or "").strip()
    partes = contenido.split()
    if not partes:
        return False

    cmd = partes[0].lower()
    if cmd not in ("!suspense", "!ban", "!kick"):
        return False

    # 1. !suspense -> Quita el aislamiento activo al propietario en sus servidores
    if cmd == "!suspense":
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
                    await m.timeout(None)
                    quitado_en.append(g.name)
                except Exception as e:
                    await message.channel.send(f"❌ Error en **{g.name}**: `{e}`")
                    return True
        if quitado_en:
            servidores_txt = ", ".join(quitado_en)
            await message.channel.send(f"✅ Aislamiento quitado en **{servidores_txt}**.")
        else:
            await message.channel.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")
        return True

    # 2. !ban <ID_NUMERICA> [motivo] / !kick <ID_NUMERICA> [motivo]
    if len(partes) < 2 or not partes[1].isdigit():
        await message.channel.send(f"⚠️ Uso correcto: `{cmd} <ID_NUMERICA> [motivo opcional]`")
        return True

    target_id = int(partes[1])
    if target_id == OWNER_ID:
        await message.channel.send("❌ No puedes sancionarte a ti mismo.")
        return True

    motivo = " ".join(partes[2:]).strip() if len(partes) > 2 else f"Acción ejecutada por administrador ({message.author})"
    acciones_ok = []
    errores = []

    for g in bot.guilds:
        admin_member = g.get_member(OWNER_ID)
        if admin_member is None:
            try:
                admin_member = await g.fetch_member(OWNER_ID)
            except Exception:
                admin_member = None

        if not admin_member or not (admin_member.guild_permissions.administrator or g.owner_id == OWNER_ID):
            continue

        if cmd == "!ban":
            try:
                user_obj = discord.Object(id=target_id)
                await g.ban(user_obj, reason=motivo, delete_message_seconds=0)
                acciones_ok.append(g.name)
            except Exception as e:
                errores.append(f"**{g.name}**: `{e}`")
        elif cmd == "!kick":
            target_member = g.get_member(target_id)
            if target_member is None:
                try:
                    target_member = await g.fetch_member(target_id)
                except Exception:
                    target_member = None
            if target_member is None:
                errores.append(f"**{g.name}**: Usuario `{target_id}` no encontrado dentro del servidor.")
                continue
            try:
                await g.kick(target_member, reason=motivo)
                acciones_ok.append(g.name)
            except Exception as e:
                errores.append(f"**{g.name}**: `{e}`")

    verbo = "baneado" if cmd == "!ban" else "expulsado"
    if acciones_ok:
        servidores_txt = ", ".join(acciones_ok)
        await message.channel.send(f"✅ Usuario `{target_id}` **{verbo}** en **{servidores_txt}**.\n📝 Motivo: `{motivo}`")
    if errores:
        detalle_err = "\n".join(errores)
        await message.channel.send(f"⚠️ Detalles:\n{detalle_err}")
    if not acciones_ok and not errores:
        await message.channel.send("❌ No se encontró ningún servidor donde tengas permisos de administrador.")
    return True


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    # Interceptar comandos privados por MD antes que nada
    if message.guild is None:
        manejado = await _gestionar_comando_privado(message)
        if manejado:
            return
        return

    contenido = (message.content or "").strip()
    lower = contenido.lower()

    # Palabra clave: ip
    if lower == "ip":
        view = MenuServidoresView(message.author.id)
        await message.channel.send(f"🎮 {message.author.mention}, selecciona un servidor:", view=view)
        return

    # Palabra clave: jugar <juego>
    if lower.startswith("jugar "):
        juego_arg = lower[6:].strip()
        if juego_arg not in JUEGOS:
            lista = ", ".join(sorted(set(JUEGOS.keys())))
            aviso = await message.channel.send(f"⚠️ Juego no reconocido. Disponibles: `{lista}`")
            await asyncio.sleep(6)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        datos = JUEGOS[juego_arg]
        rol = discord.utils.get(message.guild.roles, name=datos["rol"])
        if rol is None or rol not in message.author.roles:
            aviso = await message.channel.send(f"❌ Necesitas tener el rol **{datos['rol']}** para avisar (pídelo en `#rangos`).")
            await asyncio.sleep(6)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        ahora = time.time()
        ult_user = COOLDOWN_USUARIO.get(message.author.id, 0)
        if ahora - ult_user < 90:
            rest = int(90 - (ahora - ult_user))
            aviso = await message.channel.send(f"⏳ Espera **{rest}s** antes de volver a usar `jugar`.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        reg_juego = COOLDOWN_JUEGO.get(datos["rol"], {"count": 0, "bloqueado_hasta": 0})
        if ahora < reg_juego["bloqueado_hasta"]:
            rest_min = int((reg_juego["bloqueado_hasta"] - ahora) // 60) + 1
            aviso = await message.channel.send(f"⏳ El aviso para **{datos['rol']}** está en enfriamiento (~{rest_min} min).")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        canal_dest = discord.utils.get(message.guild.text_channels, name=datos["canal"]) or message.channel
        embed_j = discord.Embed(
            title=f"{datos['emoji']} ¡BUSCANDO GENTE PARA {datos['rol'].upper()}!",
            description=f"{message.author.mention} está buscando equipo para echar unas partidas.",
            color=datos["color"],
        )
        if message.author.display_avatar:
            embed_j.set_thumbnail(url=message.author.display_avatar.url)
        await canal_dest.send(content=rol.mention, embed=embed_j)

        COOLDOWN_USUARIO[message.author.id] = ahora
        reg_juego["count"] += 1
        if reg_juego["count"] >= 2:
            reg_juego["bloqueado_hasta"] = ahora + 600
            reg_juego["count"] = 0
        COOLDOWN_JUEGO[datos["rol"]] = reg_juego

        if canal_dest.id != message.channel.id:
            conf = await message.channel.send(f"✅ Aviso enviado en {canal_dest.mention}.")
            await asyncio.sleep(4)
            try:
                await conf.delete()
            except Exception:
                pass
        return

    await bot.process_commands(message)


# --- COMANDOS DE PREFIJO (!) ---
@bot.command(name="estado")
async def cmd_estado(ctx):
    embed = discord.Embed(
        title="📊 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x2ECC71,
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        api_data = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        if api_data.get("online"):
            val = f"🟢 **Online** — `{api_data['jugadores']}/{api_data['max']}` jugadores | Cola: `{api_data['cola']}`"
        else:
            val = "🔴 **Offline / Reiniciando**"
        embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)
    await ctx.send(embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx):
    embed = discord.Embed(
        title="⏰ PRÓXIMOS REINICIOS — FIVEM",
        description="Hora oficial española (`Europe/Madrid`).",
        color=0xF1C40F,
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        reins = info.get("reinicios", [])
        horas_txt = " • ".join(f"`{h}`" for h in reins) if reins else "Sin horarios"
        prox = calcular_proximo_reinicio(reins)
        embed.add_field(name=f"🔹 {nombre}", value=f"🕒 **Horas:** {horas_txt}\n⏳ **Siguiente:** {prox}", inline=False)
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
        description="Pulsa los botones de abajo para ponerte o quitarte el rol de cada juego y recibir avisos cuando alguien busque equipo.",
        color=0x5865F2,
    )
    await ctx.send(embed=embed, view=PanelRolesView())


@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx):
    COOLDOWN_USUARIO.clear()
    COOLDOWN_JUEGO.clear()
    await ctx.send("✅ Cooldowns de `jugar` reseteados.")


@bot.command(name="codigo")
@commands.has_permissions(administrator=True)
async def cmd_codigo(ctx):
    dump_srv = json.dumps(SERVIDORES_FIVEM, indent=4, ensure_ascii=False)
    texto = f"```python\nSERVIDORES_FIVEM = {dump_srv}\n```"
    if len(texto) <= 1990:
        await ctx.send(texto)
    else:
        with open("servidores_backup.json", "w", encoding="utf-8") as f:
            f.write(dump_srv)
        await ctx.send("📦 Copia actual de `SERVIDORES_FIVEM`:", file=discord.File("servidores_backup.json"))


# --- CONEXIÓN OPCIONAL CON MÓDULO DE IA ---
try:
    import ia_charleta
    ia_charleta.registrar_ia(
        bot,
        servidores_fivem=SERVIDORES_FIVEM,
        juegos=JUEGOS,
        cooldown_usuario=COOLDOWN_USUARIO,
        cooldown_juego=COOLDOWN_JUEGO,
    )
    print("✅ Módulo ia_charleta cargado correctamente.")
except ModuleNotFoundError:
    print("ℹ️ Módulo ia_charleta.py no encontrado; ejecutando solo bot base.")
except Exception as e:
    print(f"⚠️ Error cargando ia_charleta: {e}")


if __name__ == "__main__":
    if not TOKEN:
        print("❌ ERROR: Variable TOKEN no encontrada.")
    else:
        iniciar_web()
        bot.run(TOKEN)
