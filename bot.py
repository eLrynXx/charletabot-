import os
import re
import sys
import json
import time
import asyncio
import threading
import datetime
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error
import discord
from discord.ext import commands, tasks
from flask import Flask

try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
CANAL_CREAR_CUEVA_ID = 1477020168679981260

# Servidores FiveM oficiales permanentes con sus codigos cfx.re reales
SERVIDORES_FIVEM = {
    "Oryzon RP": {
        "cfx_id": "devmyj",
        "url": "https://cfx.re/join/devmyj",
        "url_join": "https://cfx.re/join/devmyj",
        "connect": "connect cfx.re/join/devmyj",
        "reinicios": ["06:00", "14:00", "22:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/devmyj/0.png",
        "color": 0xE67E22,
    },
    "Check point": {
        "cfx_id": "33bye8",
        "url": "https://cfx.re/join/33bye8",
        "url_join": "https://cfx.re/join/33bye8",
        "connect": "connect cfx.re/join/33bye8",
        "reinicios": ["05:00", "13:00", "21:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/33bye8/0.png",
        "color": 0x3498DB,
    },
    "Origen LS": {
        "cfx_id": "krkbr6",
        "url": "https://cfx.re/join/krkbr6",
        "url_join": "https://cfx.re/join/krkbr6",
        "connect": "connect cfx.re/join/krkbr6",
        "reinicios": ["04:00", "12:00", "20:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/krkbr6/0.png",
        "color": 0x2ECC71,
    },
}

# Juegos exactos del servidor ([ 🎮 ] JUEGOS [ 🎮 ])
JUEGOS = {
    "fivem": {
        "nombre": "FiveM",
        "emoji": "🚗",
        "rol": "FiveM",
        "canales": ["fivem"],
        "alias": ["fivem", "gta", "gtav", "roleplay", "rp"],
    },
    "fortnite": {
        "nombre": "Fortnite",
        "emoji": "🔫",
        "rol": "Fortnite",
        "canales": ["fornite", "fortnite"],
        "alias": ["fornite", "fortnite", "fn"],
    },
    "repo": {
        "nombre": "R.E.P.O.",
        "emoji": "👻",
        "rol": "R.E.P.O.",
        "canales": ["repo"],
        "alias": ["repo", "r.e.p.o", "r.e.p.o."],
    },
    "minecraft": {
        "nombre": "Minecraft",
        "emoji": "⛏️",
        "rol": "Minecraft",
        "canales": ["minecraft"],
        "alias": ["minecraft", "mc", "maincra"],
    },
    "valorant": {
        "nombre": "Valorant",
        "emoji": "🎯",
        "rol": "Valorant",
        "canales": ["valorant"],
        "alias": ["valorant", "valo"],
    },
    "amongus": {
        "nombre": "Among Us",
        "emoji": "🚀",
        "rol": "Among Us",
        "canales": ["amongus", "among-us"],
        "alias": ["amongus", "among us", "among"],
    },
    "phasmophobia": {
        "nombre": "Phasmophobia",
        "emoji": "🔦",
        "rol": "Phasmophobia",
        "canales": ["phasmofobia", "phasmophobia"],
        "alias": ["phasmofobia", "phasmophobia", "phasmo", "fasmo"],
    },
    "lol": {
        "nombre": "LoL",
        "emoji": "⚔️",
        "rol": "LoL",
        "canales": ["lol"],
        "alias": ["lol", "league of legends", "league"],
    },
    "deadbydaylight": {
        "nombre": "Dead by Daylight",
        "emoji": "🪝",
        "rol": "Dead by Daylight",
        "canales": ["deadbydaylight", "dead-by-daylight"],
        "alias": ["deadbydaylight", "dead by daylight", "dbd"],
    },
}

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}
CUEVAS_ACTIVAS = {}

# Configuracion de estadisticas / contadores arriba del servidor
NOMBRE_CAT_STATS = "[ 📊 ] ESTADÍSTICAS [ 📊 ]"
PREFIJOS_CONTADORES = {
    "miembros": "👥┆ᴍɪᴇᴍʙʀᴏꜱ:",
    "online": "🟢┆ᴇɴ-ʟɪɴᴇᴀ:",
    "voz": "🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ:",
    "Oryzon RP": "🎮┆ᴏʀʏᴢᴏɴ-ʀᴘ:",
    "Check point": "🎮┆ᴄʜᴇᴄᴋ-ᴘᴏɪɴᴛ:",
    "Origen LS": "🎮┆ᴏʀɪɢᴇɴ-ʟꜱ:",
}

# Servidor web minimo para mantener activo el servicio en Render
app = Flask(__name__)


@app.route("/")
def home():
    return "CharletaBot activo", 200


def _iniciar_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


threading.Thread(target=_iniciar_flask, daemon=True).start()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.presences = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


def consultar_api_fivem(cfx_id):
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
        with urllib.request.urlopen(req, timeout=7) as resp:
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


def construir_embed_servidor(nombre, info, estado):
    url_srv = info.get("url") or info.get("url_join") or ""
    connect_cmd = info.get("connect") or (f"connect {url_srv}" if url_srv else "")
    color = info.get("color", 0x2ECC71)
    logo = info.get("logo")
    reins = info.get("reinicios", [])

    embed = discord.Embed(
        title=f"🎮 {nombre}",
        color=color if estado.get("online") else 0xE74C3C,
    )
    if logo:
        embed.set_thumbnail(url=logo)

    if estado.get("online"):
        jug = estado.get("jugadores", 0)
        mx = estado.get("max", 0)
        cola = estado.get("cola", "0")
        estado_txt = f"🟢 **Online** — `{jug}/{mx}` jugadores"
        if str(cola) not in ("0", "", "None"):
            estado_txt += f" (Cola: `{cola}`)"
    else:
        estado_txt = "🔴 **Offline / Sin respuesta**"

    embed.add_field(name="Estado en vivo", value=estado_txt, inline=False)
    if connect_cmd:
        embed.add_field(name="Consola F8", value=f"```{connect_cmd}```", inline=False)
    if reins:
        prox = calcular_proximo_reinicio(reins)
        horas_fmt = " • ".join(f"`{h}`" for h in reins)
        embed.add_field(
            name="⏰ Reinicios (Hora España)",
            value=f"{horas_fmt}\n**Próximo:** {prox}",
            inline=False,
        )
    embed.set_footer(text="CHARLETA⭐ • Consulta en tiempo real")
    return embed


class ConectarServidorView(discord.ui.View):
    def __init__(self, url_srv):
        super().__init__(timeout=180)
        if url_srv and url_srv.startswith("http"):
            self.add_item(
                discord.ui.Button(
                    label="Entrar directo a FiveM",
                    emoji="🚀",
                    style=discord.ButtonStyle.link,
                    url=url_srv,
                )
            )


class MenuServidoresSelect(discord.ui.Select):
    def __init__(self, author_id):
        self.author_id = author_id
        opciones = []
        for nombre, info in list(SERVIDORES_FIVEM.items())[:25]:
            opciones.append(
                discord.SelectOption(
                    label=nombre[:100],
                    description=(info.get("connect") or info.get("url") or "Ver IP y estado")[:100],
                    emoji="🎮",
                )
            )
        if not opciones:
            opciones.append(discord.SelectOption(label="Sin servidores", description="No hay servidores configurados"))
        super().__init__(
            placeholder="Elige un servidor de FiveM...",
            min_values=1,
            max_values=1,
            options=opciones,
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("Escribe `ip` tú mismo para abrir tu propio menú.", ephemeral=True)
            return
        elegido = self.values[0]
        if elegido not in SERVIDORES_FIVEM:
            await interaction.response.send_message("Ese servidor ya no está en la lista.", ephemeral=True)
            return
        await interaction.response.defer()
        info = SERVIDORES_FIVEM[elegido]
        estado = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        embed = construir_embed_servidor(elegido, info, estado)
        url_srv = info.get("url") or info.get("url_join") or ""
        await interaction.edit_original_response(embed=embed, view=ConectarServidorView(url_srv))


class MenuServidoresView(discord.ui.View):
    def __init__(self, author_id):
        super().__init__(timeout=180)
        self.add_item(MenuServidoresSelect(author_id))


class RolesJuegosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for clave, datos in JUEGOS.items():
            btn = discord.ui.Button(
                label=datos["nombre"],
                emoji=datos["emoji"],
                style=discord.ButtonStyle.secondary,
                custom_id=f"rol_juego_{clave}",
            )
            btn.callback = self._crear_callback(clave)
            self.add_item(btn)

    def _crear_callback(self, clave):
        async def callback(interaction: discord.Interaction):
            guild = interaction.guild
            member = interaction.user
            if not guild or not isinstance(member, discord.Member):
                return
            datos = JUEGOS[clave]
            nombre_rol = datos["rol"]
            rol = discord.utils.find(lambda r: r.name.lower() == nombre_rol.lower(), guild.roles)
            if rol is None:
                try:
                    rol = await guild.create_role(name=nombre_rol, reason="Rol de juego automático")
                except Exception:
                    await interaction.response.send_message(
                        f"❌ No tengo permisos para crear el rol **{nombre_rol}**.",
                        ephemeral=True,
                    )
                    return

            try:
                if rol in member.roles:
                    await member.remove_roles(rol, reason="Auto-rol juegos")
                    await interaction.response.send_message(
                        f"➖ Te has quitado el rol **{rol.name}**.",
                        ephemeral=True,
                    )
                else:
                    await member.add_roles(rol, reason="Auto-rol juegos")
                    await interaction.response.send_message(
                        f"✅ Te has puesto el rol **{rol.name}**.",
                        ephemeral=True,
                    )
            except Exception:
                await interaction.response.send_message(
                    "❌ No pude modificar tu rol (revisa que el rol de CharletaBot esté por encima).",
                    ephemeral=True,
                )

        return callback


class ControlCuevaView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _es_dueno_cueva(self, interaction: discord.Interaction):
        canal = interaction.channel
        if not isinstance(canal, discord.VoiceChannel):
            return False
        dueno_id = CUEVAS_ACTIVAS.get(canal.id)
        return dueno_id == interaction.user.id or interaction.user.guild_permissions.administrator

    @discord.ui.button(label="Bloquear / Abrir", emoji="🔒", style=discord.ButtonStyle.secondary, custom_id="cueva_lock_btn")
    async def toggle_lock(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno_cueva(interaction):
            await interaction.response.send_message("❌ Solo el creador de esta cueva puede gestionarla.", ephemeral=True)
            return
        canal = interaction.channel
        everyone = interaction.guild.default_role
        overwrite = canal.overwrites_for(everyone)
        if overwrite.connect is False:
            overwrite.connect = None
            await canal.set_permissions(everyone, overwrite=overwrite)
            await interaction.response.send_message("🔓 **Cueva abierta** para todo el mundo.", ephemeral=True)
        else:
            overwrite.connect = False
            await canal.set_permissions(everyone, overwrite=overwrite)
            await interaction.response.send_message("🔒 **Cueva bloqueada.** Solo quienes estén dentro o tengan permiso pueden entrar.", ephemeral=True)

    @discord.ui.button(label="+1 Hueco", emoji="➕", style=discord.ButtonStyle.secondary, custom_id="cueva_plus_btn")
    async def subir_limite(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno_cueva(interaction):
            await interaction.response.send_message("❌ Solo el creador de esta cueva puede gestionarla.", ephemeral=True)
            return
        canal = interaction.channel
        nuevo = min(99, (canal.user_limit or len(canal.members)) + 1)
        await canal.edit(user_limit=nuevo)
        await interaction.response.send_message(f"👥 Límite ajustado a **{nuevo}** personas.", ephemeral=True)

    @discord.ui.button(label="-1 Hueco", emoji="➖", style=discord.ButtonStyle.secondary, custom_id="cueva_minus_btn")
    async def bajar_limite(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno_cueva(interaction):
            await interaction.response.send_message("❌ Solo el creador de esta cueva puede gestionarla.", ephemeral=True)
            return
        canal = interaction.channel
        actual = canal.user_limit or len(canal.members)
        nuevo = max(1, actual - 1)
        await canal.edit(user_limit=nuevo)
        await interaction.response.send_message(f"👥 Límite ajustado a **{nuevo}** personas.", ephemeral=True)


async def actualizar_contadores_guild(guild: discord.Guild):
    cat = discord.utils.get(guild.categories, name=NOMBRE_CAT_STATS)
    if cat is None:
        return False

    total_miembros = guild.member_count or len(guild.members)
    en_linea = sum(1 for m in guild.members if not m.bot and m.status != discord.Status.offline)
    en_voz = sum(len([m for m in vc.members if not m.bot]) for vc in guild.voice_channels)

    estados_fivem = {}
    for srv_nombre in ("Oryzon RP", "Check point", "Origen LS"):
        info = SERVIDORES_FIVEM.get(srv_nombre)
        if info:
            st = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
            if st.get("online"):
                estados_fivem[srv_nombre] = f"{st.get('jugadores', 0)}/{st.get('max', 0)}"
            else:
                estados_fivem[srv_nombre] = "Offline"

    objetivos = {
        PREFIJOS_CONTADORES["miembros"]: f"{PREFIJOS_CONTADORES['miembros']} {total_miembros}",
        PREFIJOS_CONTADORES["online"]: f"{PREFIJOS_CONTADORES['online']} {en_linea}",
        PREFIJOS_CONTADORES["voz"]: f"{PREFIJOS_CONTADORES['voz']} {en_voz}",
        PREFIJOS_CONTADORES["Oryzon RP"]: f"{PREFIJOS_CONTADORES['Oryzon RP']} {estados_fivem.get('Oryzon RP', 'Offline')}",
        PREFIJOS_CONTADORES["Check point"]: f"{PREFIJOS_CONTADORES['Check point']} {estados_fivem.get('Check point', 'Offline')}",
        PREFIJOS_CONTADORES["Origen LS"]: f"{PREFIJOS_CONTADORES['Origen LS']} {estados_fivem.get('Origen LS', 'Offline')}",
    }

    for canal in cat.voice_channels:
        for prefijo, nuevo_nombre in objetivos.items():
            if canal.name.startswith(prefijo):
                if canal.name != nuevo_nombre:
                    try:
                        await canal.edit(name=nuevo_nombre)
                    except Exception:
                        pass
                break
    return True


@tasks.loop(minutes=6)
async def bucle_contadores():
    await bot.wait_until_ready()
    for guild in bot.guilds:
        try:
            await actualizar_contadores_guild(guild)
        except Exception:
            pass


@bot.event
async def on_ready():
    bot.add_view(RolesJuegosView())
    bot.add_view(ControlCuevaView())
    if not bucle_contadores.is_running():
        bucle_contadores.start()
    print(f"✅ CharletaBot conectado como {bot.user}")


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if member.bot:
        return

    # Crear cueva temporal al entrar al canal creador
    if after.channel and after.channel.id == CANAL_CREAR_CUEVA_ID:
        guild = member.guild
        cat = after.channel.category
        nombre_cueva = f"🔊┆ᴄᴜᴇᴠᴀ ᴅᴇ {member.display_name[:18]}"
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
            member: discord.PermissionOverwrite(manage_channels=True, move_members=True, connect=True),
            guild.me: discord.PermissionOverwrite(manage_channels=True, move_members=True, connect=True),
        }
        try:
            nueva = await guild.create_voice_channel(
                name=nombre_cueva,
                category=cat,
                overwrites=overwrites,
                reason="Cueva de voz temporal",
            )
            CUEVAS_ACTIVAS[nueva.id] = member.id
            await member.move_to(nueva)
            embed = discord.Embed(
                title="🔊 PANEL DE CONTROL DE TU CUEVA",
                description="Usa los botones de abajo para cerrar la cueva o cambiar el límite de personas.",
                color=0x5865F2,
            )
            await nueva.send(content=member.mention, embed=embed, view=ControlCuevaView())
        except Exception:
            pass

    # Borrar cueva temporal cuando queda vacía
    if before.channel and before.channel.id in CUEVAS_ACTIVAS:
        humanos = [m for m in before.channel.members if not m.bot]
        if len(humanos) == 0:
            CUEVAS_ACTIVAS.pop(before.channel.id, None)
            try:
                await before.channel.delete(reason="Cueva de voz vacía")
            except Exception:
                pass


@bot.command(name="contador")
@commands.has_permissions(administrator=True)
async def cmd_contador(ctx: commands.Context, accion: str = "crear"):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    accion = accion.lower().strip()
    guild = ctx.guild

    if accion == "borrar":
        cat = discord.utils.get(guild.categories, name=NOMBRE_CAT_STATS)
        if not cat:
            msg = await ctx.send("⚠️ No existe ninguna categoría de estadísticas.")
            await msg.delete(delay=4)
            return
        for ch in list(cat.channels):
            try:
                await ch.delete(reason="Eliminando contadores")
            except Exception:
                pass
        try:
            await cat.delete(reason="Eliminando categoría de contadores")
        except Exception:
            pass
        msg = await ctx.send("🗑️ **Contadores eliminados.**")
        await msg.delete(delay=4)
        return

    if accion == "actualizar":
        ok = await actualizar_contadores_guild(guild)
        msg = await ctx.send("✅ **Contadores actualizados.**" if ok else "⚠️ Primero créalos con `!contador crear`.")
        await msg.delete(delay=4)
        return

    # Crear categoría y canales de estadísticas arriba del todo
    cat = discord.utils.get(guild.categories, name=NOMBRE_CAT_STATS)
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True),
    }
    if cat is None:
        cat = await guild.create_category(name=NOMBRE_CAT_STATS, overwrites=overwrites, position=0)

    existentes = [c.name for c in cat.voice_channels]
    for clave, prefijo in PREFIJOS_CONTADORES.items():
        if not any(n.startswith(prefijo) for n in existentes):
            await guild.create_voice_channel(
                name=f"{prefijo} ...",
                category=cat,
                overwrites=overwrites,
                reason="Contador en vivo",
            )

    await actualizar_contadores_guild(guild)
    msg = await ctx.send("✅ **Contadores en vivo creados arriba del servidor** (se actualizan cada 6 minutos).")
    await msg.delete(delay=5)


@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def cmd_roles(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 SELECCIÓN DE ROLES — JUEGOS",
        description=(
            "Pulsa en los juegos a los que sueles jugar para recibir avisos cuando alguien monte grupo con `jugar <juego>`.\n"
            "*(Si vuelves a pulsar un botón, se te quitará el rol).* "
        ),
        color=0x5865F2,
    )
    lista_txt = "\n".join(f"{d['emoji']} **{d['nombre']}**" for d in JUEGOS.values())
    embed.add_field(name="Juegos disponibles", value=lista_txt, inline=False)
    embed.set_footer(text="CHARLETA⭐ • Auto-asignación de roles")
    await ctx.send(embed=embed, view=RolesJuegosView())


@bot.command(name="estado")
async def cmd_estado(ctx: commands.Context):
    msg_espera = await ctx.send("📡 Consultando servidores en vivo...")
    embed = discord.Embed(
        title="📡 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x2ECC71,
        timestamp=datetime.datetime.now(ZONA_ES),
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        estado = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        connect_cmd = info.get("connect", "")
        if estado.get("online"):
            jug = estado.get("jugadores", 0)
            mx = estado.get("max", 0)
            cola = estado.get("cola", "0")
            linea = f"🟢 **Online** — `{jug}/{mx}` jugadores"
            if str(cola) not in ("0", "", "None"):
                linea += f" (Cola: `{cola}`)"
        else:
            linea = "🔴 **Offline / Sin respuesta**"
        if connect_cmd:
            linea += f"\n```{connect_cmd}```"
        embed.add_field(name=f"🎮 {nombre}", value=linea, inline=False)

    embed.set_footer(text="CHARLETA⭐ • Datos en tiempo real")
    await msg_espera.edit(content=None, embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx: commands.Context, modo: str = ""):
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — FIVEM",
        description="Horarios en hora española (`Europe/Madrid`).",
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

    embed.set_footer(text="CHARLETA⭐ • Hora española")

    if modo.lower().strip() == "editar" and ctx.author.guild_permissions.administrator:
        try:
            await ctx.message.delete()
        except Exception:
            pass
        canal = bot.get_channel(CANAL_REINICIOS_ID) or await bot.fetch_channel(CANAL_REINICIOS_ID)
        async for msg in canal.history(limit=15):
            if msg.author == bot.user and msg.embeds:
                await msg.edit(embed=embed)
                aviso = await ctx.send("✅ Tabla de `#reinicios-fivem` actualizada.")
                await aviso.delete(delay=4)
                return
        await canal.send(embed=embed)
        aviso = await ctx.send("✅ Tabla publicada en `#reinicios-fivem`.")
        await aviso.delete(delay=4)
        return

    await ctx.send(embed=embed)


@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx: commands.Context):
    COOLDOWN_USUARIO.clear()
    COOLDOWN_JUEGO.clear()
    try:
        await ctx.message.delete()
    except Exception:
        pass
    msg = await ctx.send("✅ **Cooldowns de `jugar` reseteados.**")
    await msg.delete(delay=4)


@bot.command(name="codigo")
@commands.has_permissions(administrator=True)
async def cmd_codigo(ctx: commands.Context):
    try:
        await ctx.message.delete()
    except Exception:
        pass
    guia = (
        "**📋 GUÍAS DEL SERVIDOR CHARLETA⭐**\n"
        "• Usa `ip` en el chat para ver los servidores de FiveM y conectarte directo.\n"
        "• Usa `!estado` para ver jugadores conectados en vivo y `!reinicios` para la cuenta atrás.\n"
        "• Usa `jugar <juego>` (ej. `jugar fivem`, `jugar repo`, `jugar valorant`) para avisar a la gente con ese rol en su canal.\n"
        "• Entra en **➕ Crear Cueva** para generar tu sala de voz privada con panel de control."
    )
    await ctx.send(guia)


def _resolver_juego(texto_juego):
    buscado = texto_juego.lower().strip()
    for clave, datos in JUEGOS.items():
        if buscado == clave or buscado in datos["alias"] or buscado == datos["nombre"].lower():
            return clave, datos
    return None, None


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = message.content.strip()
    contenido_low = contenido.lower()

    # Comandos privados por Mensaje Directo exclusivos para OWNER_ID (1476943581276147743)
    if message.guild is None and message.author.id == OWNER_ID:
        partes = contenido.split()
        if partes:
            cmd_md = partes[0].lower()

            if cmd_md == "!suspense":
                quitado = False
                for g in bot.guilds:
                    m = g.get_member(OWNER_ID)
                    if m and m.is_timed_out():
                        try:
                            await m.timeout(None)
                            quitado = True
                        except Exception:
                            pass
                if quitado:
                    aviso = await message.channel.send("✅ Aislamiento retirado.")
                    await aviso.delete(delay=3)
                else:
                    aviso = await message.channel.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")
                    await aviso.delete(delay=3)
                return

            if cmd_md in ("!ban", "!unban", "!kick") and len(partes) >= 2:
                try:
                    target_id = int(re.sub(r"[^0-9]", "", partes[1]))
                except Exception:
                    await message.channel.send("❌ ID numérica no válida.")
                    return
                motivo = " ".join(partes[2:]) if len(partes) > 2 else "Acción administrativa"

                ejecutado = False
                for g in bot.guilds:
                    yo = g.get_member(OWNER_ID)
                    if not yo or not yo.guild_permissions.administrator:
                        continue
                    try:
                        if cmd_md == "!ban":
                            await g.ban(discord.Object(id=target_id), reason=motivo, delete_message_days=0)
                            await message.channel.send(f"🔨 Usuario `{target_id}` baneado en **{g.name}**.")
                            ejecutado = True
                        elif cmd_md == "!unban":
                            await g.unban(discord.Object(id=target_id), reason=motivo)
                            await message.channel.send(f"🔓 Usuario `{target_id}` desbaneado en **{g.name}**.")
                            ejecutado = True
                        elif cmd_md == "!kick":
                            miembro = g.get_member(target_id) or await g.fetch_member(target_id)
                            if miembro:
                                await miembro.kick(reason=motivo)
                                await message.channel.send(f"👢 Usuario `{target_id}` expulsado de **{g.name}**.")
                                ejecutado = True
                    except Exception as e:
                        await message.channel.send(f"❌ Error en **{g.name}**: `{e}`")
                        return
                if not ejecutado:
                    await message.channel.send("⚠️ No se pudo ejecutar la acción (verifica que estás dentro del servidor con permisos de admin).")
                return

    # Comando sin prefijo: ip
    if message.guild is not None and contenido_low == "ip":
        embed = discord.Embed(
            title="🌐 SERVIDORES FIVEM — CHARLETA⭐",
            description="Selecciona un servidor en el desplegable de abajo para ver su **estado en vivo**, su **IP de consola F8** y el **botón de conexión directa**.",
            color=0x5865F2,
        )
        await message.channel.send(embed=embed, view=MenuServidoresView(message.author.id))
        return

    # Comando sin prefijo: jugar <juego> [mensaje opcional]
    if message.guild is not None and (contenido_low == "jugar" or contenido_low.startswith("jugar ")):
        partes = contenido.split(None, 2)
        if len(partes) < 2:
            lista = ", ".join(f"`{k}`" for k in JUEGOS.keys())
            aviso = await message.channel.send(f"🎮 Usa `jugar <juego>` (ej. `jugar fivem`, `jugar repo`). Disponibles: {lista}")
            await aviso.delete(delay=8)
            return

        clave_juego, datos_juego = _resolver_juego(partes[1])
        if not datos_juego:
            aviso = await message.channel.send(f"❌ No reconozco el juego `{partes[1]}`.")
            await aviso.delete(delay=6)
            return

        ahora = time.time()
        uid = message.author.id
        es_admin = message.author.guild_permissions.administrator

        if not es_admin:
            ult_user = COOLDOWN_USUARIO.get(uid, 0)
            if ahora - ult_user < 90:
                rest = int(90 - (ahora - ult_user))
                aviso = await message.channel.send(f"⏳ Espera **{rest}s** antes de volver a lanzar otro aviso de `jugar`.")
                await aviso.delete(delay=5)
                return

            info_cd = COOLDOWN_JUEGO.get(clave_juego, {"count": 0, "bloqueado_hasta": 0})
            if ahora < info_cd.get("bloqueado_hasta", 0):
                rest_m = int((info_cd["bloqueado_hasta"] - ahora) // 60) + 1
                aviso = await message.channel.send(f"⏳ Ese juego ya se avisó 2 veces seguidas. Disponible de nuevo en **{rest_m} min**.")
                await aviso.delete(delay=6)
                return

        guild = message.guild
        rol = discord.utils.find(lambda r: r.name.lower() == datos_juego["rol"].lower(), guild.roles)
        if rol is None:
            try:
                rol = await guild.create_role(name=datos_juego["rol"], reason="Rol creado por comando jugar")
            except Exception:
                pass

        canal_destino = None
        for ch in guild.text_channels:
            ch_norm = ch.name.lower()
            if any(c_alias in ch_norm for c_alias in datos_juego["canales"]):
                canal_destino = ch
                break
        if canal_destino is None:
            canal_destino = message.channel

        nota = f" — *{partes[2]}*" if len(partes) > 2 else ""
        mencion_rol = rol.mention if rol else f"**@{datos_juego['rol']}**"

        try:
            await message.delete()
        except Exception:
            pass

        embed = discord.Embed(
            title=f"{datos_juego['emoji']} ¡A JUGAR A {datos_juego['nombre'].upper()}!",
            description=f"{message.author.mention} está buscando gente para darle a **{datos_juego['nombre']}**{nota}",
            color=0x2ECC71,
        )
        if message.author.voice and message.author.voice.channel:
            embed.add_field(
                name="🔊 Sala de voz",
                value=f"Está conectado en {message.author.voice.channel.mention}",
                inline=False,
            )
        await canal_destino.send(content=mencion_rol, embed=embed)

        if not es_admin:
            COOLDOWN_USUARIO[uid] = ahora
            info_cd = COOLDOWN_JUEGO.get(clave_juego, {"count": 0, "bloqueado_hasta": 0})
            nuevo_count = info_cd.get("count", 0) + 1
            if nuevo_count >= 2:
                COOLDOWN_JUEGO[clave_juego] = {"count": 0, "bloqueado_hasta": ahora + 600}
            else:
                COOLDOWN_JUEGO[clave_juego] = {"count": nuevo_count, "bloqueado_hasta": 0}

        if canal_destino.id != message.channel.id:
            conf = await message.channel.send(f"✅ Aviso enviado en {canal_destino.mention}.")
            await conf.delete(delay=4)
        return

    await bot.process_commands(message)


# Carga modular opcional de IA y utilidades adicionales
try:
    import ia_charleta
    if hasattr(ia_charleta, "registrar_ia"):
        ia_charleta.registrar_ia(
            bot,
            servidores_fivem=SERVIDORES_FIVEM,
            juegos=JUEGOS,
            cooldown_usuario=COOLDOWN_USUARIO,
            cooldown_juego=COOLDOWN_JUEGO,
        )
        print("✅ Módulo ia_charleta cargado correctamente.")
except Exception as e:
    print(f"⚠️ Módulo ia_charleta no cargado: {e}")

try:
    import susto_charleta
    if hasattr(susto_charleta, "registrar_susto"):
        susto_charleta.registrar_susto(bot)
        print("✅ Módulo susto_charleta cargado correctamente.")
except Exception as e:
    print(f"⚠️ Módulo susto_charleta no cargado: {e}")


TOKEN = (os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN") or os.getenv("BOT_TOKEN") or "").strip()
if not TOKEN:
    print("❌ ERROR: Falta la variable de entorno DISCORD_TOKEN / TOKEN.")
    sys.exit(1)

bot.run(TOKEN)
