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
import discord
from discord.ext import commands, tasks
from flask import Flask

try:
    from curl_cffi import requests as cffi_requests
    TIENE_CURL_CFFI = True
except Exception:
    cffi_requests = None
    TIENE_CURL_CFFI = False

sys.stdout.reconfigure(line_buffering=True)

ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743
OCULTAR_STATS_ID = 933767465580777513

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566

NOMBRE_CAT_STATS = "[ 📊 ] ESTADÍSTICAS [ 📊 ]"
NOMBRE_CAT_BIENVENIDOS = "[ 😁 ] BIENVENIDOS- [ 🥵 ]"
NOMBRE_CANAL_CREADOR_CUEVA = "➕ Crear Cueva"
ARCHIVO_SERVIDORES = "servidores_fivem.json"

SERVIDORES_DEFAULT = {
    "Oryzon RP": {
        "cfx_id": "devmyj",
        "url": "https://cfx.re/join/devmyj",
        "url_join": "https://cfx.re/join/devmyj",
        "connect": "connect cfx.re/join/devmyj",
        "reinicios": ["06:00", "14:00", "22:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/devmyj/0.png",
        "color": 0x9B59B6,
    },
    "Check point": {
        "cfx_id": "33bye8",
        "url": "https://cfx.re/join/33bye8",
        "url_join": "https://cfx.re/join/33bye8",
        "connect": "connect cfx.re/join/33bye8",
        "reinicios": ["05:00", "13:00", "21:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/33bye8/0.png",
        "color": 0xE74C3C,
    },
    "Origen LS": {
        "cfx_id": "krkbr6",
        "url": "https://cfx.re/join/krkbr6",
        "url_join": "https://cfx.re/join/krkbr6",
        "connect": "connect cfx.re/join/krkbr6",
        "reinicios": ["08:00", "16:00", "00:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/krkbr6/0.png",
        "color": 0xF39C12,
    },
    "FamilyRP": {
        "cfx_id": "mlr53a",
        "url": "https://cfx.re/join/mlr53a",
        "url_join": "https://cfx.re/join/mlr53a",
        "connect": "connect cfx.re/join/mlr53a",
        "reinicios": ["04:00", "12:00", "20:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/mlr53a/0.png",
        "color": 0x2ECC71,
    },
}

JUEGOS = [
    {
        "id": "fivem",
        "nombre": "FiveM",
        "emoji": "🚓",
        "rol": "FiveM",
        "canal_claves": ["fivem"],
        "alias": ["fivem", "gta", "gtav", "roleplay", "rp"],
    },
    {
        "id": "fortnite",
        "nombre": "Fortnite",
        "emoji": "🔫",
        "rol": "Fortnite",
        "canal_claves": ["fornite", "fortnite"],
        "alias": ["fortnite", "fornite", "fn"],
    },
    {
        "id": "repo",
        "nombre": "R.E.P.O.",
        "emoji": "🤖",
        "rol": "R.E.P.O.",
        "canal_claves": ["repo"],
        "alias": ["repo", "r.e.p.o", "r.e.p.o."],
    },
    {
        "id": "minecraft",
        "nombre": "Minecraft",
        "emoji": "⛏️",
        "rol": "Minecraft",
        "canal_claves": ["minecraft"],
        "alias": ["minecraft", "mc", "maincra"],
    },
    {
        "id": "valorant",
        "nombre": "Valorant",
        "emoji": "🎯",
        "rol": "Valorant",
        "canal_claves": ["valorant"],
        "alias": ["valorant", "valo"],
    },
    {
        "id": "amongus",
        "nombre": "Among Us",
        "emoji": "🚀",
        "rol": "Among Us",
        "canal_claves": ["amongus", "among"],
        "alias": ["among us", "amongus", "among"],
    },
    {
        "id": "phasmophobia",
        "nombre": "Phasmophobia",
        "emoji": "👻",
        "rol": "Phasmophobia",
        "canal_claves": ["phasmofobia", "phasmophobia", "phasmo"],
        "alias": ["phasmophobia", "phasmofobia", "phasmo"],
    },
    {
        "id": "lol",
        "nombre": "LoL",
        "emoji": "⚔️",
        "rol": "LoL",
        "canal_claves": ["lol", "league"],
        "alias": ["lol", "league of legends", "league"],
    },
    {
        "id": "dbd",
        "nombre": "Dead by Daylight",
        "emoji": "🪝",
        "rol": "Dead by Daylight",
        "canal_claves": ["deadbydaylight", "dbd"],
        "alias": ["dead by daylight", "deadbydaylight", "dbd"],
    },
]

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}
CUEVAS_ACTIVAS = {}


def normalizar_servidor(nombre, info):
    if not isinstance(info, dict):
        info = {}
    url_raw = info.get("url") or info.get("url_join") or ""
    cfx_id = info.get("cfx_id") or ""
    if not cfx_id and "cfx.re/join/" in url_raw:
        cfx_id = url_raw.split("cfx.re/join/")[-1].strip().strip("/")
    if not url_raw and cfx_id:
        url_raw = f"https://cfx.re/join/{cfx_id}"
    connect_cmd = info.get("connect") or ""
    if not connect_cmd and cfx_id:
        connect_cmd = f"connect cfx.re/join/{cfx_id}"
    reinicios = info.get("reinicios")
    if not isinstance(reinicios, list):
        reinicios = []
    logo = info.get("logo")
    if not logo and cfx_id:
        logo = f"https://frontend.cfx-services.net/api/servers/icon/{cfx_id}/0.png"
    color = info.get("color") or 0x2ECC71
    return {
        "cfx_id": cfx_id,
        "url": url_raw,
        "url_join": url_raw,
        "connect": connect_cmd,
        "reinicios": reinicios,
        "logo": logo,
        "color": color,
    }


def cargar_servidores():
    datos = {}
    if os.path.exists(ARCHIVO_SERVIDORES):
        try:
            with open(ARCHIVO_SERVIDORES, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict) and raw:
                for k, v in raw.items():
                    datos[k] = normalizar_servidor(k, v)
                return datos
        except Exception:
            pass
    for k, v in SERVIDORES_DEFAULT.items():
        datos[k] = normalizar_servidor(k, dict(v))
    guardar_servidores(datos)
    return datos


def guardar_servidores(datos):
    try:
        with open(ARCHIVO_SERVIDORES, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


SERVIDORES_FIVEM = cargar_servidores()


def consultar_api_fivem(cfx_id):
    if not cfx_id:
        return {"online": False}

    api_url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers_nav = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Origin": "https://servers.fivem.net",
        "Referer": "https://servers.fivem.net/",
    }

    if TIENE_CURL_CFFI and cffi_requests is not None:
        try:
            resp = cffi_requests.get(api_url, headers=headers_nav, impersonate="chrome", timeout=8)
            if resp.status_code == 200:
                raw = resp.json()
                data = raw.get("Data", {})
                if data:
                    clients = int(data.get("clients", 0))
                    max_clients = int(data.get("sv_maxclients", 0))
                    hostname = re.sub(r"\^[0-9]", "", data.get("hostname", "")).strip()
                    vars_dict = data.get("vars", {}) or {}
                    cola = str(vars_dict.get("Queue", vars_dict.get("queue", "0")))
                    return {
                        "online": True,
                        "jugadores": clients,
                        "max": max_clients,
                        "cola": cola,
                        "nombre": hostname,
                    }
        except Exception:
            pass

    try:
        req = urllib.request.Request(api_url, headers=headers_nav)
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            data = raw.get("Data", {})
            if data:
                clients = int(data.get("clients", 0))
                max_clients = int(data.get("sv_maxclients", 0))
                hostname = re.sub(r"\^[0-9]", "", data.get("hostname", "")).strip()
                vars_dict = data.get("vars", {}) or {}
                cola = str(vars_dict.get("Queue", vars_dict.get("queue", "0")))
                return {
                    "online": True,
                    "jugadores": clients,
                    "max": max_clients,
                    "cola": cola,
                    "nombre": hostname,
                }
    except Exception:
        pass

    for lector_url in (f"https://cfx.re/join/{cfx_id}", f"https://r.jina.ai/http://cfx.re/join/{cfx_id}"):
        try:
            req = urllib.request.Request(
                lector_url,
                headers={"User-Agent": headers_nav["User-Agent"], "Accept": "text/html,*/*"},
            )
            with urllib.request.urlopen(req, timeout=7) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            m = re.search(r"people_outline\s*(\d+)", html, re.IGNORECASE)
            if not m:
                m = re.search(r"(\d+)\s*/\s*(\d+)\s*players", html, re.IGNORECASE)
            if m:
                jugs = int(m.group(1))
                max_j = int(m.group(2)) if m.lastindex and m.lastindex >= 2 else 0
                return {
                    "online": True,
                    "jugadores": jugs,
                    "max": max_j,
                    "cola": "0",
                    "nombre": "",
                }
        except Exception:
            continue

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
            candidatos.append((dt, f"{hh:02d}:{mm:02d}"))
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


def construir_embed_reinicios():
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — SERVIDORES FIVEM",
        description=(
            "Horarios oficiales en hora española (`Europe/Madrid`).\n"
            "Consulta la cuenta atrás en vivo con `!reinicios`."
        ),
        color=0xF1C40F,
    )
    if not SERVIDORES_FIVEM:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
    else:
        for nombre, info in SERVIDORES_FIVEM.items():
            reins = info.get("reinicios", [])
            if reins:
                prox = calcular_proximo_reinicio(reins)
                horarios_fmt = " • ".join(f"`{h}`" for h in reins)
                val = f"🕒 **Horas:** {horarios_fmt}\n⏳ **Próximo:** {prox}"
            else:
                val = "🕒 **Horas:** Sin reinicios programados"
            embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)
    embed.set_footer(text="CHARLETA⭐ • Actualizado en tiempo real")
    return embed


async def actualizar_canal_reinicios(bot_instance, guild=None):
    canal = bot_instance.get_channel(CANAL_REINICIOS_ID)
    if canal is None:
        try:
            canal = await bot_instance.fetch_channel(CANAL_REINICIOS_ID)
        except Exception:
            canal = None

    if canal is None and guild is not None:
        for ch in guild.text_channels:
            if "reinicio" in ch.name.lower():
                canal = ch
                break

    if canal is None:
        return False

    embed = construir_embed_reinicios()
    try:
        async for msg in canal.history(limit=20):
            if msg.author == bot_instance.user and msg.embeds:
                await msg.edit(embed=embed)
                return True
        await canal.send(embed=embed)
        return True
    except Exception:
        return False


def buscar_servidor(nombre_buscado):
    if not nombre_buscado:
        return None
    objetivo = nombre_buscado.strip().lower()
    for k in SERVIDORES_FIVEM.keys():
        if k.lower() == objetivo:
            return k
    for k in SERVIDORES_FIVEM.keys():
        if objetivo in k.lower() or k.lower() in objetivo:
            return k
    return None


def buscar_juego(texto):
    limpio = texto.strip().lower()
    for j in JUEGOS:
        if limpio == j["id"] or limpio == j["nombre"].lower() or limpio in j["alias"]:
            return j
    for j in JUEGOS:
        for a in j["alias"]:
            if a in limpio:
                return j
    return None


def es_admin_o_owner(member):
    if member is None:
        return False
    if member.id == OWNER_ID:
        return True
    perms = getattr(member, "guild_permissions", None)
    return bool(perms and perms.administrator)


class BotonConexionFiveM(discord.ui.View):
    def __init__(self, nombre, url_join):
        super().__init__(timeout=None)
        if url_join and url_join.startswith("http"):
            self.add_item(
                discord.ui.Button(
                    label=f"Conectar a {nombre}",
                    style=discord.ButtonStyle.link,
                    url=url_join,
                    emoji="🎮",
                )
            )


class SelectServidorFiveM(discord.ui.Select):
    def __init__(self):
        options = []
        for nombre, info in list(SERVIDORES_FIVEM.items())[:25]:
            reins = info.get("reinicios", [])
            desc = f"Reinicios: {', '.join(reins)}" if reins else "Servidor FiveM"
            options.append(
                discord.ui.SelectOption(
                    label=nombre,
                    description=desc[:100],
                    emoji="🌐",
                )
            )
        if not options:
            options.append(discord.ui.SelectOption(label="Sin servidores", description="Añade uno con ip añadir"))
        super().__init__(
            placeholder="Elige un servidor FiveM para ver IP y estado...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="select_servidor_fivem_v2",
        )

    async def callback(self, interaction: discord.Interaction):
        nombre = self.values[0]
        info = SERVIDORES_FIVEM.get(nombre)
        if not info:
            await interaction.response.send_message("❌ Ese servidor ya no está en la lista.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        estado = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        prox = calcular_proximo_reinicio(info.get("reinicios", [])) or "Sin programar"

        embed = discord.Embed(
            title=f"🎮 {nombre}",
            color=info.get("color", 0x2ECC71),
        )
        if info.get("logo"):
            embed.set_thumbnail(url=info["logo"])

        if estado.get("online"):
            max_j = estado.get("max", 0)
            jug_txt = f"**{estado['jugadores']}/{max_j}**" if max_j else f"**{estado['jugadores']}** conectados"
            estado_txt = f"🟢 Online ({jug_txt} • Cola: `{estado.get('cola', '0')}`)"
        else:
            estado_txt = "🟡 Sin datos en vivo ahora (puedes conectar directo)"

        embed.add_field(name="📡 Estado", value=estado_txt, inline=False)
        embed.add_field(name="🔗 Enlace directo", value=info.get("url_join") or "No configurado", inline=False)
        embed.add_field(name="💻 Consola F8", value=f"```{info.get('connect', '')}```", inline=False)
        embed.add_field(name="⏰ Próximo reinicio", value=prox, inline=False)

        vista = BotonConexionFiveM(nombre, info.get("url_join", ""))
        await interaction.followup.send(embed=embed, view=vista, ephemeral=True)


class MenuIPView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(SelectServidorFiveM())


class BotonRolJuego(discord.ui.Button):
    def __init__(self, juego):
        super().__init__(
            label=juego["nombre"],
            emoji=juego["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_{juego['id']}",
        )
        self.juego = juego

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        nombre_rol = self.juego["rol"]
        rol = discord.utils.find(lambda r: r.name.lower() == nombre_rol.lower(), guild.roles)
        if rol is None:
            try:
                rol = await guild.create_role(name=nombre_rol, mentionable=True, reason="Rol de juego automático")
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
                    f"➖ Se te ha quitado el rol **{rol.name}**.",
                    ephemeral=True,
                )
            else:
                await member.add_roles(rol, reason="Auto-rol juegos")
                await interaction.response.send_message(
                    f"✅ Se te ha asignado el rol **{rol.name}**.",
                    ephemeral=True,
                )
        except Exception:
            await interaction.response.send_message(
                "❌ No pude modificar ese rol (asegúrate de que el rol **CharletaBot** esté arriba del todo).",
                ephemeral=True,
            )


class RolesJuegosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for j in JUEGOS:
            self.add_item(BotonRolJuego(j))


class ControlCuevaView(discord.ui.View):
    def __init__(self, owner_id):
        super().__init__(timeout=None)
        self.owner_id = owner_id

    def _es_dueno(self, interaction: discord.Interaction):
        return interaction.user.id == self.owner_id or es_admin_o_owner(interaction.user)

    @discord.ui.button(label="Cerrar", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="cueva_cerrar_btn")
    async def cerrar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de la cueva puede usar esto.", ephemeral=True)
            return
        canal = interaction.channel
        if isinstance(canal, discord.VoiceChannel):
            await canal.set_permissions(interaction.guild.default_role, connect=False)
            await interaction.response.send_message("🔒 Cueva cerrada para `@everyone`.", ephemeral=True)

    @discord.ui.button(label="Abrir", emoji="🔓", style=discord.ButtonStyle.success, custom_id="cueva_abrir_btn")
    async def abrir(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de la cueva puede usar esto.", ephemeral=True)
            return
        canal = interaction.channel
        if isinstance(canal, discord.VoiceChannel):
            await canal.set_permissions(interaction.guild.default_role, connect=True)
            await interaction.response.send_message("🔓 Cueva abierta para todos.", ephemeral=True)

    @discord.ui.button(label="+1 Hueco", emoji="➕", style=discord.ButtonStyle.secondary, custom_id="cueva_mas_btn")
    async def mas_hueco(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de la cueva puede usar esto.", ephemeral=True)
            return
        canal = interaction.channel
        if isinstance(canal, discord.VoiceChannel):
            nuevo = min(99, (canal.user_limit or 0) + 1)
            await canal.edit(user_limit=nuevo)
            await interaction.response.send_message(f"👥 Límite ajustado a **{nuevo}** personas.", ephemeral=True)

    @discord.ui.button(label="-1 Hueco", emoji="➖", style=discord.ButtonStyle.secondary, custom_id="cueva_menos_btn")
    async def menos_hueco(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._es_dueno(interaction):
            await interaction.response.send_message("❌ Solo el dueño de la cueva puede usar esto.", ephemeral=True)
            return
        canal = interaction.channel
        if isinstance(canal, discord.VoiceChannel):
            nuevo = max(0, (canal.user_limit or 2) - 1)
            await canal.edit(user_limit=nuevo)
            txt = "sin límite" if nuevo == 0 else f"**{nuevo}** personas"
            await interaction.response.send_message(f"👥 Límite ajustado a {txt}.", ephemeral=True)


async def asegurar_stats_guild(guild, crear_si_no_existe=False):
    categorias = [c for c in guild.categories if c.name == NOMBRE_CAT_STATS]
    cat = None

    if categorias:
        cat = categorias[0]
        for extra in categorias[1:]:
            for ch in list(extra.channels):
                try:
                    await ch.delete(reason="Limpieza categoría estadísticas duplicada")
                except Exception:
                    pass
            try:
                await extra.delete(reason="Limpieza categoría estadísticas duplicada")
            except Exception:
                pass
    elif crear_si_no_existe:
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
        }
        miembro_oculto = guild.get_member(OCULTAR_STATS_ID)
        if miembro_oculto is None:
            try:
                miembro_oculto = await guild.fetch_member(OCULTAR_STATS_ID)
            except Exception:
                miembro_oculto = None
        if miembro_oculto:
            overwrites[miembro_oculto] = discord.PermissionOverwrite(view_channel=False, connect=False)
        cat = await guild.create_category(NOMBRE_CAT_STATS, overwrites=overwrites, position=0)
    else:
        return False

    try:
        if cat.position != 0:
            await cat.edit(position=0)
    except Exception:
        pass

    try:
        await cat.set_permissions(guild.default_role, view_channel=True, connect=False)
        miembro_oculto = guild.get_member(OCULTAR_STATS_ID)
        if miembro_oculto is None:
            try:
                miembro_oculto = await guild.fetch_member(OCULTAR_STATS_ID)
            except Exception:
                miembro_oculto = None
        if miembro_oculto:
            await cat.set_permissions(miembro_oculto, view_channel=False, connect=False)
    except Exception:
        pass

    total_miembros = guild.member_count or len(guild.members)
    en_linea = sum(
        1 for m in guild.members
        if not m.bot and m.status in (discord.Status.online, discord.Status.idle, discord.Status.dnd)
    )
    en_llamada = sum(len(vc.members) for vc in guild.voice_channels)

    objetivos = [
        ("👥┆ᴍɪᴇᴍʙʀᴏꜱ", f"👥┆ᴍɪᴇᴍʙʀᴏꜱ: {total_miembros}"),
        ("🟢┆ᴇɴ-ʟɪɴᴇᴀ", f"🟢┆ᴇɴ-ʟɪɴᴇᴀ: {en_linea}"),
        ("🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ", f"🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ: {en_llamada}"),
    ]

    existentes = list(cat.voice_channels)
    usados = set()

    for prefijo, nombre_nuevo in objetivos:
        encontrado = None
        for ch in existentes:
            if ch.name.startswith(prefijo):
                encontrado = ch
                usados.add(ch.id)
                break
        if encontrado:
            try:
                await encontrado.edit(name=nombre_nuevo, sync_permissions=True)
            except Exception:
                pass
        else:
            try:
                nuevo_ch = await guild.create_voice_channel(nombre_nuevo, category=cat)
                await nuevo_ch.edit(sync_permissions=True)
                usados.add(nuevo_ch.id)
            except Exception:
                pass

    for ch in existentes:
        if ch.id not in usados:
            try:
                await ch.delete(reason="Limpieza contador antiguo en estadísticas")
            except Exception:
                pass

    return True


async def ejecutar_setupstats(guild):
    return await asegurar_stats_guild(guild, crear_si_no_existe=True)


async def ejecutar_delstats(guild):
    categorias = [c for c in guild.categories if c.name == NOMBRE_CAT_STATS]
    if not categorias:
        return False
    for cat in categorias:
        for ch in list(cat.channels):
            try:
                await ch.delete(reason="Comando !delstats")
            except Exception:
                pass
        try:
            await cat.delete(reason="Comando !delstats")
        except Exception:
            pass
    return True


async def ejecutar_setupguias(guild):
    cat = discord.utils.find(lambda c: c.name == NOMBRE_CAT_BIENVENIDOS, guild.categories)
    if cat is None:
        cat = discord.utils.find(lambda c: "bienvenido" in c.name.lower(), guild.categories)
    if cat is None:
        cat = await guild.create_category(NOMBRE_CAT_BIENVENIDOS)

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, embed_links=True),
    }

    guias_def = [
        (
            "📖・GUIA-JUEGOS",
            ["guia-juegos", "guía-juegos"],
            discord.Embed(
                title="📖 GUÍA DE JUEGOS Y PARTIDAS",
                description=(
                    "Avisa a la gente que tiene el rol de un juego para montar grupo al instante.\n\n"
                    "**1. Ponte tus roles:** Ve a `#🌈｜RANGOS` y pulsa los botones de los juegos que juegas.\n"
                    "**2. Busca gente:** En el canal de texto del juego, escribe **`jugar <juego>`** (ejemplo: `jugar valorant`, `jugar repo`, `jugar fivem`).\n"
                    "**3. Reglas anti-spam:** Cada usuario tiene `1m 30s` de espera entre avisos y tras `2` avisos seguidos el juego descansa `10m`."
                ),
                color=0x5865F2,
            ),
        ),
        (
            "🚓・GUIA-FIVEM",
            ["guia-fivem", "guía-fivem"],
            discord.Embed(
                title="🚓 GUÍA DE SERVIDORES FIVEM",
                description=(
                    "Consulta estado, jugadores conectados, horarios de reinicio e IP directa sin salir de Discord.\n\n"
                    "• **`ip`** — Despliega la lista de servidores con su enlace directo `cfx.re/join/...` y comando `connect` para F8.\n"
                    "• **`!estado`** — Muestra los jugadores conectados en vivo, slots y cola de cada servidor.\n"
                    "• **`!reinicios`** — Muestra la cuenta atrás exacta hasta el próximo reinicio en hora española."
                ),
                color=0x2ECC71,
            ),
        ),
        (
            "🔊・GUIA-VOZ",
            ["guia-voz", "guía-voz"],
            discord.Embed(
                title="🔊 GUÍA DE CUEVAS DE VOZ PRIVADAS",
                description=(
                    "Crea tu propia sala de voz temporal para jugar con tu grupo.\n\n"
                    "• Entra en el canal **`➕ Crear Cueva`** y el bot creará al instante tu sala privada y te moverá dentro.\n"
                    "• En el chat de tu cueva tendrás botones para **Cerrar (🔒)**, **Abrir (🔓)** o ajustar el **límite de huecos (`+1` / `-1`)**.\n"
                    "• Cuando todos salgan de la sala, **se borra automáticamente**."
                ),
                color=0x9B59B6,
            ),
        ),
        (
            "📊・GUIA-ESTADISTICAS",
            ["guia-estadisticas", "guía-estadísticas"],
            discord.Embed(
                title="📊 ESTADÍSTICAS DEL SERVIDOR EN VIVO",
                description=(
                    "En la parte superior del servidor verás la categoría **`[ 📊 ] ESTADÍSTICAS [ 📊 ]`** con los contadores en tiempo real:\n\n"
                    "• **`👥┆ᴍɪᴇᴍʙʀᴏꜱ`** — Total de usuarios en el servidor.\n"
                    "• **`🟢┆ᴇɴ-ʟɪɴᴇᴀ`** — Usuarios conectados/activos ahora mismo.\n"
                    "• **`🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ`** — Personas metidas en canales de voz.\n\n"
                    "*(Son canales informativos bloqueados y se actualizan solos cada 6 minutos).*"
                ),
                color=0x3498DB,
            ),
        ),
        (
            "🛠️・GUIA-COMANDOS",
            ["guia-comandos", "guía-comandos"],
            discord.Embed(
                title="🛠️ LISTA DE COMANDOS DEL SERVIDOR",
                description=(
                    "**Para todos los miembros:**\n"
                    "• `ip` — Menú interactivo de servidores FiveM y botón de conexión.\n"
                    "• `!estado` — Jugadores en vivo de los servidores FiveM.\n"
                    "• `!reinicios` — Próximos reinicios y cuenta atrás.\n"
                    "• `jugar <juego>` — Menciona al rol del juego para buscar equipo.\n\n"
                    "**Para Administración:**\n"
                    "• `!setupall` / `!deleteall` — Monta o desmonta todas las secciones del bot.\n"
                    "• `!setupstats` / `!delstats` / `!setupguias` / `!setuproles` / `!setupreinicios` — Setup individual por sección.\n"
                    "• `ip añadir <nombre> <cfx> [horas]` / `ip borrar <nombre>` / `!reinicios set <servidor> <horas>`."
                ),
                color=0xE67E22,
            ),
        ),
    ]

    for nombre_canal, claves, embed in guias_def:
        canal = None
        for ch in guild.text_channels:
            n_low = ch.name.lower()
            if any(c in n_low for c in claves):
                canal = ch
                break
        if canal is None:
            canal = await guild.create_text_channel(nombre_canal, category=cat, overwrites=overwrites)
        else:
            try:
                await canal.edit(category=cat, overwrites=overwrites)
            except Exception:
                pass

        try:
            async for msg in canal.history(limit=25):
                if msg.author == guild.me:
                    await msg.delete()
        except Exception:
            pass

        await canal.send(embed=embed)

    return True


async def ejecutar_setuproles(guild, bot_instance):
    canal = bot_instance.get_channel(CANAL_RANGOS_ID)
    if canal is None:
        try:
            canal = await bot_instance.fetch_channel(CANAL_RANGOS_ID)
        except Exception:
            canal = None
    if canal is None:
        for ch in guild.text_channels:
            if "rango" in ch.name.lower():
                canal = ch
                break
    if canal is None:
        return False

    try:
        async for msg in canal.history(limit=25):
            if msg.author == bot_instance.user:
                await msg.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 ROLES DE JUEGOS — CHARLETA⭐",
        description=(
            "Pulsa los botones de abajo para **ponerte o quitarte** el rol de cada juego.\n"
            "Así recibirás aviso cuando alguien escriba **`jugar <juego>`** en su canal."
        ),
        color=0x5865F2,
    )
    embed.set_footer(text="Pulsa de nuevo un botón para quitarte ese rol")
    await canal.send(embed=embed, view=RolesJuegosView())
    return True


async def ejecutar_deleteall(guild, bot_instance):
    await ejecutar_delstats(guild)

    claves_guias = [
        "guia-juegos", "guía-juegos",
        "guia-fivem", "guía-fivem",
        "guia-voz", "guía-voz",
        "guia-estadisticas", "guía-estadísticas",
        "guia-comandos", "guía-comandos",
    ]
    for ch in list(guild.text_channels):
        n_low = ch.name.lower()
        if any(c in n_low for c in claves_guias):
            try:
                await ch.delete(reason="Comando !deleteall")
            except Exception:
                pass

    for cid in (CANAL_RANGOS_ID, CANAL_REINICIOS_ID):
        canal = bot_instance.get_channel(cid)
        if canal is None:
            try:
                canal = await bot_instance.fetch_channel(cid)
            except Exception:
                canal = None
        if canal:
            try:
                async for msg in canal.history(limit=30):
                    if msg.author == bot_instance.user:
                        await msg.delete()
            except Exception:
                pass

    for vc_id in list(CUEVAS_ACTIVAS.keys()):
        vc = guild.get_channel(vc_id)
        if isinstance(vc, discord.VoiceChannel) and len(vc.members) == 0:
            try:
                await vc.delete(reason="Comando !deleteall")
            except Exception:
                pass
        CUEVAS_ACTIVAS.pop(vc_id, None)

    return True


intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


@tasks.loop(minutes=6)
async def tarea_actualizar_stats():
    for guild in bot.guilds:
        try:
            await asegurar_stats_guild(guild, crear_si_no_existe=False)
        except Exception:
            pass


@tarea_actualizar_stats.before_loop
async def antes_de_stats():
    await bot.wait_until_ready()


@bot.event
async def on_ready():
    bot.add_view(MenuIPView())
    bot.add_view(RolesJuegosView())
    if not tarea_actualizar_stats.is_running():
        tarea_actualizar_stats.start()
    print(f"✅ Bot conectado como {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return

    if after.channel and after.channel.category and after.channel.category.name == NOMBRE_CAT_STATS:
        try:
            await member.move_to(None, reason="Canal solo informativo")
        except Exception:
            pass
        return

    if after.channel and NOMBRE_CANAL_CREADOR_CUEVA.lower() in after.channel.name.lower():
        guild = member.guild
        cat = after.channel.category
        nombre_cueva = f"🔊 Cueva de {member.display_name}"
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
            member: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
        }
        try:
            nueva = await guild.create_voice_channel(nombre_cueva, category=cat, overwrites=overwrites)
            CUEVAS_ACTIVAS[nueva.id] = member.id
            await member.move_to(nueva)
            embed = discord.Embed(
                title=f"🔊 Cueva privada de {member.display_name}",
                description="Usa los botones para cerrar, abrir o cambiar el límite de personas.",
                color=0x9B59B6,
            )
            await nueva.send(content=member.mention, embed=embed, view=ControlCuevaView(member.id))
        except Exception:
            pass

    if before.channel and before.channel.id in CUEVAS_ACTIVAS:
        if len(before.channel.members) == 0:
            CUEVAS_ACTIVAS.pop(before.channel.id, None)
            try:
                await before.channel.delete(reason="Cueva vacía")
            except Exception:
                pass


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.guild is None:
        if message.author.id == OWNER_ID:
            contenido = message.content.strip()
            partes = contenido.split()
            if partes:
                cmd_md = partes[0].lower()
                if cmd_md in ("!ban", "!unban", "!kick", "!suspense"):
                    guild_obj = None
                    for g in bot.guilds:
                        m_owner = g.get_member(OWNER_ID)
                        if m_owner is None:
                            try:
                                m_owner = await g.fetch_member(OWNER_ID)
                            except Exception:
                                m_owner = None
                        if m_owner and es_admin_o_owner(m_owner):
                            guild_obj = g
                            break

                    if guild_obj is None:
                        await message.channel.send("❌ No encontré ningún servidor activo donde tengas permisos.")
                        return

                    if cmd_md == "!suspense":
                        miembro = guild_obj.get_member(OWNER_ID)
                        if miembro is None:
                            try:
                                miembro = await guild_obj.fetch_member(OWNER_ID)
                            except Exception:
                                miembro = None
                        if miembro and miembro.is_timed_out():
                            try:
                                await miembro.timeout(None)
                                aviso = await message.channel.send("✅ Aislamiento retirado.")
                                await asyncio.sleep(3)
                                await aviso.delete()
                            except Exception as e:
                                await message.channel.send(f"❌ No pude quitar el aislamiento: `{e}`")
                        else:
                            await message.channel.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")
                        return

                    if len(partes) < 2 or not partes[1].isdigit():
                        await message.channel.send(f"Uso: `{cmd_md} <ID_NUMERICA> [motivo]`")
                        return

                    target_id = int(partes[1])
                    motivo = " ".join(partes[2:]) if len(partes) > 2 else f"Acción remota por {message.author}"

                    if cmd_md == "!ban":
                        try:
                            await guild_obj.ban(discord.Object(id=target_id), reason=motivo, delete_message_days=0)
                            await message.channel.send(f"🔨 Usuario `{target_id}` baneado en **{guild_obj.name}**.")
                        except Exception as e:
                            await message.channel.send(f"❌ Error al banear `{target_id}`: `{e}`")
                        return

                    if cmd_md == "!unban":
                        try:
                            await guild_obj.unban(discord.Object(id=target_id), reason=motivo)
                            await message.channel.send(f"✅ Usuario `{target_id}` desbaneado en **{guild_obj.name}**.")
                        except Exception as e:
                            await message.channel.send(f"❌ Error al desbanear `{target_id}`: `{e}`")
                        return

                    if cmd_md == "!kick":
                        miembro_k = guild_obj.get_member(target_id)
                        if miembro_k is None:
                            try:
                                miembro_k = await guild_obj.fetch_member(target_id)
                            except Exception:
                                miembro_k = None
                        if miembro_k is None:
                            await message.channel.send(f"❌ El usuario `{target_id}` no está dentro de **{guild_obj.name}**.")
                            return
                        try:
                            await miembro_k.kick(reason=motivo)
                            await message.channel.send(f"👢 Usuario `{target_id}` expulsado de **{guild_obj.name}**.")
                        except Exception as e:
                            await message.channel.send(f"❌ Error al expulsar `{target_id}`: `{e}`")
                        return

        await bot.process_commands(message)
        return

    txt_low = message.content.strip().lower()

    if txt_low == "ip" or txt_low == "!ip":
        embed = discord.Embed(
            title="🌐 SERVIDORES FIVEM — CHARLETA⭐",
            description="Selecciona un servidor en el desplegable inferior para ver su estado en vivo, IP F8 y botón de conexión directa.",
            color=0x2ECC71,
        )
        await message.channel.send(embed=embed, view=MenuIPView())
        return

    if txt_low.startswith("ip añadir ") or txt_low.startswith("!ip añadir "):
        if not es_admin_o_owner(message.author):
            await message.channel.send("❌ Solo administradores pueden añadir servidores.", delete_after=5)
            return
        partes = message.content.strip().split()
        # ip añadir <nombre> <cfx_o_url> [horas...]
        if len(partes) < 4:
            await message.channel.send("Uso: `ip añadir <Nombre> <cfx_id_o_url> [04:00 12:00 20:00]`")
            return
        nombre_srv = partes[2].replace("_", " ")
        enlace_srv = partes[3]
        horas_srv = [h for h in partes[4:] if re.fullmatch(r"\d{1,2}:\d{2}", h)]

        cfx_id = ""
        url_join = enlace_srv
        connect_cmd = f"connect {enlace_srv}"
        if "cfx.re/join/" in enlace_srv:
            cfx_id = enlace_srv.split("cfx.re/join/")[-1].strip().strip("/")
            url_join = f"https://cfx.re/join/{cfx_id}"
            connect_cmd = f"connect cfx.re/join/{cfx_id}"
        elif re.fullmatch(r"[a-zA-Z0-9]{5,10}", enlace_srv):
            cfx_id = enlace_srv
            url_join = f"https://cfx.re/join/{cfx_id}"
            connect_cmd = f"connect cfx.re/join/{cfx_id}"

        SERVIDORES_FIVEM[nombre_srv] = normalizar_servidor(
            nombre_srv,
            {
                "cfx_id": cfx_id,
                "url": url_join,
                "url_join": url_join,
                "connect": connect_cmd,
                "reinicios": horas_srv,
            },
        )
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(bot, message.guild)
        await message.channel.send(f"✅ Servidor **{nombre_srv}** guardado y actualizado en `#reinicios-fivem`.")
        return

    if txt_low.startswith("ip borrar ") or txt_low.startswith("!ip borrar "):
        if not es_admin_o_owner(message.author):
            await message.channel.send("❌ Solo administradores pueden borrar servidores.", delete_after=5)
            return
        nombre_raw = message.content.strip().split(None, 2)[2] if len(message.content.strip().split(None, 2)) >= 3 else ""
        clave = buscar_servidor(nombre_raw)
        if not clave:
            await message.channel.send(f"❌ No encontré el servidor `{nombre_raw}`.")
            return
        del SERVIDORES_FIVEM[clave]
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(bot, message.guild)
        await message.channel.send(f"🗑️ Servidor **{clave}** eliminado y actualizado en `#reinicios-fivem`.")
        return

    if txt_low.startswith("jugar "):
        consulta = message.content.strip()[6:].strip()
        juego = buscar_juego(consulta)
        if not juego:
            return

        ahora_ts = time.time()
        uid = message.author.id
        jid = juego["id"]

        if not es_admin_o_owner(message.author):
            ultimo_u = COOLDOWN_USUARIO.get(uid, 0)
            if ahora_ts - ultimo_u < 90:
                restante = int(90 - (ahora_ts - ultimo_u))
                await message.channel.send(
                    f"⏳ {message.author.mention}, espera **{restante}s** antes de volver a buscar partida.",
                    delete_after=6,
                )
                return

            reg_j = COOLDOWN_JUEGO.get(jid, {"count": 0, "bloqueado_hasta": 0})
            if ahora_ts < reg_j["bloqueado_hasta"]:
                rest_min = int((reg_j["bloqueado_hasta"] - ahora_ts) // 60) + 1
                await message.channel.send(
                    f"⏳ Ya se ha avisado 2 veces para **{juego['nombre']}**. Espera **{rest_min} min**.",
                    delete_after=6,
                )
                return

            COOLDOWN_USUARIO[uid] = ahora_ts
            reg_j["count"] = reg_j.get("count", 0) + 1
            if reg_j["count"] >= 2:
                reg_j["bloqueado_hasta"] = ahora_ts + 600
                reg_j["count"] = 0
            COOLDOWN_JUEGO[jid] = reg_j

        rol = discord.utils.find(lambda r: r.name.lower() == juego["rol"].lower(), message.guild.roles)
        if rol is None:
            try:
                rol = await message.guild.create_role(name=juego["rol"], mentionable=True)
            except Exception:
                rol = None

        canal_destino = None
        for ch in message.guild.text_channels:
            n_low = ch.name.lower()
            if any(c in n_low for c in juego["canal_claves"]):
                canal_destino = ch
                break
        if canal_destino is None:
            canal_destino = message.channel

        mencion_rol = rol.mention if rol else f"**@{juego['rol']}**"
        embed = discord.Embed(
            title=f"{juego['emoji']} ¡BUSCANDO GRUPO PARA {juego['nombre'].upper()}!",
            description=f"{message.author.mention} está buscando gente para jugar a **{juego['nombre']}**.",
            color=0x2ECC71,
        )
        await canal_destino.send(content=mencion_rol, embed=embed)
        if canal_destino.id != message.channel.id:
            await message.channel.send(
                f"✅ Aviso enviado en {canal_destino.mention} para **{juego['nombre']}**.",
                delete_after=6,
            )
        return

    await bot.process_commands(message)


@bot.command(name="estado")
async def cmd_estado(ctx):
    msg_esp = await ctx.send("🔄 Consultando estado en vivo de los servidores FiveM...")
    embed = discord.Embed(
        title="📡 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x2ECC71,
        timestamp=datetime.datetime.now(ZONA_ES),
    )
    for nombre, info in SERVIDORES_FIVEM.items():
        est = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        if est.get("online"):
            max_j = est.get("max", 0)
            jug_str = f"**{est['jugadores']}/{max_j}**" if max_j else f"**{est['jugadores']}** jugadores"
            val = f"🟢 **Online** • {jug_str} • Cola: `{est.get('cola', '0')}`\n🔗 `{info.get('connect', '')}`"
        else:
            val = f"🔴 **Sin respuesta**\n🔗 `{info.get('connect', '')}`"
        embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)

    embed.set_footer(text="CHARLETA⭐ • Consulta en tiempo real")
    await msg_esp.edit(content=None, embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx, sub: str = None, servidor: str = None, *horas):
    if sub and sub.lower() == "set":
        if not es_admin_o_owner(ctx.author):
            await ctx.send("❌ Solo administradores pueden cambiar horarios.", delete_after=5)
            return
        if not servidor:
            await ctx.send("Uso: `!reinicios set <Servidor> 04:00 12:00 20:00`")
            return
        clave = buscar_servidor(servidor)
        if not clave:
            await ctx.send(f"❌ No encontré el servidor `{servidor}`. Disponibles: {', '.join(SERVIDORES_FIVEM.keys())}")
            return
        validas = []
        for h in horas:
            if re.fullmatch(r"\d{1,2}:\d{2}", h.strip()):
                hh, mm = h.strip().split(":")
                validas.append(f"{int(hh):02d}:{mm}")
        SERVIDORES_FIVEM[clave]["reinicios"] = sorted(list(set(validas)))
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(bot, ctx.guild)
        await ctx.send(f"✅ Horarios de **{clave}** actualizados a: `{', '.join(SERVIDORES_FIVEM[clave]['reinicios']) or 'Ninguno'}`")
        return

    embed = construir_embed_reinicios()
    await ctx.send(embed=embed)


@bot.command(name="resetcd")
async def cmd_resetcd(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden resetear cooldowns.", delete_after=5)
        return
    COOLDOWN_USUARIO.clear()
    COOLDOWN_JUEGO.clear()
    await ctx.send("✅ Todos los cooldowns de `jugar` han sido reseteados.", delete_after=6)


@bot.command(name="setupstats")
async def cmd_setupstats(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden usar este comando.", delete_after=5)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    msg = await ctx.send("⏳ Creando y actualizando estadísticas superiores...")
    await ejecutar_setupstats(ctx.guild)
    await msg.edit(content="✅ Categoría `[ 📊 ] ESTADÍSTICAS [ 📊 ]` creada/actualizada arriba del todo.")
    await asyncio.sleep(5)
    try:
        await msg.delete()
    except Exception:
        pass


@bot.command(name="delstats")
async def cmd_delstats(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden usar este comando.", delete_after=5)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ok = await ejecutar_delstats(ctx.guild)
    txt = "🗑️ Categoría de estadísticas eliminada." if ok else "ℹ️ No había ninguna categoría de estadísticas creada."
    await ctx.send(txt, delete_after=5)


@bot.command(name="setupguias")
async def cmd_setupguias(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden usar este comando.", delete_after=5)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    msg = await ctx.send("⏳ Creando y rellenando los 5 canales de guías...")
    await ejecutar_setupguias(ctx.guild)
    await msg.edit(content="✅ Guías creadas y actualizadas en `[ 😁 ] BIENVENIDOS- [ 🥵 ]`.")
    await asyncio.sleep(5)
    try:
        await msg.delete()
    except Exception:
        pass


@bot.command(name="setuproles")
async def cmd_setuproles(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden usar este comando.", delete_after=5)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ok = await ejecutar_setuproles(ctx.guild, bot)
    txt = "✅ Panel de roles de juegos publicado en `#🌈｜RANGOS`." if ok else "❌ No encontré el canal de rangos."
    await ctx.send(txt, delete_after=5)


@bot.command(name="setupreinicios")
async def cmd_setupreinicios(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden usar este comando.", delete_after=5)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ok = await actualizar_canal_reinicios(bot, ctx.guild)
    txt = "✅ Tabla de reinicios publicada/actualizada en `#reinicios-fivem`." if ok else "❌ No encontré el canal de reinicios."
    await ctx.send(txt, delete_after=5)


@bot.command(name="setupall")
async def cmd_setupall(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden usar este comando.", delete_after=5)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    aviso = await ctx.send("⚙️ **Ejecutando `!setupall`...** Montando estadísticas, guías, roles y horarios FiveM...")
    await ejecutar_setupstats(ctx.guild)
    await ejecutar_setupguias(ctx.guild)
    await ejecutar_setuproles(ctx.guild, bot)
    await actualizar_canal_reinicios(bot, ctx.guild)
    await aviso.edit(
        content=(
            "✅ **`!setupall` completado:**\n"
            "• `📊` Estadísticas superiores creadas\n"
            "• `📖` 5 canales de guías rellenados\n"
            "• `🎮` Panel de 9 roles publicado en `#🌈｜RANGOS`\n"
            "• `⏰` Tabla de horarios actualizada en `#reinicios-fivem`"
        )
    )
    await asyncio.sleep(8)
    try:
        await aviso.delete()
    except Exception:
        pass


@bot.command(name="deleteall", aliases=["delall"])
async def cmd_deleteall(ctx):
    if not es_admin_o_owner(ctx.author):
        await ctx.send("❌ Solo administradores pueden usar este comando.", delete_after=5)
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    aviso = await ctx.send("🧹 **Ejecutando `!deleteall`...** Desmontando estadísticas, guías y paneles del bot...")
    await ejecutar_deleteall(ctx.guild, bot)
    await aviso.edit(
        content=(
            "🗑️ **`!deleteall` completado:**\n"
            "• Categoría de estadísticas eliminada\n"
            "• 5 canales de guías eliminados\n"
            "• Paneles de `#🌈｜RANGOS` y `#reinicios-fivem` limpiados"
        )
    )
    await asyncio.sleep(8)
    try:
        await aviso.delete()
    except Exception:
        pass


try:
    import susto_charleta
    if hasattr(susto_charleta, "registrar_susto"):
        susto_charleta.registrar_susto(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except ImportError:
    print("ℹ️ Módulo susto_charleta no presente (opcional).")
except Exception as e:
    print(f"⚠️ Error cargando susto_charleta: {e}")


app = Flask(__name__)


@app.route("/")
def home():
    return "CharletaBot activo y funcionando."


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


if __name__ == "__main__":
    Thread(target=run_web, daemon=True).start()
    token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN") or os.getenv("BOT_TOKEN")
    if not token:
        print("❌ ERROR: Falta la variable de entorno DISCORD_TOKEN o TOKEN.")
        sys.exit(1)
    bot.run(token)
