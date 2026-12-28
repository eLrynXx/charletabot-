import os
import re
import sys
import json
import time
import asyncio
import datetime
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error
import threading

import discord
from discord.ext import commands, tasks
from flask import Flask

try:
    from curl_cffi import requests as cffi_requests
    TIENE_CURL_CFFI = True
except ImportError:
    TIENE_CURL_CFFI = False

sys.stdout.reconfigure(line_buffering=True)

ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743
OCULTAR_STATS_ID = 933767465580777513

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566

NOMBRE_CAT_STATS = "[ 📊 ] ESTADÍSTICAS [ 📊 ]"
NOMBRE_CAT_BIENVENIDOS = "[ 😁 ] BIENVENIDOS- [ 🥵 ]"
NOMBRE_CANAL_CREAR_CUEVA = "➕ Crear Cueva"
PREFIJO_CUEVA = "🔊・Cueva de "

ARCHIVO_SERVIDORES = "servidores_fivem.json"

SERVIDORES_DEFAULT = {
    "Oryzon RP": {
        "cfx_id": "devmyj",
        "url": "https://cfx.re/join/devmyj",
        "url_join": "https://cfx.re/join/devmyj",
        "connect": "connect cfx.re/join/devmyj",
        "reinicios": ["06:00", "14:00", "22:00"],
        "logo": "https://frontend.cfx-services.net/api/servers/icon/devmyj/0.png",
        "color": 0x3498DB,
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
        "color": 0xF1C40F,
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
        "alias": ["fivem", "gta", "gtav", "rp", "roleplay"],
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
        "canal_claves": ["amongus", "among-us", "among"],
        "alias": ["amongus", "among us", "among"],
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
        "canal_claves": ["lol"],
        "alias": ["lol", "league", "leagueoflegends", "league of legends"],
    },
    {
        "id": "dbd",
        "nombre": "Dead by Daylight",
        "emoji": "🔪",
        "rol": "Dead by Daylight",
        "canal_claves": ["deadbydaylight", "dead-by-daylight", "dbd"],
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
    color = info.get("color") if isinstance(info.get("color"), int) else 0x2ECC71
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
        except Exception as e:
            print(f"⚠️ Error leyendo {ARCHIVO_SERVIDORES}: {e}")
    for k, v in SERVIDORES_DEFAULT.items():
        datos[k] = normalizar_servidor(k, dict(v))
    guardar_servidores(datos)
    return datos


def guardar_servidores(datos):
    try:
        with open(ARCHIVO_SERVIDORES, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"⚠️ Error guardando {ARCHIVO_SERVIDORES}: {e}")


SERVIDORES_FIVEM = cargar_servidores()


def buscar_clave_servidor(nombre_buscado):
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


def extraer_datos_cfx(enlace_o_codigo):
    texto = enlace_o_codigo.strip()
    cfx_id = ""
    if "cfx.re/join/" in texto:
        cfx_id = texto.split("cfx.re/join/")[-1].strip().strip("/")
    elif texto.lower().startswith("connect "):
        resto = texto[8:].strip()
        if "cfx.re/join/" in resto:
            cfx_id = resto.split("cfx.re/join/")[-1].strip().strip("/")
        elif re.fullmatch(r"[a-zA-Z0-9]{5,10}", resto):
            cfx_id = resto
        else:
            url_join = resto if resto.startswith("http") else f"https://{resto}"
            return "", url_join, f"connect {resto}"
    elif re.fullmatch(r"[a-zA-Z0-9]{5,10}", texto):
        cfx_id = texto
    else:
        url_join = texto if texto.startswith("http") else f"https://{texto}"
        return "", url_join, f"connect {texto}"

    url_join = f"https://cfx.re/join/{cfx_id}"
    connect_cmd = f"connect cfx.re/join/{cfx_id}"
    return cfx_id, url_join, connect_cmd


def consultar_api_fivem(cfx_id):
    if not cfx_id:
        return {"online": False}

    api_url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://servers.fivem.net",
        "Referer": "https://servers.fivem.net/",
    }

    # Via 1: curl_cffi impersonando Chrome
    if TIENE_CURL_CFFI:
        try:
            r = cffi_requests.get(api_url, headers=headers, impersonate="chrome", timeout=7)
            if r.status_code == 200:
                raw = r.json()
                data = raw.get("Data", {})
                if data:
                    clients = int(data.get("clients", 0))
                    max_clients = int(data.get("sv_maxclients", 0))
                    hostname = re.sub(r"\^[0-9]", "", data.get("hostname", ""))
                    vars_dict = data.get("vars", {})
                    cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
                    return {
                        "online": True,
                        "jugadores": clients,
                        "max": max_clients,
                        "cola": str(cola),
                        "nombre": hostname,
                    }
        except Exception:
            pass

    # Via 2: urllib directo
    try:
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=6) as resp:
            if resp.status == 200:
                raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
                data = raw.get("Data", {})
                if data:
                    clients = int(data.get("clients", 0))
                    max_clients = int(data.get("sv_maxclients", 0))
                    hostname = re.sub(r"\^[0-9]", "", data.get("hostname", ""))
                    vars_dict = data.get("vars", {})
                    cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
                    return {
                        "online": True,
                        "jugadores": clients,
                        "max": max_clients,
                        "cola": str(cola),
                        "nombre": hostname,
                    }
    except Exception:
        pass

    # Via 3: Lector limpio de cfx.re/join/<id>
    try:
        proxy_url = f"https://r.jina.ai/http://cfx.re/join/{cfx_id}"
        req_p = urllib.request.Request(proxy_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req_p, timeout=8) as resp:
            txt = resp.read().decode("utf-8", errors="ignore")
            m = re.search(r"people_outline\s+(\d+)", txt)
            if m:
                jugadores = int(m.group(1))
                return {
                    "online": True,
                    "jugadores": jugadores,
                    "max": 0,
                    "cola": "0",
                    "nombre": "",
                }
    except Exception:
        pass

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


async def actualizar_canal_reinicios(bot_instance):
    canal = bot_instance.get_channel(CANAL_REINICIOS_ID)
    if canal is None:
        try:
            canal = await bot_instance.fetch_channel(CANAL_REINICIOS_ID)
        except Exception:
            return False

    embed = construir_embed_reinicios()
    try:
        mensajes_bot = []
        async for msg in canal.history(limit=25):
            if msg.author == bot_instance.user and msg.embeds:
                mensajes_bot.append(msg)
        if mensajes_bot:
            await mensajes_bot[0].edit(embed=embed)
            for extra in mensajes_bot[1:]:
                try:
                    await extra.delete()
                except Exception:
                    pass
            return True
        await canal.send(embed=embed)
        return True
    except Exception as e:
        print(f"⚠️ Error actualizando #reinicios-fivem: {e}")
        return False


# --- SERVIDOR WEB PARA RENDER ---
app = Flask(__name__)


@app.route("/")
def home():
    return "CharletaBot activo", 200


def iniciar_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


# --- CONFIGURACION DEL BOT ---
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.presences = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


def es_admin(member):
    if member is None:
        return False
    if member.id == OWNER_ID:
        return True
    if isinstance(member, discord.Member):
        return member.guild_permissions.administrator
    return False


# --- VISTAS PERSISTENTES ---
class ServidorIPSelect(discord.ui.Select):
    def __init__(self):
        options = []
        for nombre, info in list(SERVIDORES_FIVEM.items())[:25]:
            cfx = info.get("cfx_id", "")
            desc = f"cfx.re/join/{cfx}" if cfx else info.get("connect", "Conectar")
            options.append(
                discord.SelectOption(
                    label=nombre[:100],
                    description=desc[:100],
                    emoji="🎮",
                    value=nombre[:100],
                )
            )
        if not options:
            options.append(
                discord.SelectOption(
                    label="Sin servidores",
                    description="No hay servidores configurados",
                    value="__none__",
                )
            )
        super().__init__(
            placeholder="Selecciona un servidor de FiveM...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="select_servidor_ip_v2",
        )

    async def callback(self, interaction: discord.Interaction):
        seleccion = self.values[0]
        if seleccion == "__none__" or seleccion not in SERVIDORES_FIVEM:
            await interaction.response.send_message("❌ Ese servidor ya no está disponible.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        info = normalizar_servidor(seleccion, SERVIDORES_FIVEM[seleccion])
        SERVIDORES_FIVEM[seleccion] = info

        estado = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        reins = info.get("reinicios", [])
        prox_rein = calcular_proximo_reinicio(reins) if reins else "Sin programar"

        if estado.get("online"):
            jugadores = estado.get("jugadores", 0)
            max_j = estado.get("max", 0)
            cola = estado.get("cola", "0")
            txt_estado = f"🟢 **Online** — `{jugadores}/{max_j}` jugadores" if max_j else f"🟢 **Online** — `{jugadores}` jugadores"
            if str(cola) != "0":
                txt_estado += f" (Cola: `{cola}`)"
        else:
            txt_estado = "🟡 **Disponible** (Consulta directa en FiveM)"

        embed = discord.Embed(
            title=f"🎮 {seleccion}",
            description=(
                f"**Estado:** {txt_estado}\n"
                f"**Próximo reinicio:** ⏳ `{prox_rein}`\n\n"
                f"**Comando F8:**\n```{info.get('connect', '')}```"
            ),
            color=info.get("color", 0x2ECC71),
        )
        if info.get("logo"):
            embed.set_thumbnail(url=info["logo"])

        view = discord.ui.View()
        url_btn = info.get("url") or info.get("url_join")
        if url_btn and url_btn.startswith("http"):
            view.add_item(
                discord.ui.Button(
                    label=f"Conectar a {seleccion}",
                    style=discord.ButtonStyle.link,
                    url=url_btn,
                    emoji="🚀",
                )
            )

        await interaction.followup.send(embed=embed, view=view, ephemeral=True)


class ServidorIPView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ServidorIPSelect())


class RolJuegoButton(discord.ui.Button):
    def __init__(self, juego):
        super().__init__(
            label=juego["nombre"],
            emoji=juego["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_juego_btn_{juego['id']}",
        )
        self.juego = juego

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        rol_nombre = self.juego["rol"]
        rol = discord.utils.get(guild.roles, name=rol_nombre)
        if rol is None:
            for r in guild.roles:
                if r.name.lower() == rol_nombre.lower():
                    rol = r
                    break
        if rol is None:
            try:
                rol = await guild.create_role(name=rol_nombre, mentionable=True, reason="Rol de juego automático")
            except Exception:
                await interaction.response.send_message(
                    f"❌ No tengo permisos para crear el rol **{rol_nombre}**.",
                    ephemeral=True,
                )
                return

        if rol in member.roles:
            try:
                await member.remove_roles(rol, reason="Auto-rol juegos")
                await interaction.response.send_message(
                    f"➖ Se te ha quitado el rol **{rol.name}**.",
                    ephemeral=True,
                )
            except Exception:
                await interaction.response.send_message("❌ No pude quitarte el rol.", ephemeral=True)
        else:
            try:
                await member.add_roles(rol, reason="Auto-rol juegos")
                await interaction.response.send_message(
                    f"✅ Se te ha asignado el rol **{rol.name}**.",
                    ephemeral=True,
                )
            except Exception:
                await interaction.response.send_message("❌ No pude asignarte el rol.", ephemeral=True)


class RolesJuegosView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        for juego in JUEGOS:
            self.add_item(RolJuegoButton(juego))


# --- GESTION DE ESTADISTICAS SUPERIORES ---
async def sincronizar_estadisticas_guild(guild: discord.Guild, crear_si_no_existe=False):
    categorias = [c for c in guild.categories if c.name == NOMBRE_CAT_STATS]

    if not categorias and not crear_si_no_existe:
        return False

    # Eliminar categorias duplicadas si existieran
    if len(categorias) > 1:
        for cat_extra in categorias[1:]:
            for ch in list(cat_extra.channels):
                try:
                    await ch.delete(reason="Limpieza duplicados estadísticas")
                except Exception:
                    pass
            try:
                await cat_extra.delete(reason="Limpieza duplicados estadísticas")
            except Exception:
                pass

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
    if miembro_oculto is not None:
        overwrites[miembro_oculto] = discord.PermissionOverwrite(view_channel=False, connect=False)

    if categorias:
        cat = categorias[0]
        try:
            await cat.edit(overwrites=overwrites, position=0)
        except Exception:
            pass
    else:
        cat = await guild.create_category(NOMBRE_CAT_STATS, overwrites=overwrites, position=0)

    total_miembros = guild.member_count or len(guild.members)
    en_linea = sum(
        1 for m in guild.members
        if not m.bot and m.status in (discord.Status.online, discord.Status.idle, discord.Status.dnd)
    )
    en_llamada = sum(
        len([m for m in vc.members if not m.bot])
        for vc in guild.voice_channels
        if vc.category_id != cat.id
    )

    objetivos = [
        ("👥┆ᴍɪᴇᴍʙʀᴏꜱ", f"👥┆ᴍɪᴇᴍʙʀᴏꜱ: {total_miembros}"),
        ("🟢┆ᴇɴ-ʟɪɴᴇᴀ", f"🟢┆ᴇɴ-ʟɪɴᴇᴀ: {en_linea}"),
        ("🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ", f"🔊┆ᴇɴ-ʟʟᴀᴍᴀᴅᴀ: {en_llamada}"),
    ]

    canales_existentes = list(cat.voice_channels)
    usados = set()

    for prefijo, nombre_final in objetivos:
        encontrado = None
        for ch in canales_existentes:
            if ch.id not in usados and ch.name.startswith(prefijo):
                encontrado = ch
                usados.add(ch.id)
                break
        if encontrado:
            try:
                await encontrado.edit(name=nombre_final, overwrites=overwrites)
            except Exception:
                pass
        else:
            try:
                nuevo = await guild.create_voice_channel(nombre_final, category=cat, overwrites=overwrites)
                usados.add(nuevo.id)
            except Exception:
                pass

    # Eliminar canales sobrantes dentro de estadisticas (ej. antiguos de FiveM o duplicados)
    for ch in list(cat.channels):
        if ch.id not in usados:
            try:
                await ch.delete(reason="Limpieza canales sobrantes en estadísticas")
            except Exception:
                pass

    return True


@tasks.loop(minutes=6)
async def tarea_actualizar_stats():
    for guild in bot.guilds:
        try:
            await sincronizar_estadisticas_guild(guild, crear_si_no_existe=False)
        except Exception as e:
            print(f"⚠️ Error en tarea_actualizar_stats: {e}")


@tasks.loop(minutes=10)
async def tarea_actualizar_reinicios():
    try:
        await actualizar_canal_reinicios(bot)
    except Exception as e:
        print(f"⚠️ Error en tarea_actualizar_reinicios: {e}")


# --- FUNCIONES DE SETUP MODULARES ---
async def ejecutar_setup_stats(guild: discord.Guild):
    return await sincronizar_estadisticas_guild(guild, crear_si_no_existe=True)


async def ejecutar_setup_roles(guild: discord.Guild):
    canal = guild.get_channel(CANAL_RANGOS_ID)
    if canal is None:
        try:
            canal = await bot.fetch_channel(CANAL_RANGOS_ID)
        except Exception:
            canal = discord.utils.get(guild.text_channels, name="🌈｜rangos")
    if canal is None:
        return False

    try:
        async for msg in canal.history(limit=25):
            if msg.author == bot.user:
                await msg.delete()
    except Exception:
        pass

    embed = discord.Embed(
        title="🎮 ROLES DE JUEGOS — CHARLETA⭐",
        description=(
            "Pulsa los botones de abajo para **ponerte o quitarte** el rol de cada juego.\n"
            "Así recibirás aviso cuando alguien busque gente con `jugar <juego>`."
        ),
        color=0x5865F2,
    )
    embed.set_footer(text="CHARLETA⭐ • Auto-asignación de roles")
    await canal.send(embed=embed, view=RolesJuegosView())
    return True


async def ejecutar_setup_guias(guild: discord.Guild):
    cat = discord.utils.get(guild.categories, name=NOMBRE_CAT_BIENVENIDOS)
    if cat is None:
        for c in guild.categories:
            if "bienvenidos" in c.name.lower():
                cat = c
                break
    if cat is None:
        cat = await guild.create_category(NOMBRE_CAT_BIENVENIDOS)

    overwrites_lectura = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, manage_channels=True),
    }

    guias_def = [
        (
            "📖・GUIA-JUEGOS",
            ["guia-juegos"],
            discord.Embed(
                title="📖 GUÍA DE JUEGOS Y AVISOS",
                description=(
                    "1. Ve a **#🌈｜rangos** y pulsa los botones de los juegos a los que sueles jugar.\n"
                    "2. Cuando quieras montar partida, escribe en el chat:\n"
                    "   `jugar <nombre del juego>`\n\n"
                    "**Juegos disponibles:**\n"
                    "🚓 `FiveM` • 🔫 `Fortnite` • 🤖 `R.E.P.O.` • ⛏️ `Minecraft` • 🎯 `Valorant` • "
                    "🚀 `Among Us` • 👻 `Phasmophobia` • ⚔️ `LoL` • 🔪 `Dead by Daylight`\n\n"
                    "**Reglas anti-spam:**\n"
                    "• El aviso se manda automáticamente al canal dedicado de ese juego.\n"
                    "• Cooldown personal de **1m 30s** entre avisos y pausa de **10 min** tras 2 avisos seguidos en el mismo juego."
                ),
                color=0x5865F2,
            ),
        ),
        (
            "🚓・GUIA-FIVEM",
            ["guia-fivem"],
            discord.Embed(
                title="🚓 GUÍA DE SERVIDORES FIVEM",
                description=(
                    "Consulta el estado y conéctate rápido a nuestros servidores habituales:\n\n"
                    "• **`ip`** — Abre el menú interactivo con botón directo de conexión y comando F8.\n"
                    "• **`!estado`** — Muestra los jugadores conectados en tiempo real en cada servidor.\n"
                    "• **`!reinicios`** — Muestra la cuenta atrás exacta hasta el próximo reinicio (hora española).\n\n"
                    "**Servidores configurados:**\n"
                    "🔹 **Oryzon RP** (`06:00 • 14:00 • 22:00`)\n"
                    "🔹 **Check point** (`05:00 • 13:00 • 21:00`)\n"
                    "🔹 **Origen LS** (`08:00 • 16:00 • 00:00`)\n"
                    "🔹 **FamilyRP** (`04:00 • 12:00 • 20:00`)"
                ),
                color=0x2ECC71,
            ),
        ),
        (
            "🔊・GUIA-VOZ",
            ["guia-voz"],
            discord.Embed(
                title="🔊 GUÍA DE CUEVAS DE VOZ PRIVADAS",
                description=(
                    "Puedes crear tu propia sala de voz temporal al instante:\n\n"
                    "1. Entra en el canal de voz **`➕ Crear Cueva`**.\n"
                    "2. El bot creará automáticamente tu sala **`🔊・Cueva de [TuNombre]`** y te moverá dentro.\n"
                    "3. Cuando todos salgáis de la sala, se eliminará sola sin dejar canales vacíos."
                ),
                color=0x9B59B6,
            ),
        ),
        (
            "📊・GUIA-ESTADISTICAS",
            ["guia-estadisticas"],
            discord.Embed(
                title="📊 GUÍA DE ESTADÍSTICAS EN VIVO",
                description=(
                    "En la parte superior del servidor encontrarás la categoría **`[ 📊 ] ESTADÍSTICAS [ 📊 ]`** con los contadores en tiempo real:\n\n"
                    "• **👥 Miembros:** Total de personas en el servidor.\n"
                    "• **🟢 En línea:** Usuarios conectados o activos en Discord.\n"
                    "• **🔊 En llamada:** Personas hablando ahora mismo en salas de voz.\n\n"
                    "*(Son canales informativos bloqueados que se actualizan solos cada pocos minutos).*"
                ),
                color=0x3498DB,
            ),
        ),
        (
            "🛠️・GUIA-COMANDOS",
            ["guia-comandos"],
            discord.Embed(
                title="🛠️ RESUMEN DE COMANDOS DEL SERVIDOR",
                description=(
                    "**Comandos para todos:**\n"
                    "• `ip` — Menú para conectarse a FiveM.\n"
                    "• `!estado` — Jugadores online en FiveM.\n"
                    "• `!reinicios` — Próximos reinicios en vivo.\n"
                    "• `jugar <juego>` — Avisar al rol de un juego para jugar.\n\n"
                    "**Comandos de administración:**\n"
                    "• `!setupall` — Configura estadísticas, guías, roles y reinicios de golpe.\n"
                    "• `!setupstats` / `!delstats` — Crea o elimina los contadores superiores.\n"
                    "• `!setupguias` / `!setuproles` / `!setupreinicios` — Configura cada sección por separado.\n"
                    "• `ip añadir <nombre> <cfx> [horas]` / `ip borrar <nombre>` — Gestiona servidores FiveM.\n"
                    "• `!reinicios set <servidor> <horas>` — Cambia horarios de reinicio.\n"
                    "• `!resetcd [juego]` — Resetea cooldowns de `jugar`."
                ),
                color=0xE67E22,
            ),
        ),
    ]

    for nombre_canal, claves, embed in guias_def:
        canal = None
        for ch in cat.text_channels:
            nombre_low = ch.name.lower()
            if ch.name == nombre_canal or any(k in nombre_low for k in claves):
                canal = ch
                break
        if canal is None:
            canal = await guild.create_text_channel(nombre_canal, category=cat, overwrites=overwrites_lectura)
        else:
            try:
                await canal.edit(name=nombre_canal, overwrites=overwrites_lectura)
            except Exception:
                pass

        try:
            async for msg in canal.history(limit=20):
                if msg.author == bot.user:
                    await msg.delete()
        except Exception:
            pass

        await canal.send(embed=embed)

    return True


# --- EVENTOS PRINCIPALES ---
@bot.event
async def on_ready():
    bot.add_view(ServidorIPView())
    bot.add_view(RolesJuegosView())

    if not tarea_actualizar_stats.is_running():
        tarea_actualizar_stats.start()
    if not tarea_actualizar_reinicios.is_running():
        tarea_actualizar_reinicios.start()

    print(f"✅ Bot conectado como {bot.user} (ID: {bot.user.id})")


@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return

    # 1. Auto-expulsion inmediata si alguien (incluso Admin) entra en [ 📊 ] ESTADÍSTICAS [ 📊 ]
    if after.channel and after.channel.category and after.channel.category.name == NOMBRE_CAT_STATS:
        try:
            await member.move_to(None)
        except Exception:
            pass
        return

    # 2. Crear cueva de voz temporal al entrar en "➕ Crear Cueva"
    if after.channel and after.channel.name == NOMBRE_CANAL_CREAR_CUEVA:
        guild = member.guild
        categoria = after.channel.category
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, connect=True),
            member: discord.PermissionOverwrite(
                view_channel=True,
                connect=True,
                manage_channels=True,
                move_members=True,
                mute_members=True,
                deafen_members=True,
            ),
            guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, manage_channels=True, move_members=True),
        }
        try:
            nueva_cueva = await guild.create_voice_channel(
                name=f"{PREFIJO_CUEVA}{member.display_name}"[:95],
                category=categoria,
                overwrites=overwrites,
            )
            CUEVAS_ACTIVAS[nueva_cueva.id] = member.id
            await member.move_to(nueva_cueva)
        except Exception as e:
            print(f"⚠️ Error creando cueva de voz: {e}")

    # 3. Borrar cueva temporal si se queda vacia
    if before.channel and (
        before.channel.id in CUEVAS_ACTIVAS or before.channel.name.startswith(PREFIJO_CUEVA)
    ):
        if len(before.channel.members) == 0:
            CUEVAS_ACTIVAS.pop(before.channel.id, None)
            try:
                await before.channel.delete(reason="Cueva de voz vacía")
            except Exception:
                pass


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    contenido = message.content.strip()
    contenido_low = contenido.lower()

    # --- COMANDOS PRIVADOS POR MENSAJE DIRECTO (EXCLUSIVO OWNER_ID) ---
    if message.guild is None:
        if message.author.id == OWNER_ID:
            partes = contenido.split()
            cmd_md = partes[0].lower() if partes else ""

            if cmd_md == "!suspense":
                quitados = []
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
                            quitados.append(g.name)
                        except Exception as e:
                            await message.channel.send(f"❌ Error quitando aislamiento en **{g.name}**: `{e}`")
                if quitados:
                    aviso = await message.channel.send(f"✅ Aislamiento retirado en: **{', '.join(quitados)}**.")
                    await asyncio.sleep(4)
                    try:
                        await aviso.delete()
                    except Exception:
                        pass
                else:
                    await message.channel.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")
                return

            if cmd_md in ("!ban", "!unban", "!kick"):
                if len(partes) < 2 or not partes[1].isdigit():
                    await message.channel.send(f"⚠️ Uso: `{cmd_md} <ID_NUMERICA> [motivo opcional]`")
                    return

                target_id = int(partes[1])
                motivo = " ".join(partes[2:]).strip() if len(partes) > 2 else None

                hecho = False
                for g in bot.guilds:
                    admin_m = g.get_member(OWNER_ID)
                    if admin_m is None:
                        try:
                            admin_m = await g.fetch_member(OWNER_ID)
                        except Exception:
                            admin_m = None
                    if admin_m is None or not admin_m.guild_permissions.administrator:
                        continue

                    try:
                        if cmd_md == "!ban":
                            await g.ban(discord.Object(id=target_id), reason=motivo, delete_message_days=0)
                            await message.channel.send(f"🔨 Usuario `{target_id}` baneado en **{g.name}**.")
                            hecho = True
                        elif cmd_md == "!unban":
                            await g.unban(discord.Object(id=target_id), reason=motivo)
                            await message.channel.send(f"🔓 Usuario `{target_id}` desbaneado en **{g.name}**.")
                            hecho = True
                        elif cmd_md == "!kick":
                            victima = g.get_member(target_id)
                            if victima is None:
                                victima = await g.fetch_member(target_id)
                            await victima.kick(reason=motivo)
                            await message.channel.send(f"👢 Usuario **{victima}** (`{target_id}`) expulsado de **{g.name}**.")
                            hecho = True
                    except Exception as e:
                        await message.channel.send(f"❌ Error ejecutando `{cmd_md}` en **{g.name}**: `{e}`")
                        hecho = True

                if not hecho:
                    await message.channel.send("❌ No tienes permisos de administrador activos en ningún servidor compartido.")
                return

        await bot.process_commands(message)
        return

    # --- COMANDOS SIN PREFIJO EN EL SERVIDOR: "ip" y "jugar <juego>" ---
    if contenido_low == "ip" or contenido_low.startswith("ip "):
        partes_ip = contenido.split()
        sub = partes_ip[1].lower() if len(partes_ip) > 1 else ""

        if sub in ("añadir", "anadir", "agregar", "add"):
            if not es_admin(message.author):
                await message.channel.send("❌ Solo los administradores pueden añadir servidores.")
                return
            if len(partes_ip) < 4:
                await message.channel.send(
                    "⚠️ Uso: `ip añadir <NombreServidor> <cfx_id_o_enlace> [horas opcionales ej: 04:00 12:00 20:00]`"
                )
                return

            nombre_srv = partes_ip[2].strip()
            enlace_raw = partes_ip[3].strip()
            horas_extra = [
                h.strip() for h in partes_ip[4:]
                if re.fullmatch(r"\d{1,2}:\d{2}", h.strip())
            ]
            cfx_id, url_join, connect_cmd = extraer_datos_cfx(enlace_raw)
            clave_exist = buscar_clave_servidor(nombre_srv)
            clave_final = clave_exist or nombre_srv

            info_srv = dict(SERVIDORES_FIVEM.get(clave_final, {}))
            info_srv["cfx_id"] = cfx_id
            info_srv["url"] = url_join
            info_srv["url_join"] = url_join
            info_srv["connect"] = connect_cmd
            if horas_extra:
                info_srv["reinicios"] = sorted(list({f"{int(h.split(':')[0]):02d}:{h.split(':')[1]}" for h in horas_extra}))
            elif "reinicios" not in info_srv:
                info_srv["reinicios"] = []

            SERVIDORES_FIVEM[clave_final] = normalizar_servidor(clave_final, info_srv)
            guardar_servidores(SERVIDORES_FIVEM)
            await actualizar_canal_reinicios(bot)

            await message.channel.send(
                f"✅ Servidor **{clave_final}** guardado (`{connect_cmd}`) y `#reinicios-fivem` actualizado."
            )
            return

        if sub in ("borrar", "eliminar", "del", "remove"):
            if not es_admin(message.author):
                await message.channel.send("❌ Solo los administradores pueden eliminar servidores.")
                return
            if len(partes_ip) < 3:
                await message.channel.send("⚠️ Uso: `ip borrar <NombreServidor>`")
                return
            objetivo = " ".join(partes_ip[2:]).strip()
            clave = buscar_clave_servidor(objetivo)
            if not clave:
                await message.channel.send(f"❌ No encontré ningún servidor llamado **{objetivo}**.")
                return
            del SERVIDORES_FIVEM[clave]
            guardar_servidores(SERVIDORES_FIVEM)
            await actualizar_canal_reinicios(bot)
            await message.channel.send(f"🗑️ Servidor **{clave}** eliminado y `#reinicios-fivem` actualizado.")
            return

        embed = discord.Embed(
            title="🚓 CONEXIÓN A SERVIDORES FIVEM",
            description="Selecciona un servidor en el menú desplegable para ver su estado en vivo y conectarte directamente.",
            color=0x2ECC71,
        )
        await message.channel.send(embed=embed, view=ServidorIPView())
        return

    if contenido_low.startswith("jugar "):
        consulta = contenido_low[6:].strip()
        if not consulta:
            return

        juego_encontrado = None
        for j in JUEGOS:
            if consulta == j["id"] or consulta == j["nombre"].lower() or consulta in j["alias"]:
                juego_encontrado = j
                break
        if juego_encontrado is None:
            for j in JUEGOS:
                if any(consulta in a or a in consulta for a in j["alias"]):
                    juego_encontrado = j
                    break

        if juego_encontrado is None:
            nombres = ", ".join(f"`{j['nombre']}`" for j in JUEGOS)
            await message.channel.send(f"❓ No reconozco ese juego. Disponibles: {nombres}")
            return

        ahora = time.time()
        uid = message.author.id
        jid = juego_encontrado["id"]

        # Cooldown individual: 90 segundos
        ultimo_u = COOLDOWN_USUARIO.get((uid, jid), 0)
        if ahora - ultimo_u < 90:
            restante = int(90 - (ahora - ultimo_u))
            await message.channel.send(
                f"⏳ {message.author.mention}, espera **{restante}s** antes de volver a avisar para **{juego_encontrado['nombre']}**.",
                delete_after=6,
            )
            return

        # Cooldown global por juego tras 2 avisos: 600 segundos (10 min)
        reg_juego = COOLDOWN_JUEGO.get(jid, {"count": 0, "bloqueo_hasta": 0})
        if ahora < reg_juego["bloqueo_hasta"]:
            mins_rest = int((reg_juego["bloqueo_hasta"] - ahora) // 60) + 1
            await message.channel.send(
                f"🛑 Ya se ha avisado varias veces para **{juego_encontrado['nombre']}**. Espera **{mins_rest} min**.",
                delete_after=8,
            )
            return

        guild = message.guild
        rol = discord.utils.get(guild.roles, name=juego_encontrado["rol"])
        if rol is None:
            for r in guild.roles:
                if r.name.lower() == juego_encontrado["rol"].lower():
                    rol = r
                    break

        canal_destino = None
        for ch in guild.text_channels:
            ch_low = ch.name.lower()
            if any(clave in ch_low for clave in juego_encontrado["canal_claves"]):
                canal_destino = ch
                break
        if canal_destino is None:
            canal_destino = message.channel

        COOLDOWN_USUARIO[(uid, jid)] = ahora
        nuevo_count = reg_juego["count"] + 1
        if nuevo_count >= 2:
            COOLDOWN_JUEGO[jid] = {"count": 0, "bloqueo_hasta": ahora + 600}
        else:
            COOLDOWN_JUEGO[jid] = {"count": nuevo_count, "bloqueo_hasta": 0}

        mencion_rol = rol.mention if rol else f"**@{juego_encontrado['rol']}**"
        embed_aviso = discord.Embed(
            title=f"{juego_encontrado['emoji']} ¡BUSCANDO GENTE PARA {juego_encontrado['nombre'].upper()}!",
            description=f"{message.author.mention} está buscando gente para jugar a **{juego_encontrado['nombre']}**.",
            color=0x5865F2,
        )
        await canal_destino.send(content=mencion_rol, embed=embed_aviso)

        if canal_destino.id != message.channel.id:
            await message.channel.send(
                f"📣 Aviso enviado en {canal_destino.mention} para **{juego_encontrado['nombre']}**.",
                delete_after=6,
            )
        return

    await bot.process_commands(message)


# --- COMANDOS DE CONFIGURACION (!setup...) ---
@bot.command(name="setupall")
async def cmd_setupall(ctx):
    if not es_admin(ctx.author):
        await ctx.send("❌ Solo los administradores pueden usar este comando.")
        return

    try:
        await ctx.message.delete()
    except Exception:
        pass

    aviso = await ctx.send("⚙️ Configurando estadísticas, guías, roles y horarios FiveM...")
    ok_stats = await ejecutar_setup_stats(ctx.guild)
    ok_guias = await ejecutar_setup_guias(ctx.guild)
    ok_roles = await ejecutar_setup_roles(ctx.guild)
    ok_rein = await actualizar_canal_reinicios(bot)

    resumen = (
        f"✅ **Configuración completa finalizada:**\n"
        f"• Estadísticas superiores: {'✅' if ok_stats else '⚠️'}\n"
        f"• Canales de guías: {'✅' if ok_guias else '⚠️'}\n"
        f"• Botones de roles en `#rangos`: {'✅' if ok_roles else '⚠️'}\n"
        f"• Tabla de horarios en `#reinicios-fivem`: {'✅' if ok_rein else '⚠️'}"
    )
    await aviso.edit(content=resumen)


@bot.command(name="setupstats")
async def cmd_setupstats(ctx):
    if not es_admin(ctx.author):
        await ctx.send("❌ Solo los administradores pueden usar este comando.")
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ejecutar_setup_stats(ctx.guild)
    await ctx.send("✅ Categoría **`[ 📊 ] ESTADÍSTICAS [ 📊 ]`** creada y actualizada.", delete_after=6)


@bot.command(name="delstats")
async def cmd_delstats(ctx):
    if not es_admin(ctx.author):
        await ctx.send("❌ Solo los administradores pueden usar este comando.")
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    categorias = [c for c in ctx.guild.categories if c.name == NOMBRE_CAT_STATS]
    for cat in categorias:
        for ch in list(cat.channels):
            try:
                await ch.delete()
            except Exception:
                pass
        try:
            await cat.delete()
        except Exception:
            pass
    await ctx.send("🗑️ Categoría de estadísticas eliminada.", delete_after=6)


@bot.command(name="setupguias")
async def cmd_setupguias(ctx):
    if not es_admin(ctx.author):
        await ctx.send("❌ Solo los administradores pueden usar este comando.")
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    await ejecutar_setup_guias(ctx.guild)
    await ctx.send("✅ Canales de guías creados y rellenados en **`[ 😁 ] BIENVENIDOS- [ 🥵 ]`**.", delete_after=6)


@bot.command(name="setuproles")
async def cmd_setuproles(ctx):
    if not es_admin(ctx.author):
        await ctx.send("❌ Solo los administradores pueden usar este comando.")
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ok = await ejecutar_setup_roles(ctx.guild)
    if ok:
        await ctx.send("✅ Tarjeta con los **9 botones de juegos** publicada en `#rangos`.", delete_after=6)
    else:
        await ctx.send("❌ No encontré el canal de rangos.")


@bot.command(name="setupreinicios")
async def cmd_setupreinicios(ctx):
    if not es_admin(ctx.author):
        await ctx.send("❌ Solo los administradores pueden usar este comando.")
        return
    try:
        await ctx.message.delete()
    except Exception:
        pass
    ok = await actualizar_canal_reinicios(bot)
    if ok:
        await ctx.send("✅ Tabla de horarios actualizada en `#reinicios-fivem`.", delete_after=6)
    else:
        await ctx.send("❌ No pude actualizar `#reinicios-fivem`.")


# --- COMANDOS OPERATIVOS FIVEM Y COOLDOWNS ---
@bot.command(name="estado")
async def cmd_estado(ctx):
    if not SERVIDORES_FIVEM:
        await ctx.send("ℹ️ No hay servidores FiveM configurados.")
        return

    msg_carga = await ctx.send("🔄 Consultando jugadores en vivo...")
    embed = discord.Embed(
        title="📡 ESTADO EN VIVO — SERVIDORES FIVEM",
        color=0x3498DB,
        timestamp=datetime.datetime.now(datetime.timezone.utc),
    )

    for nombre, info in SERVIDORES_FIVEM.items():
        data = await asyncio.to_thread(consultar_api_fivem, info.get("cfx_id", ""))
        if data.get("online"):
            jug = data.get("jugadores", 0)
            mx = data.get("max", 0)
            cola = data.get("cola", "0")
            linea = f"🟢 **Online** — `{jug}/{mx}` jugadores" if mx else f"🟢 **Online** — `{jug}` jugadores"
            if str(cola) != "0":
                linea += f" | Cola: `{cola}`"
        else:
            linea = "🔴 **Offline / Sin respuesta**"
        embed.add_field(name=f"🔹 {nombre}", value=linea, inline=False)

    embed.set_footer(text="CHARLETA⭐ • Consulta en tiempo real")
    await msg_carga.edit(content=None, embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx, *, args: str = ""):
    partes = args.strip().split()
    sub = partes[0].lower() if partes else ""

    if sub == "set":
        if not es_admin(ctx.author):
            await ctx.send("❌ Solo los administradores pueden modificar los horarios.")
            return
        if len(partes) < 3:
            await ctx.send("⚠️ Uso: `!reinicios set <Servidor> <HH:MM> [HH:MM ...]` (o `ninguno` para vaciar)")
            return

        # Permitir nombres de servidor de varias palabras buscando coincidencias desde el inicio
        clave = None
        idx_horas = 2
        for i in range(len(partes) - 1, 1, -1):
            candidato = " ".join(partes[1:i])
            encontrada = buscar_clave_servidor(candidato)
            if encontrada:
                clave = encontrada
                idx_horas = i
                break
        if clave is None:
            clave = buscar_clave_servidor(partes[1])
            idx_horas = 2

        if not clave:
            await ctx.send(f"❌ No encontré el servidor `{partes[1]}`. Disponibles: {', '.join(SERVIDORES_FIVEM.keys())}")
            return

        tokens_horas = partes[idx_horas:]
        if len(tokens_horas) == 1 and tokens_horas[0].lower() in ("ninguno", "none", "limpiar", "borrar"):
            nuevas = []
        else:
            nuevas = []
            for h in tokens_horas:
                if re.fullmatch(r"\d{1,2}:\d{2}", h.strip()):
                    hh, mm = h.strip().split(":")
                    nuevas.append(f"{int(hh):02d}:{mm}")
            nuevas = sorted(list(set(nuevas)))

        SERVIDORES_FIVEM[clave]["reinicios"] = nuevas
        guardar_servidores(SERVIDORES_FIVEM)
        await actualizar_canal_reinicios(bot)

        fmt = " • ".join(f"`{h}`" for h in nuevas) if nuevas else "Sin reinicios"
        await ctx.send(f"✅ Horarios de **{clave}** actualizados a: {fmt} (y `#reinicios-fivem` sincronizado).")
        return

    embed = construir_embed_reinicios()
    await ctx.send(embed=embed)


@bot.command(name="resetcd")
async def cmd_resetcd(ctx, *, juego: str = ""):
    if not es_admin(ctx.author):
        await ctx.send("❌ Solo los administradores pueden resetear cooldowns.")
        return

    objetivo = juego.strip().lower()
    if not objetivo:
        COOLDOWN_USUARIO.clear()
        COOLDOWN_JUEGO.clear()
        await ctx.send("✅ Todos los cooldowns de `jugar` han sido reseteados.")
        return

    eliminados = 0
    for k in list(COOLDOWN_USUARIO.keys()):
        if objetivo in k[1].lower():
            del COOLDOWN_USUARIO[k]
            eliminados += 1
    for k in list(COOLDOWN_JUEGO.keys()):
        if objetivo in k.lower():
            del COOLDOWN_JUEGO[k]
            eliminados += 1

    await ctx.send(f"✅ Cooldowns reseteados para `{objetivo}`.")


# --- CARGA OPCIONAL DE MODULO DE TROLEO (susto_charleta.py) ---
try:
    import susto_charleta
    if hasattr(susto_charleta, "registrar_susto"):
        susto_charleta.registrar_susto(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except ImportError:
    print("ℹ️ Módulo susto_charleta no presente (omitido).")
except Exception as e:
    print(f"⚠️ Error cargando susto_charleta: {e}")


if __name__ == "__main__":
    TOKEN = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN") or os.getenv("BOT_TOKEN")
    if not TOKEN:
        print("❌ ERROR: Falta la variable de entorno DISCORD_TOKEN / TOKEN.")
        sys.exit(1)

    t_web = threading.Thread(target=iniciar_flask, daemon=True)
    t_web.start()
    bot.run(TOKEN)
