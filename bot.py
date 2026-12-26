import os
import sys
import re
import json
import time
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

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
ZONA_ES = ZoneInfo("Europe/Madrid")

OWNER_ID = 1476943581276147743
SOLICITUDES_IDS = [1476943581276147743, 933767465580777513]

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566

# --- CONFIGURACIÓN DE JUEGOS Y ROLES ---
JUEGOS = {
    "fivem": {"nombre": "FiveM", "rol": "FiveM", "emoji": "🚓", "canal": "fivem"},
    "fortnite": {"nombre": "Fortnite", "rol": "Fortnite", "emoji": "🪂", "canal": "fortnite"},
    "roblox": {"nombre": "Roblox", "rol": "Roblox", "emoji": "🧱", "canal": "roblox"},
    "rl": {"nombre": "Rocket League", "rol": "Rocket League", "emoji": "🚗", "canal": "rocket-league"},
    "rocket": {"nombre": "Rocket League", "rol": "Rocket League", "emoji": "🚗", "canal": "rocket-league"},
    "r6": {"nombre": "Rainbow Six", "rol": "Rainbow Six", "emoji": "🛡️", "canal": "rainbow-six"},
    "brawl": {"nombre": "Brawl Stars", "rol": "Brawl Stars", "emoji": "⭐", "canal": "brawl-stars"},
    "clash": {"nombre": "Clash Royale", "rol": "Clash Royale", "emoji": "👑", "canal": "clash-royale"},
    "minecraft": {"nombre": "Minecraft", "rol": "Minecraft", "emoji": "⛏️", "canal": "minecraft"},
    "cs2": {"nombre": "CS2", "rol": "CS2", "emoji": "🔫", "canal": "cs2"},
}

LISTA_ROLES_PANEL = [
    ("FiveM", "🚓"),
    ("Fortnite", "🪂"),
    ("Roblox", "🧱"),
    ("Rocket League", "🚗"),
    ("Rainbow Six", "🛡️"),
    ("Brawl Stars", "⭐"),
    ("Clash Royale", "👑"),
    ("Minecraft", "⛏️"),
    ("CS2", "🔫"),
]

# --- SERVIDORES FIVEM ---
SERVIDORES_FIVEM = {
    "Oryzon RP": {
        "cfx_id": "ryv977",
        "url": "https://cfx.re/join/ryv977",
        "url_join": "https://cfx.re/join/ryv977",
        "connect": "connect cfx.re/join/ryv977",
        "reinicios": ["06:00", "14:00", "22:00"],
        "logo": None,
        "color": 0x9B59B6,
    },
    "Check point": {
        "cfx_id": "4e38bv",
        "url": "https://cfx.re/join/4e38bv",
        "url_join": "https://cfx.re/join/4e38bv",
        "connect": "connect cfx.re/join/4e38bv",
        "reinicios": ["05:00", "13:00", "21:00"],
        "logo": None,
        "color": 0xE67E22,
    },
    "Origen LS": {
        "cfx_id": "9q848b",
        "url": "https://cfx.re/join/9q848b",
        "url_join": "https://cfx.re/join/9q848b",
        "connect": "connect cfx.re/join/9q848b",
        "reinicios": ["08:00", "16:00", "00:00"],
        "logo": None,
        "color": 0x2ECC71,
    },
}

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}

# --- SERVIDOR WEB PARA RENDER ---
app = Flask(__name__)


@app.route("/")
def home():
    return "CharletaBot activo y funcionando correctamente."


def iniciar_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


# --- BOT DISCORD ---
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


# --- UTILIDADES FIVEM ---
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
                "nombre": hostname,
            }
    except Exception:
        return {"online": False}


def calcular_proximo_reinicio(lista_horas):
    if not lista_horas:
        return None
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
        return None
    candidatos.sort(key=lambda x: x[0])
    dt_prox, hora_txt = candidatos[0]
    diff = dt_prox - ahora
    total_min = int(diff.total_seconds() // 60)
    horas = total_min // 60
    mins = total_min % 60
    return f"{hora_txt} (en {horas}h {mins}m)"


def construir_embed_servidor(nombre_srv: str, info: dict, datos_vivo: dict):
    url_join = info.get("url") or info.get("url_join") or "https://cfx.re"
    connect_cmd = info.get("connect") or f"connect {url_join}"
    color = info.get("color") or 0x2ECC71
    reins = info.get("reinicios", [])
    prox_rein = calcular_proximo_reinicio(reins) or "Sin reinicios programados"

    embed = discord.Embed(
        title=f"🎮 {nombre_srv}",
        description="Conéctate rápido usando el botón verde o copiando el comando F8.",
        color=color,
    )
    if datos_vivo and datos_vivo.get("online"):
        jug = datos_vivo.get("jugadores", 0)
        mx = datos_vivo.get("max", 0)
        cola = datos_vivo.get("cola", "0")
        estado_txt = f"🟢 **Online** (`{jug}/{mx}` jugadores)"
        if str(cola) != "0" and str(cola).strip():
            estado_txt += f" • ⏳ Cola: `{cola}`"
    else:
        estado_txt = "🔴 **Offline / No disponible en API**"

    embed.add_field(name="Estado en vivo", value=estado_txt, inline=False)
    embed.add_field(name="Consola F8", value=f"```\n{connect_cmd}\n```", inline=False)
    embed.add_field(name="Próximo reinicio", value=f"⏰ {prox_rein}", inline=False)
    if info.get("logo"):
        embed.set_thumbnail(url=info["logo"])
    embed.set_footer(text="CHARLETA⭐ • FiveM Connect")
    return embed


# --- VISTAS DE IP FIVEM ---
class SelectServidorView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=180)
        self.author_id = author_id
        opciones = []
        for nombre, info in list(SERVIDORES_FIVEM.items())[:25]:
            opciones.append(
                discord.SelectOption(
                    label=nombre,
                    value=nombre,
                    description=info.get("connect", "Conectar al servidor")[:95],
                    emoji="🚓",
                )
            )
        select = discord.ui.Select(
            placeholder="Elige un servidor de FiveM...",
            min_values=1,
            max_values=1,
            options=opciones,
        )
        select.callback = self.on_select
        self.add_item(select)

    async def on_select(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "❌ Este menú lo abrió otro usuario. Escribe `ip` para abrir el tuyo.",
                ephemeral=True,
            )
            return

        seleccionado = interaction.data["values"][0]
        info = SERVIDORES_FIVEM.get(seleccionado)
        if not info:
            await interaction.response.send_message("❌ Ese servidor ya no está disponible.", ephemeral=True)
            return

        await interaction.response.defer()
        datos_vivo = await asyncio.to_thread(consultar_servidor_fivem, info.get("cfx_id", ""))
        embed = construir_embed_servidor(seleccionado, info, datos_vivo)

        vista_conectar = SelectServidorView(self.author_id)
        url_btn = info.get("url") or info.get("url_join") or "https://cfx.re"
        if url_btn.startswith("http"):
            vista_conectar.add_item(
                discord.ui.Button(
                    label=f"Entrar a {seleccionado}",
                    style=discord.ButtonStyle.link,
                    url=url_btn,
                    emoji="🚀",
                )
            )

        await interaction.edit_original_response(embed=embed, view=vista_conectar)


# --- VISTA PERMANENTE DE ROLES DE JUEGOS ---
class BotonRolJuego(discord.ui.Button):
    def __init__(self, nombre_rol: str, emoji_str: str):
        slug = re.sub(r"[^a-z0-9]", "_", nombre_rol.lower())
        super().__init__(
            label=nombre_rol,
            emoji=emoji_str,
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{slug}",
        )
        self.nombre_rol = nombre_rol

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        rol = discord.utils.get(guild.roles, name=self.nombre_rol)
        if rol is None:
            try:
                rol = await guild.create_role(
                    name=self.nombre_rol,
                    mentionable=True,
                    reason="Rol de juego creado desde panel !roles",
                )
            except Exception:
                await interaction.response.send_message(
                    f"❌ No tengo permisos para crear el rol **{self.nombre_rol}**.",
                    ephemeral=True,
                )
                return

        try:
            if rol in member.roles:
                await member.remove_roles(rol, reason="Auto-rol desactivado en #rangos")
                await interaction.response.send_message(
                    f"➖ Se te ha quitado el rol **{self.nombre_rol}**.",
                    ephemeral=True,
                )
            else:
                await member.add_roles(rol, reason="Auto-rol activado en #rangos")
                await interaction.response.send_message(
                    f"✅ Se te ha asignado el rol **{self.nombre_rol}**.",
                    ephemeral=True,
                )
        except Exception:
            await interaction.response.send_message(
                "❌ No pude modificar ese rol (comprueba que el rol del bot esté por encima).",
                ephemeral=True,
            )


class RolesJuegosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for nombre_rol, emoji_str in LISTA_ROLES_PANEL:
            self.add_item(BotonRolJuego(nombre_rol, emoji_str))


# --- EVENTOS DEL BOT ---
@bot.event
async def on_ready():
    bot.add_view(RolesJuegosView())
    print(f"✅ Bot conectado como {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = (message.content or "").strip()
    contenido_lower = contenido.lower()

    # --- COMANDOS PRIVADOS POR MENSAJE DIRECTO (MD) ---
    if message.guild is None:
        if message.author.id == OWNER_ID:
            partes = contenido.split()
            cmd_md = partes[0].lower() if partes else ""

            # !suspense (quita aislamiento activo en el servidor sin texto de motivo)
            if cmd_md == "!suspense":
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
                            return
                if quitado_en:
                    aviso = await message.channel.send(f"✅ Aislamiento quitado en **{', '.join(quitado_en)}**.")
                else:
                    aviso = await message.channel.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")
                await asyncio.sleep(4)
                try:
                    await aviso.delete()
                except Exception:
                    pass
                return

            # !ban <ID> [motivo]
            if cmd_md == "!ban" and len(partes) >= 2:
                try:
                    target_id = int(re.sub(r"[^0-9]", "", partes[1]))
                except Exception:
                    await message.channel.send("❌ ID numérica no válida.")
                    return
                motivo = " ".join(partes[2:]) if len(partes) > 2 else "Sanción administrativa"
                baneado_en = []
                for g in bot.guilds:
                    yo = g.get_member(OWNER_ID)
                    if not yo or not yo.guild_permissions.administrator:
                        continue
                    try:
                        await g.ban(discord.Object(id=target_id), reason=motivo)
                        baneado_en.append(g.name)
                    except Exception as e:
                        await message.channel.send(f"❌ No pude banear en **{g.name}**: `{e}`")
                        return
                if baneado_en:
                    await message.channel.send(f"🔨 Usuario `{target_id}` baneado en **{', '.join(baneado_en)}**.")
                else:
                    await message.channel.send("❌ No se encontró servidor válido donde tengas permisos.")
                return

            # !unban <ID>
            if cmd_md == "!unban" and len(partes) >= 2:
                try:
                    target_id = int(re.sub(r"[^0-9]", "", partes[1]))
                except Exception:
                    await message.channel.send("❌ ID numérica no válida.")
                    return
                desbaneado_en = []
                for g in bot.guilds:
                    yo = g.get_member(OWNER_ID)
                    if not yo or not yo.guild_permissions.administrator:
                        continue
                    try:
                        await g.unban(discord.Object(id=target_id), reason="Desbaneo administrativo")
                        desbaneado_en.append(g.name)
                    except Exception as e:
                        await message.channel.send(f"❌ No pude desbanear en **{g.name}**: `{e}`")
                        return
                if desbaneado_en:
                    await message.channel.send(f"✅ Usuario `{target_id}` desbaneado en **{', '.join(desbaneado_en)}**.")
                else:
                    await message.channel.send("❌ No se encontró servidor válido.")
                return

            # !kick <ID> [motivo]
            if cmd_md == "!kick" and len(partes) >= 2:
                try:
                    target_id = int(re.sub(r"[^0-9]", "", partes[1]))
                except Exception:
                    await message.channel.send("❌ ID numérica no válida.")
                    return
                motivo = " ".join(partes[2:]) if len(partes) > 2 else "Expulsión administrativa"
                expulsado_en = []
                for g in bot.guilds:
                    yo = g.get_member(OWNER_ID)
                    if not yo or not yo.guild_permissions.administrator:
                        continue
                    m = g.get_member(target_id)
                    if m is None:
                        try:
                            m = await g.fetch_member(target_id)
                        except Exception:
                            m = None
                    if m:
                        try:
                            await m.kick(reason=motivo)
                            expulsado_en.append(g.name)
                        except Exception as e:
                            await message.channel.send(f"❌ No pude expulsar en **{g.name}**: `{e}`")
                            return
                if expulsado_en:
                    await message.channel.send(f"👢 Usuario `{target_id}` expulsado de **{', '.join(expulsado_en)}**.")
                else:
                    await message.channel.send("❌ Ese usuario no está dentro del servidor.")
                return
        return

    # --- COMANDO SIN PREFIJO: ip ---
    if contenido_lower == "ip":
        if not SERVIDORES_FIVEM:
            await message.channel.send("⚠️ No hay servidores de FiveM configurados.")
            return
        embed = discord.Embed(
            title="🌐 CONEXIÓN RÁPIDA — SERVIDORES FIVEM",
            description="Selecciona un servidor en el desplegable de abajo para ver su estado en vivo, cola y botón directo.",
            color=0x3498DB,
        )
        await message.channel.send(embed=embed, view=SelectServidorView(message.author.id))
        return

    # --- COMANDO SIN PREFIJO: jugar <juego> ---
    if contenido_lower == "jugar" or contenido_lower.startswith("jugar "):
        partes = contenido.split(maxsplit=1)
        if len(partes) < 2:
            lista_disp = ", ".join(sorted({v["nombre"] for v in JUEGOS.values()}))
            aviso = await message.channel.send(
                f"🎮 Usa `jugar <juego>`. Disponibles: **{lista_disp}**."
            )
            await asyncio.sleep(6)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        clave_raw = partes[1].strip().lower()
        juego_info = None
        for k, v in JUEGOS.items():
            if k == clave_raw or v["nombre"].lower() == clave_raw or clave_raw in v["nombre"].lower():
                juego_info = v
                break

        if not juego_info:
            aviso = await message.channel.send(f"❌ No reconozco el juego `{partes[1]}`.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        ahora = time.time()
        uid = message.author.id
        nombre_juego = juego_info["nombre"]

        ultimo_u = COOLDOWN_USUARIO.get(uid, 0)
        if ahora - ultimo_u < 90:
            restante = int(90 - (ahora - ultimo_u))
            aviso = await message.channel.send(
                f"⏳ {message.author.mention}, espera **{restante}s** antes de volver a lanzar un aviso."
            )
            await asyncio.sleep(4)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        reg_j = COOLDOWN_JUEGO.get(nombre_juego, {"usos": 0, "bloqueo_hasta": 0})
        if ahora < reg_j.get("bloqueo_hasta", 0):
            restante_min = int((reg_j["bloqueo_hasta"] - ahora) // 60) + 1
            aviso = await message.channel.send(
                f"⏳ El aviso para **{nombre_juego}** está en enfriamiento. Vuelve a intentarlo en **{restante_min} min**."
            )
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        canal_destino = None
        for ch in message.guild.text_channels:
            if juego_info["canal"] in ch.name.lower():
                canal_destino = ch
                break
        if canal_destino is None:
            canal_destino = message.channel

        rol_juego = discord.utils.get(message.guild.roles, name=juego_info["rol"])
        mencion_rol = rol_juego.mention if rol_juego else f"**@{juego_info['rol']}**"

        COOLDOWN_USUARIO[uid] = ahora
        usos_act = reg_j.get("usos", 0) + 1
        if usos_act >= 2:
            COOLDOWN_JUEGO[nombre_juego] = {"usos": 0, "bloqueo_hasta": ahora + 600}
        else:
            COOLDOWN_JUEGO[nombre_juego] = {"usos": usos_act, "bloqueo_hasta": 0}

        embed_jugar = discord.Embed(
            title=f"{juego_info['emoji']} ¡PARTIDA DE {nombre_juego.upper()}!",
            description=f"{message.author.mention} está buscando gente para jugar a **{nombre_juego}**.\n¡Únete a llamada!",
            color=0x2ECC71,
        )
        await canal_destino.send(content=mencion_rol, embed=embed_jugar)
        if canal_destino.id != message.channel.id:
            conf = await message.channel.send(f"✅ Aviso enviado en {canal_destino.mention}.")
            await asyncio.sleep(4)
            try:
                await conf.delete()
            except Exception:
                pass
        return

    await bot.process_commands(message)


# --- COMANDOS CON PREFIJO ! ---
@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def cmd_roles(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 SELECCIÓN DE ROLES DE JUEGOS",
        description=(
            "Pulsa los botones de abajo para ponerte o quitarte el rol de tus juegos favoritos.\n"
            "Así recibirás aviso cuando alguien busque gente con `jugar <juego>`."
        ),
        color=0x5865F2,
    )
    for nombre_rol, emoji_str in LISTA_ROLES_PANEL:
        embed.add_field(name=f"{emoji_str} {nombre_rol}", value="Pulsa el botón inferior", inline=True)
    embed.set_footer(text="CHARLETA⭐ • Sistema de Auto-Roles")

    await ctx.send(embed=embed, view=RolesJuegosView())


@bot.command(name="estado")
async def cmd_estado(ctx):
    if not SERVIDORES_FIVEM:
        await ctx.send("⚠️ No hay servidores de FiveM configurados.")
        return

    embed = discord.Embed(
        title="📊 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x2ECC71,
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        datos = await asyncio.to_thread(consultar_servidor_fivem, info.get("cfx_id", ""))
        if datos.get("online"):
            jug = datos.get("jugadores", 0)
            mx = datos.get("max", 0)
            cola = datos.get("cola", "0")
            txt = f"🟢 **Online** — `{jug}/{mx}` jugadores"
            if str(cola) != "0" and str(cola).strip():
                txt += f" (Cola: `{cola}`)"
        else:
            txt = "🔴 **Offline / No disponible**"
        embed.add_field(name=f"🔹 {nombre}", value=txt, inline=False)

    await ctx.send(embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx, modo: str = ""):
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — FIVEM",
        description="Horarios oficiales en hora española (`Europe/Madrid`).",
        color=0xF1C40F,
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        reins = info.get("reinicios", [])
        if reins:
            prox = calcular_proximo_reinicio(reins)
            horas_fmt = " • ".join(f"`{h}`" for h in reins)
            val = f"🕒 **Horas:** {horas_fmt}\n⏳ **Próximo:** {prox}"
        else:
            val = "🕒 **Horas:** Sin reinicios programados"
        embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)

    if modo.lower().strip() == "editar":
        if not ctx.author.guild_permissions.administrator:
            await ctx.send("❌ Solo administradores pueden actualizar el canal fijo.", delete_after=4)
            return
        try:
            await ctx.message.delete()
        except Exception:
            pass
        canal = bot.get_channel(CANAL_REINICIOS_ID) or await bot.fetch_channel(CANAL_REINICIOS_ID)
        async for msg in canal.history(limit=15):
            if msg.author == bot.user and msg.embeds:
                await msg.edit(embed=embed)
                await ctx.send("✅ Canal `#reinicios-fivem` actualizado.", delete_after=4)
                return
        await canal.send(embed=embed)
        await ctx.send("✅ Tabla publicada en `#reinicios-fivem`.", delete_after=4)
        return

    await ctx.send(embed=embed)


@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx):
    COOLDOWN_USUARIO.clear()
    COOLDOWN_JUEGO.clear()
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ctx.send("✅ Cooldowns del comando `jugar` reseteados.", delete_after=4)


@bot.command(name="codigo")
@commands.has_permissions(administrator=True)
async def cmd_codigo(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    guia = (
        "**📋 GUÍA RÁPIDA DE COMANDOS — CHARLETA⭐**\n"
        "• `ip` → Abre el menú desplegable para conectarte a los servidores FiveM.\n"
        "• `!estado` → Consulta jugadores y cola en vivo.\n"
        "• `!reinicios` → Consulta horarios y cuenta atrás del próximo reinicio.\n"
        "• `jugar <juego>` → Avisa al rol del juego en su canal dedicado."
    )
    await ctx.send(guia)


# --- CONECTORES OPCIONALES DE MÓDULOS EXTERNOS ---
try:
    import ia_charleta
    ia_charleta.registrar_ia(bot, servidores_fivem=SERVIDORES_FIVEM)
    print("✅ Módulo ia_charleta cargado correctamente.")
except Exception as e:
    print(f"⚠️ Módulo ia_charleta no cargado: {e}")

try:
    import susto_charleta
    susto_charleta.registrar_susto(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except Exception as e:
    print(f"⚠️ Módulo susto_charleta no cargado: {e}")


if __name__ == "__main__":
    t = threading.Thread(target=iniciar_flask, daemon=True)
    t.start()
    if not TOKEN:
        print("❌ ERROR: Falta la variable de entorno DISCORD_TOKEN.")
    else:
        bot.run(TOKEN)
