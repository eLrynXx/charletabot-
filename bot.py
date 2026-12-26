import os
import re
import sys
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error
import threading
from flask import Flask
import discord
from discord.ext import commands

sys.stdout.reconfigure(line_buffering=True)

ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
CANAL_GUIA_JUEGOS_ID = 1476985159537758249
CANAL_GUIA_FIVEM_ID = 1476985200239284264
CANAL_GUIA_VOZ_ID = 1476985241435607060

# ==========================================================
# SERVIDORES FIVEM CONFIGURADOS
# ==========================================================
SERVIDORES_FIVEM = {
    "Oryzon RP": {
        "cfx_id": "y6y67j",
        "url": "https://cfx.re/join/y6y67j",
        "url_join": "https://cfx.re/join/y6y67j",
        "connect": "connect cfx.re/join/y6y67j",
        "reinicios": ["06:00", "14:00", "22:00"],
        "logo": None,
        "color": 0x9B59B6,
    },
    "Check point": {
        "cfx_id": "v9k38q",
        "url": "https://cfx.re/join/v9k38q",
        "url_join": "https://cfx.re/join/v9k38q",
        "connect": "connect cfx.re/join/v9k38q",
        "reinicios": ["05:00", "13:00", "21:00"],
        "logo": None,
        "color": 0x3498DB,
    },
    "Origen LS": {
        "cfx_id": "8k7r4m",
        "url": "https://cfx.re/join/8k7r4m",
        "url_join": "https://cfx.re/join/8k7r4m",
        "connect": "connect cfx.re/join/8k7r4m",
        "reinicios": ["07:00", "15:00", "23:00"],
        "logo": None,
        "color": 0xE67E22,
    },
}

# ==========================================================
# LOS 9 JUEGOS EXACTOS DE [ 🎮 ] JUEGOS [ 🎮 ]
# ==========================================================
JUEGOS = {
    "fivem": {
        "nombre": "FiveM",
        "rol": "FiveM",
        "canal": "fivem",
        "emoji": "🚓",
        "aliases": ["fivem", "gta", "gtarp", "roleplay"],
    },
    "fortnite": {
        "nombre": "Fortnite",
        "rol": "Fortnite",
        "canal": "fornite",
        "emoji": "🔫",
        "aliases": ["fortnite", "fornite", "fort"],
    },
    "repo": {
        "nombre": "R.E.P.O.",
        "rol": "R.E.P.O.",
        "canal": "repo",
        "emoji": "🤖",
        "aliases": ["repo", "r.e.p.o", "r.e.p.o."],
    },
    "minecraft": {
        "nombre": "Minecraft",
        "rol": "Minecraft",
        "canal": "minecraft",
        "emoji": "⛏️",
        "aliases": ["minecraft", "mc", "maincra"],
    },
    "valorant": {
        "nombre": "Valorant",
        "rol": "Valorant",
        "canal": "valorant",
        "emoji": "🎯",
        "aliases": ["valorant", "valo"],
    },
    "amongus": {
        "nombre": "Among Us",
        "rol": "Among Us",
        "canal": "amongus",
        "emoji": "🚀",
        "aliases": ["amongus", "among us", "among"],
    },
    "phasmophobia": {
        "nombre": "Phasmophobia",
        "rol": "Phasmophobia",
        "canal": "phasmofobia",
        "emoji": "👻",
        "aliases": ["phasmophobia", "phasmofobia", "phasmo"],
    },
    "lol": {
        "nombre": "LoL",
        "rol": "LoL",
        "canal": "lol",
        "emoji": "⚔️",
        "aliases": ["lol", "league of legends", "league"],
    },
    "deadbydaylight": {
        "nombre": "Dead by Daylight",
        "rol": "Dead by Daylight",
        "canal": "deadbydaylight",
        "emoji": "🔪",
        "aliases": ["deadbydaylight", "dead by daylight", "dbd"],
    },
}

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}

# ==========================================================
# SERVIDOR WEB FLASK PARA RENDER
# ==========================================================
app = Flask(__name__)


@app.route("/")
def home():
    return "CharletaBot activo y funcionando.", 200


def iniciar_flask():
    puerto = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=puerto, debug=False, use_reloader=False)


# ==========================================================
# CONFIGURACIÓN DEL BOT DE DISCORD
# ==========================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


# ==========================================================
# UTILIDADES FIVEM Y REINICIOS
# ==========================================================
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


def construir_embed_servidor(nombre: str, info: dict, api_data: dict):
    color = info.get("color") or 0x2ECC71
    url_join = info.get("url") or info.get("url_join") or "https://cfx.re"
    connect_cmd = info.get("connect") or f"connect {url_join.replace('https://', '')}"
    reinicios = info.get("reinicios", [])
    prox = calcular_proximo_reinicio(reinicios)

    embed = discord.Embed(
        title=f"🎮 {nombre}",
        description="Conéctate rápido usando el botón verde o copiando el comando F8.",
        color=color,
    )
    if api_data and api_data.get("online"):
        embed.add_field(
            name="📡 Estado",
            value=f"🟢 **Online** (`{api_data.get('jugadores', 0)}/{api_data.get('max', 0)}`)",
            inline=True,
        )
        embed.add_field(
            name="⏳ Cola",
            value=f"`{api_data.get('cola', '0')}` en espera",
            inline=True,
        )
    else:
        embed.add_field(name="📡 Estado", value="🔴 **Offline / Sin respuesta**", inline=True)

    if reinicios:
        horas_txt = " • ".join(f"`{h}`" for h in reinicios)
        embed.add_field(
            name="⏰ Reinicios (Hora ES)",
            value=f"{horas_txt}\n🔜 **Próximo:** {prox}",
            inline=False,
        )

    embed.add_field(name="💻 Comando F8", value=f"```{connect_cmd}```", inline=False)
    if info.get("logo"):
        embed.set_thumbnail(url=info["logo"])
    embed.set_footer(text="CHARLETA⭐ • FiveM Status")
    return embed


# ==========================================================
# VISTAS INTERACTIVAS: IP DE SERVIDORES Y ROLES DE JUEGOS
# ==========================================================
class SelectorServidorView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=180)
        self.author_id = author_id
        opciones = []
        for nombre, info in list(SERVIDORES_FIVEM.items())[:25]:
            reins = info.get("reinicios", [])
            desc = f"Reinicios: {', '.join(reins)}" if reins else "Pulsa para ver IP y estado en vivo"
            opciones.append(discord.SelectOption(label=nombre, description=desc[:100], emoji="🎮"))
        if opciones:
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
            await interaction.response.send_message("❌ Escribe `ip` tú mismo para abrir tu propio selector.", ephemeral=True)
            return

        nombre = interaction.data["values"][0]
        info = SERVIDORES_FIVEM.get(nombre)
        if not info:
            await interaction.response.send_message("❌ Ese servidor ya no está en la lista.", ephemeral=True)
            return

        await interaction.response.defer()
        api_data = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        embed = construir_embed_servidor(nombre, info, api_data)

        url_join = info.get("url") or info.get("url_join") or "https://cfx.re"
        if not url_join.startswith("http"):
            url_join = f"https://{url_join}"

        vista_conectar = discord.ui.View(timeout=180)
        vista_conectar.add_item(
            discord.ui.Button(
                label=f"Conectar a {nombre}",
                emoji="🟢",
                style=discord.ButtonStyle.link,
                url=url_join,
            )
        )
        await interaction.edit_original_response(embed=embed, view=vista_conectar)


class BotonJuego(discord.ui.Button):
    def __init__(self, clave: str, datos: dict):
        super().__init__(
            label=datos["nombre"],
            emoji=datos["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{clave}",
        )
        self.clave = clave
        self.datos = datos

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        nombre_rol = self.datos["rol"]
        rol = discord.utils.get(guild.roles, name=nombre_rol)
        if rol is None:
            try:
                rol = await guild.create_role(
                    name=nombre_rol,
                    mentionable=True,
                    reason="Rol de juego automático CharletaBot",
                )
            except Exception:
                await interaction.response.send_message(
                    f"❌ No tengo permisos para crear el rol **{nombre_rol}**.",
                    ephemeral=True,
                )
                return

        if rol in member.roles:
            try:
                await member.remove_roles(rol, reason="Auto-rol juego quitado")
                await interaction.response.send_message(
                    f"➖ Se te ha quitado el rol **{rol.name}**.",
                    ephemeral=True,
                )
            except Exception:
                await interaction.response.send_message(
                    "❌ No pude quitarte el rol (revisa que mi rol esté por encima).",
                    ephemeral=True,
                )
        else:
            try:
                await member.add_roles(rol, reason="Auto-rol juego añadido")
                await interaction.response.send_message(
                    f"✅ Se te ha asignado el rol **{rol.name}**.",
                    ephemeral=True,
                )
            except Exception:
                await interaction.response.send_message(
                    "❌ No pude darte el rol (revisa que mi rol esté por encima).",
                    ephemeral=True,
                )


class RolesJuegosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for clave, datos in JUEGOS.items():
            self.add_item(BotonJuego(clave, datos))


# ==========================================================
# EVENTOS DE ARRANQUE Y MENSAJES
# ==========================================================
@bot.event
async def on_ready():
    bot.add_view(RolesJuegosView())
    print(f"✅ Bot conectado como {bot.user} (ID: {bot.user.id})")


def _buscar_juego(texto: str):
    q = texto.strip().lower()
    if not q:
        return None, None
    for clave, datos in JUEGOS.items():
        if q == clave or q == datos["nombre"].lower() or q == datos["canal"].lower():
            return clave, datos
        if q in datos.get("aliases", []):
            return clave, datos
    for clave, datos in JUEGOS.items():
        if q in datos["nombre"].lower() or q in datos["canal"].lower():
            return clave, datos
    return None, None


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = (message.content or "").strip()
    low = contenido.lower()

    # ======================================================
    # COMANDOS PRIVADOS POR MENSAJE DIRECTO (SOLO OWNER_ID)
    # ======================================================
    if message.guild is None:
        if message.author.id == OWNER_ID:
            partes = contenido.split()
            cmd = partes[0].lower() if partes else ""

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
                            return
                if quitado_en:
                    aviso = await message.channel.send(f"✅ Listo en **{', '.join(quitado_en)}**.")
                    await asyncio.sleep(3)
                    try:
                        await aviso.delete()
                    except Exception:
                        pass
                else:
                    await message.channel.send("ℹ️ No tienes ningún aislamiento activo.")
                return

            if cmd in ("!ban", "!unban", "!kick"):
                if len(partes) < 2 or not partes[1].isdigit():
                    await message.channel.send(f"⚠️ Uso: `{cmd} <ID_NUMERICA> [motivo]`")
                    return
                target_id = int(partes[1])
                motivo = " ".join(partes[2:]) if len(partes) > 2 else "Acción ejecutada por administración"

                ejecutado = False
                for g in bot.guilds:
                    yo = g.get_member(OWNER_ID)
                    if yo is None:
                        try:
                            yo = await g.fetch_member(OWNER_ID)
                        except Exception:
                            yo = None
                    if not yo or not yo.guild_permissions.administrator:
                        continue

                    try:
                        if cmd == "!ban":
                            await g.ban(discord.Object(id=target_id), reason=motivo, delete_message_days=0)
                            await message.channel.send(f"🔨 Usuario `{target_id}` baneado en **{g.name}**.")
                            ejecutado = True
                        elif cmd == "!unban":
                            await g.unban(discord.Object(id=target_id), reason=motivo)
                            await message.channel.send(f"🔓 Usuario `{target_id}` desbaneado en **{g.name}**.")
                            ejecutado = True
                        elif cmd == "!kick":
                            m_target = g.get_member(target_id) or await g.fetch_member(target_id)
                            await m_target.kick(reason=motivo)
                            await message.channel.send(f"👢 Usuario **{m_target}** (`{target_id}`) expulsado de **{g.name}**.")
                            ejecutado = True
                    except Exception as e:
                        await message.channel.send(f"❌ Error en **{g.name}**: `{e}`")
                        return

                if not ejecutado:
                    await message.channel.send("❌ No se pudo ejecutar (comprueba que sigues dentro del servidor con permisos).")
                return
        return

    # ======================================================
    # COMANDOS SIN PREFIJO EN EL SERVIDOR: ip / jugar
    # ======================================================
    if low == "ip":
        if not SERVIDORES_FIVEM:
            await message.channel.send("⚠️ No hay servidores configurados ahora mismo.")
            return
        embed = discord.Embed(
            title="🌐 CONEXIÓN A SERVIDORES FIVEM",
            description="Selecciona un servidor en el menú desplegable de abajo para ver su estado en vivo, cola, horarios de reinicio y botón de conexión directa.",
            color=0x5865F2,
        )
        await message.channel.send(embed=embed, view=SelectorServidorView(message.author.id))
        return

    if low == "jugar" or low.startswith("jugar "):
        arg_juego = contenido[5:].strip()
        if not arg_juego:
            lista = ", ".join(f"`{d['nombre']}`" for d in JUEGOS.values())
            await message.channel.send(f"🎮 Usa **`jugar <juego>`**. Disponibles: {lista}")
            return

        clave, datos = _buscar_juego(arg_juego)
        if not datos:
            lista = ", ".join(f"`{d['nombre']}`" for d in JUEGOS.values())
            await message.channel.send(f"❌ No reconozco ese juego. Disponibles: {lista}")
            return

        ahora = datetime.datetime.now(datetime.timezone.utc).timestamp()
        uid = message.author.id

        # Cooldown individual por usuario: 90 segundos
        ult_user = COOLDOWN_USUARIO.get(uid, 0)
        if ahora - ult_user < 90:
            restante = int(90 - (ahora - ult_user))
            await message.channel.send(
                f"⏳ {message.author.mention}, espera **{restante}s** antes de volver a usar `jugar`.",
                delete_after=6,
            )
            return

        # Cooldown por juego: máximo 2 avisos, luego 10 minutos (600s)
        reg_juego = COOLDOWN_JUEGO.get(clave, {"count": 0, "until": 0})
        if reg_juego["until"] > ahora:
            mins = int((reg_juego["until"] - ahora) // 60) + 1
            await message.channel.send(
                f"⏳ El aviso para **{datos['nombre']}** está en enfriamiento. Vuelve a intentarlo en **{mins} min**.",
                delete_after=8,
            )
            return

        guild = message.guild
        canal_destino = None
        slug_objetivo = datos["canal"].lower()
        for ch in guild.text_channels:
            nombre_limpio = re.sub(r"[^a-z0-9]", "", ch.name.lower())
            if slug_objetivo in nombre_limpio:
                canal_destino = ch
                break
        if canal_destino is None:
            canal_destino = message.channel

        rol = discord.utils.get(guild.roles, name=datos["rol"])
        mencion_rol = rol.mention if rol else f"**@{datos['rol']}**"

        COOLDOWN_USUARIO[uid] = ahora
        nuevo_count = reg_juego["count"] + 1
        if nuevo_count >= 2:
            COOLDOWN_JUEGO[clave] = {"count": 0, "until": ahora + 600}
        else:
            COOLDOWN_JUEGO[clave] = {"count": nuevo_count, "until": 0}

        embed_jugar = discord.Embed(
            title=f"{datos['emoji']} ¡SE BUSCA GENTE PARA {datos['nombre'].upper()}!",
            description=f"{message.author.mention} está buscando gente para echar unas partidas a **{datos['nombre']}**.",
            color=0x2ECC71,
        )
        await canal_destino.send(
            content=mencion_rol,
            embed=embed_jugar,
            allowed_mentions=discord.AllowedMentions(roles=True),
        )
        if canal_destino.id != message.channel.id:
            await message.channel.send(
                f"✅ Aviso enviado en {canal_destino.mention} para **{datos['nombre']}**.",
                delete_after=6,
            )
        return

    await bot.process_commands(message)


# ==========================================================
# COMANDOS CON PREFIJO !
# ==========================================================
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
            "Pulsa en los botones de abajo para **poner o quitar** el rol de cada juego.\n"
            "Así recibirás aviso cuando alguien busque gente con `jugar <juego>`."
        ),
        color=0x5865F2,
    )
    embed.set_footer(text="CHARLETA⭐ • Sistema de Auto-Roles")
    await ctx.send(embed=embed, view=RolesJuegosView())


@bot.command(name="estado")
async def cmd_estado(ctx):
    if not SERVIDORES_FIVEM:
        await ctx.send("⚠️ No hay servidores configurados.")
        return

    embed = discord.Embed(
        title="📡 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x3498DB,
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        api_data = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        if api_data and api_data.get("online"):
            val = (
                f"🟢 **Online** — `{api_data.get('jugadores', 0)}/{api_data.get('max', 0)}` jugadores\n"
                f"⏳ **Cola:** `{api_data.get('cola', '0')}` • 💻 `{info.get('connect', '')}`"
            )
        else:
            val = f"🔴 **Offline / Sin respuesta**\n💻 `{info.get('connect', '')}`"
        embed.add_field(name=f"🎮 {nombre}", value=val, inline=False)

    await ctx.send(embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx, accion: str = ""):
    if accion.lower().strip() == "editar":
        if not ctx.author.guild_permissions.administrator:
            await ctx.send("❌ Solo administradores pueden actualizar el canal de reinicios.", delete_after=5)
            return
        try:
            await ctx.message.delete()
        except Exception:
            pass

        canal = bot.get_channel(CANAL_REINICIOS_ID)
        if canal is None:
            try:
                canal = await bot.fetch_channel(CANAL_REINICIOS_ID)
            except Exception:
                await ctx.send("❌ No encuentro el canal de reinicios.", delete_after=5)
                return

        embed = discord.Embed(
            title="⏰ HORARIOS DE REINICIO - FIVEM",
            description="Horarios oficiales en hora española (`Europe/Madrid`).\nConsulta la cuenta atrás en vivo con `!reinicios`.",
            color=0xF1C40F,
        )
        for nombre, info in SERVIDORES_FIVEM.items():
            reins = info.get("reinicios", [])
            if reins:
                prox = calcular_proximo_reinicio(reins)
                horarios_fmt = " • ".join(f"`{h}`" for h in reins)
                val = f"🕒 **Horas:** {horarios_fmt}\n⏳ **Próximo:** {prox}"
            else:
                val = "🕒 **Horas:** Sin reinicios programados"
            embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)

        async for msg in canal.history(limit=15):
            if msg.author == bot.user and msg.embeds:
                await msg.edit(embed=embed)
                await ctx.send("✅ Tabla de reinicios actualizada.", delete_after=5)
                return
        await canal.send(embed=embed)
        await ctx.send("✅ Tabla de reinicios publicada.", delete_after=5)
        return

    embed = discord.Embed(
        title="⏰ CUENTA ATRÁS DE REINICIOS (HORA ESPAÑOLA)",
        color=0xF1C40F,
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        reins = info.get("reinicios", [])
        if reins:
            prox = calcular_proximo_reinicio(reins)
            horarios_fmt = " • ".join(f"`{h}`" for h in reins)
            val = f"🕒 **Horas:** {horarios_fmt}\n🔜 **Próximo:** {prox}"
        else:
            val = "Sin reinicios programados."
        embed.add_field(name=f"🎮 {nombre}", value=val, inline=False)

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
    await ctx.send("✅ Cooldowns de `jugar` reseteados.", delete_after=5)


@bot.command(name="codigo")
@commands.has_permissions(administrator=True)
async def cmd_codigo(ctx):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    guia_juegos = (
        "**🎮 GUÍA DE CANALES DE JUEGOS**\n"
        "• Usa `jugar <juego>` (ej. `jugar fivem`, `jugar valorant`, `jugar repo`) para avisar a la gente con ese rol.\n"
        "• Consigue tus roles en `#🌈｜rangos`."
    )
    guia_fivem = (
        "**🚓 GUÍA FIVEM — CHARLETA⭐**\n"
        "• Escribe `ip` para desplegar los servidores y conectarte en 1 clic.\n"
        "• Escribe `!estado` para ver jugadores y cola en vivo.\n"
        "• Escribe `!reinicios` para ver cuánto falta para el próximo reinicio."
    )
    guia_voz = (
        "**🔊 GUÍA DE CUEVAS DE VOZ**\n"
        "• Entra en **➕ Crear Cueva** para generar tu sala privada temporal.\n"
        "• Cuando todos salgan de la sala, se borrará automáticamente."
    )
    await ctx.send(f"```md\n{guia_juegos}\n```\n```md\n{guia_fivem}\n```\n```md\n{guia_voz}\n```")


# ==========================================================
# CARGA DE MÓDULOS OPCIONALES (IA Y SUSTO)
# ==========================================================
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
except ImportError:
    print("ℹ️ Módulo ia_charleta no encontrado (modo sin IA).")
except Exception as e:
    print(f"⚠️ Error cargando ia_charleta: {e}")

try:
    import susto_charleta
    susto_charleta.registrar_susto(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except ImportError:
    print("ℹ️ Módulo susto_charleta no encontrado.")
except Exception as e:
    print(f"⚠️ Error cargando susto_charleta: {e}")


# ==========================================================
# ARRANQUE PRINCIPAL
# ==========================================================
if __name__ == "__main__":
    t = threading.Thread(target=iniciar_flask, daemon=True)
    t.start()

    token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN") or os.getenv("BOT_TOKEN")
    if not token:
        print("❌ ERROR: Falta la variable de entorno DISCORD_TOKEN / TOKEN.")
        sys.exit(1)

    bot.run(token.strip())
