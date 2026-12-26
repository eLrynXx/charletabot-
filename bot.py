import os
import re
import sys
import json
import time
import asyncio
import datetime
import threading
import urllib.request
import urllib.error
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands
from flask import Flask

sys.stdout.reconfigure(line_buffering=True)

ZONA_ES = ZoneInfo("Europe/Madrid")
OWNER_ID = 1476943581276147743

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
        "color": 0xE67E22,
    },
    "Origen LS": {
        "cfx_id": "3q788o",
        "url": "https://cfx.re/join/3q788o",
        "url_join": "https://cfx.re/join/3q788o",
        "connect": "connect cfx.re/join/3q788o",
        "reinicios": ["07:00", "15:00", "23:00"],
        "logo": None,
        "color": 0x2ECC71,
    },
}

JUEGOS = {
    "fivem": {"rol": "FiveM", "canal": "fivem"},
    "valorant": {"rol": "Valorant", "canal": "valorant"},
    "cs2": {"rol": "CS2", "canal": "cs2"},
    "fortnite": {"rol": "Fortnite", "canal": "fortnite"},
    "lol": {"rol": "LoL", "canal": "lol"},
    "minecraft": {"rol": "Minecraft", "canal": "minecraft"},
    "rocket": {"rol": "Rocket League", "canal": "rocket-league"},
    "fifa": {"rol": "EA FC", "canal": "ea-fc"},
    "rust": {"rol": "Rust", "canal": "rust"},
}

COOLDOWN_USUARIO = {}
COOLDOWN_JUEGO = {}

app = Flask(__name__)


@app.route("/")
def index():
    return "CharletaBot limpio activo 24/7"


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


def consultar_fivem(cfx_id: str):
    if not cfx_id:
        return None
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


def proximo_reinicio_str(lista_horas):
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
    return f"{hora_txt} (en {total_min // 60}h {total_min % 60}m)"


def construir_embed_servidor(nombre: str, info: dict, estado: dict):
    color = info.get("color") or 0x2ECC71
    embed = discord.Embed(title=f"🎮 {nombre}", color=color)
    if estado and estado.get("online"):
        embed.add_field(
            name="🟢 Estado",
            value=f"**Online** ({estado['jugadores']}/{estado['max']} jugadores | Cola: `{estado['cola']}`)",
            inline=False,
        )
    else:
        embed.add_field(name="🔴 Estado", value="**Offline / No responde**", inline=False)

    connect_cmd = info.get("connect") or info.get("url") or ""
    if connect_cmd:
        embed.add_field(name="🔗 Conexión F8", value=f"```{connect_cmd}```", inline=False)

    reins = info.get("reinicios", [])
    if reins:
        horas_fmt = " • ".join(f"`{h}`" for h in reins)
        embed.add_field(
            name="⏰ Reinicios (Hora ES)",
            value=f"{horas_fmt}\n⏳ **Próximo:** {proximo_reinicio_str(reins)}",
            inline=False,
        )
    return embed


class BotonConectarView(discord.ui.View):
    def __init__(self, url: str, nombre: str):
        super().__init__(timeout=120)
        if url and url.startswith("http"):
            self.add_item(discord.ui.Button(label=f"Entrar a {nombre}", url=url, style=discord.ButtonStyle.link))


class MenuServidoresSelect(discord.ui.Select):
    def __init__(self, author_id: int):
        self.author_id = author_id
        options = []
        for nombre in list(SERVIDORES_FIVEM.keys())[:25]:
            options.append(discord.SelectOption(label=nombre, value=nombre, emoji="🎮"))
        if not options:
            options.append(discord.SelectOption(label="Sin servidores", value="none"))
        super().__init__(placeholder="Selecciona un servidor de FiveM...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Escribe `ip` tú mismo para abrir tu propio menú.", ephemeral=True)
            return
        seleccion = self.values[0]
        if seleccion == "none" or seleccion not in SERVIDORES_FIVEM:
            await interaction.response.send_message("No hay servidores configurados.", ephemeral=True)
            return
        await interaction.response.defer()
        info = SERVIDORES_FIVEM[seleccion]
        estado = await asyncio.to_thread(consultar_fivem, info.get("cfx_id", ""))
        embed = construir_embed_servidor(seleccion, info, estado)
        url_btn = info.get("url") or info.get("url_join") or ""
        view = BotonConectarView(url_btn, seleccion)
        await interaction.edit_original_response(embed=embed, view=view)


class MenuServidoresView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=120)
        self.add_item(MenuServidoresSelect(author_id))


@bot.event
async def on_ready():
    print(f"✅ CharletaBot conectado como {bot.user} (ID: {bot.user.id})")


@bot.command(name="estado")
async def cmd_estado(ctx):
    if not SERVIDORES_FIVEM:
        await ctx.send("No hay servidores configurados.")
        return
    embed = discord.Embed(title="📡 ESTADO EN VIVO - FIVEM", color=0x3498DB)
    for nombre, info in SERVIDORES_FIVEM.items():
        est = await asyncio.to_thread(consultar_fivem, info.get("cfx_id", ""))
        if est and est.get("online"):
            val = f"🟢 **Online** — `{est['jugadores']}/{est['max']}` | Cola: `{est['cola']}`"
        else:
            val = "🔴 **Offline**"
        embed.add_field(name=nombre, value=val, inline=False)
    await ctx.send(embed=embed)


@bot.command(name="reinicios")
async def cmd_reinicios(ctx):
    if not SERVIDORES_FIVEM:
        await ctx.send("No hay servidores configurados.")
        return
    embed = discord.Embed(title="⏰ PRÓXIMOS REINICIOS (HORA ESPAÑOLA)", color=0xF1C40F)
    for nombre, info in SERVIDORES_FIVEM.items():
        reins = info.get("reinicios", [])
        if reins:
            horas_fmt = " • ".join(f"`{h}`" for h in reins)
            val = f"🕒 {horas_fmt}\n⏳ **Próximo:** {proximo_reinicio_str(reins)}"
        else:
            val = "Sin reinicios programados"
        embed.add_field(name=nombre, value=val, inline=False)
    await ctx.send(embed=embed)


@bot.command(name="resetcd")
@commands.has_permissions(administrator=True)
async def cmd_resetcd(ctx):
    COOLDOWN_USUARIO.clear()
    COOLDOWN_JUEGO.clear()
    await ctx.send("✅ Cooldowns del comando `jugar` reseteados.")


@bot.command(name="codigo")
@commands.has_permissions(administrator=True)
async def cmd_codigo(ctx):
    dump = json.dumps(SERVIDORES_FIVEM, indent=4, ensure_ascii=False)
    msg = f"```python\nSERVIDORES_FIVEM = {dump}\n```"
    if len(msg) <= 1990:
        await ctx.send(msg)
    else:
        await ctx.send(msg[:1985] + "\n```")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    contenido = (message.content or "").strip()
    lower = contenido.lower()

    # Comandos exclusivos por Mensaje Directo para OWNER_ID
    if message.guild is None:
        if message.author.id == OWNER_ID:
            if lower == "!suspense":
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
                            aviso = await message.channel.send(f"✅ Listo en **{g.name}**.")
                            await asyncio.sleep(3)
                            await aviso.delete()
                        except Exception as e:
                            await message.channel.send(f"❌ Error en **{g.name}**: `{e}`")
                return

            if lower.startswith(("!ban ", "!unban ", "!kick ")):
                partes = contenido.split(maxsplit=2)
                accion = partes[0].lower()
                if len(partes) < 2 or not partes[1].strip().isdigit():
                    await message.channel.send(f"⚠️ Uso: `{accion} <ID_NUMERICA> [motivo opcional]`")
                    return
                target_id = int(partes[1].strip())
                motivo = partes[2].strip() if len(partes) > 2 else f"Acción ejecutada por {message.author}"

                for g in bot.guilds:
                    admin_member = g.get_member(OWNER_ID)
                    if admin_member is None:
                        try:
                            admin_member = await g.fetch_member(OWNER_ID)
                        except Exception:
                            admin_member = None
                    if not admin_member or not admin_member.guild_permissions.administrator:
                        continue

                    try:
                        if accion == "!ban":
                            await g.ban(discord.Object(id=target_id), reason=motivo, delete_message_days=0)
                            await message.channel.send(f"🔨 Usuario `{target_id}` baneado en **{g.name}**.")
                        elif accion == "!unban":
                            await g.unban(discord.Object(id=target_id), reason=motivo)
                            await message.channel.send(f"🔓 Usuario `{target_id}` desbaneado en **{g.name}**.")
                        elif accion == "!kick":
                            target_member = g.get_member(target_id) or await g.fetch_member(target_id)
                            await target_member.kick(reason=motivo)
                            await message.channel.send(f"👢 Usuario `{target_id}` expulsado de **{g.name}**.")
                    except Exception as e:
                        await message.channel.send(f"❌ Error en **{g.name}**: `{e}`")
                return
        return

    # Comando sin prefijo: ip
    if lower == "ip":
        if not SERVIDORES_FIVEM:
            await message.channel.send("No hay servidores configurados.")
            return
        embed = discord.Embed(
            title="🌐 CONEXIÓN DIRECTA - FIVEM",
            description="Elige un servidor en el menú desplegable para ver jugadores en vivo, reinicios y botón de entrada.",
            color=0x2ECC71,
        )
        await message.channel.send(embed=embed, view=MenuServidoresView(message.author.id))
        return

    # Comando sin prefijo: jugar <juego>
    if lower.startswith("jugar "):
        juego_key = lower[6:].strip()
        if juego_key in JUEGOS:
            ahora = time.time()
            ult_user = COOLDOWN_USUARIO.get(message.author.id, 0)
            if ahora - ult_user < 90:
                restante = int(90 - (ahora - ult_user))
                aviso = await message.channel.send(f"⏳ Espera `{restante}s` antes de volver a avisar.")
                await asyncio.sleep(4)
                try:
                    await aviso.delete()
                except Exception:
                    pass
                return

            info_j = JUEGOS[juego_key]
            rol = discord.utils.get(message.guild.roles, name=info_j["rol"])
            canal_dest = discord.utils.find(lambda c: info_j["canal"] in c.name.lower(), message.guild.text_channels) or message.channel
            COOLDOWN_USUARIO[message.author.id] = ahora
            mencion = rol.mention if rol else f"**@{info_j['rol']}**"
            await canal_dest.send(f"🎮 {mencion} — {message.author.mention} busca gente para jugar a **{info_j['rol']}**.")
            return

    await bot.process_commands(message)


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
except Exception as e:
    print(f"⚠️ Error cargando ia_charleta: {e}")

try:
    import susto_charleta
    susto_charleta.registrar_susto(bot)
    print("✅ Módulo susto_charleta cargado correctamente.")
except Exception as e:
    print(f"ℹ️ Módulo susto_charleta no activo: {e}")


if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    token = os.getenv("TOKEN", "").strip()
    if not token:
        print("❌ Falta la variable TOKEN en el entorno.")
        sys.exit(1)
    bot.run(token)
