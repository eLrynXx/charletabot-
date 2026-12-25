import os
import re
import json
import datetime
import urllib.request
from zoneinfo import ZoneInfo
import discord
from discord.ext import commands
from google import genai
from google.genai import types

ARCHIVO_CONFIG_IA = "ia_config.json"


def cargar_config_ia():
    if os.path.exists(ARCHIVO_CONFIG_IA):
        try:
            with open(ARCHIVO_CONFIG_IA, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"canal_chat_id": None, "canal_guia_id": None, "categoria_id": None}


def guardar_config_ia(data):
    try:
        with open(ARCHIVO_CONFIG_IA, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error guardando config IA: {e}")


def consultar_api_fivem_ia(codigo):
    url = f"https://servers-frontend.fivem.net/api/servers/single/{codigo}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            if resp.status == 200:
                raw = json.loads(resp.read().decode("utf-8"))
                data = raw.get("Data", {})
                clientes = data.get("clients", 0)
                max_clientes = data.get("sv_maxclients", 0)
                vars_sv = data.get("vars", {})
                cola = "0"
                for k, v in vars_sv.items():
                    if "queue" in k.lower() or "cola" in k.lower():
                        cola = str(v)
                        break
                if clientes >= max_clientes and max_clientes > 0 and cola == "0":
                    cola = "NaN"
                return {
                    "estado": "ONLINE",
                    "jugadores": f"{clientes}/{max_clientes}",
                    "cola": f"SÍ ({cola})" if (clientes >= max_clientes and max_clientes > 0) else "NO (0 en cola)",
                }
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            return {"estado": "PROTEGIDO", "jugadores": "Protegido", "cola": "Desconocida"}
    except Exception:
        pass
    return {"estado": "OFFLINE", "jugadores": "0/0", "cola": "NO"}


def registrar_ia(bot, **kwargs):
    juegos = kwargs.get("juegos", {})
    servidores_fivem = kwargs.get("servidores_fivem", {})
    cd_usuario = kwargs.get("cd_usuario", {})
    cd_juego = kwargs.get("cd_juego", {})
    avisos_juego = kwargs.get("avisos_juego", {})

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    cliente_ia = genai.Client(api_key=api_key) if api_key else None

    @bot.command(name="canalesia")
    async def cmd_canalesia(ctx, accion: str = ""):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        if not ctx.author.guild_permissions.administrator:
            return

        accion = accion.lower().strip()
        cfg = cargar_config_ia()

        if accion == "crear":
            guild = ctx.guild
            overwrites_guia = {
                guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
            }
            overwrites_chat = {
                guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
            }

            categoria = await guild.create_category("[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]")
            canal_guia = await guild.create_text_channel("📖┆ɢᴜɪᴀ-ɪᴀ", category=categoria, overwrites=overwrites_guia)
            canal_chat = await guild.create_text_channel("🤖┆ᴄʜᴀᴛ-ɪᴀ", category=categoria, overwrites=overwrites_chat)

            embed_guia = discord.Embed(
                title="🤖 ASISTENTE IA DE CHARLETA",
                description=(
                    f"Usa exclusivamente el canal {canal_chat.mention} para interactuar con la IA.\n\n"
                    "**¿Cómo activarla?**\n"
                    "• Escribe `charleta` seguido de tu pregunta u orden (ej. `charleta cuántos grados hace en Madrid`).\n"
                    "• O menciona directamente a `@CharletaBot` en ese canal.\n\n"
                    "**¿Qué puede hacer?**\n"
                    "• **Consultas generales:** Responde cualquier duda con búsqueda en internet en tiempo real.\n"
                    "• **Órdenes de FiveM:** `charleta dame la ip de Origen LS` / `charleta estado de Check point` / `charleta cuándo reinicia Oryzon RP`.\n"
                    "• **Avisos de juego:** `charleta avisa a los de Valorant que buscamos gente` (respeta roles y cooldowns).\n"
                    "• **Admin:** `charleta resetea los cooldowns`."
                ),
                color=discord.Color.from_rgb(88, 101, 242),
            )
            embed_guia.set_footer(text="CHARLETA⭐ • Ejecutor directo sin rodeos")
            await canal_guia.send(embed=embed_guia)

            cfg["categoria_id"] = categoria.id
            cfg["canal_guia_id"] = canal_guia.id
            cfg["canal_chat_id"] = canal_chat.id
            guardar_config_ia(cfg)

            aviso = await ctx.send(f"✅ Categoría de IA creada: {canal_guia.mention} y {canal_chat.mention}.")
            await aviso.delete(delay=6)

        elif accion == "borrar":
            guild = ctx.guild
            for key in ("canal_chat_id", "canal_guia_id", "categoria_id"):
                cid = cfg.get(key)
                if cid:
                    ch = guild.get_channel(cid)
                    if ch:
                        try:
                            await ch.delete()
                        except Exception:
                            pass
            guardar_config_ia({"canal_chat_id": None, "canal_guia_id": None, "categoria_id": None})
            aviso = await ctx.send("🗑️ Categoría y canales de IA eliminados.")
            await aviso.delete(delay=5)
        else:
            aviso = await ctx.send("Uso: `!canalesia crear` o `!canalesia borrar`", delete_after=6)

    @bot.listen("on_message")
    async def listener_ia(message):
        if message.author.bot or not message.guild:
            return

        contenido = message.content.strip()
        if not contenido or contenido.startswith("!") or contenido.startswith("/"):
            return

        mencionado = bot.user in message.mentions
        prefijo_charleta = re.match(r"^charleta\b[:,\s]*", contenido, flags=re.IGNORECASE)

        if not mencionado and not prefijo_charleta:
            return

        cfg = cargar_config_ia()
        canal_permitido_id = cfg.get("canal_chat_id")

        if canal_permitido_id and message.channel.id != canal_permitido_id:
            try:
                await message.delete()
            except Exception:
                pass
            await message.channel.send(
                f"{message.author.mention} usa <#{canal_permitido_id}> para hablar con la IA.",
                delete_after=5,
            )
            return

        if not cliente_ia:
            await message.reply("❌ Falta configurar `GEMINI_API_KEY` en Render.", delete_after=8)
            return

        prompt_usuario = contenido
        if mencionado:
            prompt_usuario = prompt_usuario.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if prefijo_charleta:
            prompt_usuario = re.sub(r"^charleta\b[:,\s]*", "", prompt_usuario, flags=re.IGNORECASE).strip()

        if not prompt_usuario:
            await message.reply("Indica qué quieres consultar o ejecutar.", delete_after=6)
            return

        def fn_consultar_servidor_fivem(nombre_servidor: str) -> str:
            """Consulta la IP, estado, jugadores y enlace directo de un servidor de FiveM."""
            if not servidores_fivem:
                return "No hay servidores configurados."
            busq = nombre_servidor.lower().strip()
            elegido = None
            datos_sv = None
            for nombre, info in servidores_fivem.items():
                if busq in nombre.lower() or nombre.lower() in busq:
                    elegido = nombre
                    datos_sv = info
                    break
            if not elegido:
                return f"Servidor no encontrado. Disponibles: {', '.join(servidores_fivem.keys())}"

            codigo = datos_sv.get("codigo", "")
            connect_cmd = datos_sv.get("connect", f"connect {codigo}")
            estado_api = consultar_api_fivem_ia(codigo) if codigo else {"estado": "DESCONOCIDO", "jugadores": "?", "cola": "?"}
            return (
                f"Servidor: {elegido} | Estado: {estado_api['estado']} | "
                f"Jugadores: {estado_api['jugadores']} | Cola: {estado_api['cola']} | "
                f"F8: `{connect_cmd}` | Directo: https://cfx.re/join/{codigo}"
            )

        def fn_consultar_reinicios(nombre_servidor: str = "") -> str:
            """Calcula cuánto falta para el próximo reinicio de los servidores de FiveM."""
            ahora = datetime.datetime.now(ZoneInfo("Europe/Madrid"))
            lineas = []
            for nombre, info in servidores_fivem.items():
                if nombre_servidor and nombre_servidor.lower() not in nombre.lower():
                    continue
                horas = info.get("reinicios", [])
                if not horas:
                    lineas.append(f"{nombre}: sin horarios registrados.")
                    continue
                candidatos = []
                for h_str in horas:
                    hh, mm = map(int, h_str.split(":"))
                    dt_r = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
                    if dt_r <= ahora:
                        dt_r += datetime.timedelta(days=1)
                    candidatos.append((dt_r - ahora, h_str))
                candidatos.sort(key=lambda x: x[0])
                diff, prox_h = candidatos[0]
                mins_totales = int(diff.total_seconds() // 60)
                h_rest = mins_totales // 60
                m_rest = mins_totales % 60
                lineas.append(f"{nombre}: próximo a las {prox_h} (faltan {h_rest}h {m_rest}m)")
            return "\n".join(lineas) if lineas else "No se encontraron horarios de reinicio."

        def fn_resetear_cooldowns(juego: str = "") -> str:
            """Resetea los cooldowns de anuncios de juegos (solo administradores)."""
            if not message.author.guild_permissions.administrator:
                return "Permiso denegado: solo administradores pueden resetear cooldowns."
            if not juego:
                cd_usuario.clear()
                cd_juego.clear()
                avisos_juego.clear()
                return "Todos los cooldowns de usuarios y juegos han sido reseteados."
            for j_nombre in juegos.keys():
                if juego.lower() in j_nombre.lower():
                    cd_juego.pop(j_nombre, None)
                    avisos_juego.pop(j_nombre, None)
                    return f"Cooldown de {j_nombre} reseteado."
            return f"Juego no encontrado. Disponibles: {', '.join(juegos.keys())}"

        async def ejecutar_aviso_juego(nombre_juego: str):
            elegido = None
            datos_j = None
            for j_nom, j_info in juegos.items():
                if nombre_juego.lower() in j_nom.lower() or j_nom.lower() in nombre_juego.lower():
                    elegido = j_nom
                    datos_j = j_info
                    break
            if not elegido:
                return f"Juego no reconocido. Disponibles: {', '.join(juegos.keys())}"

            rol_id = datos_j["rol"]
            canal_id = datos_j["canal"]
            emoji = datos_j.get("emoji", "🎮")

            rol = message.guild.get_role(rol_id)
            if not rol or rol not in message.author.roles:
                return f"No tienes el rol de {elegido}. Póntelo primero en #rangos."

            ahora_ts = datetime.datetime.now().timestamp()
            fin_user = cd_usuario.get(message.author.id, 0)
            if ahora_ts < fin_user:
                rest = int(fin_user - ahora_ts)
                return f"Cooldown activo: espera {rest}s antes de lanzar otro aviso."

            fin_juego = cd_juego.get(elegido, 0)
            if ahora_ts < fin_juego:
                rest_m = int((fin_juego - ahora_ts) // 60) + 1
                return f"Límite alcanzado para {elegido}. Disponible en ~{rest_m} minutos."

            canal_dest = message.guild.get_channel(canal_id)
            if not canal_dest:
                return "Canal de destino no encontrado."

            cd_usuario[message.author.id] = ahora_ts + 90
            hist = [t for t in avisos_juego.get(elegido, []) if ahora_ts - t < 600]
            hist.append(ahora_ts)
            avisos_juego[elegido] = hist

            embed = discord.Embed(
                title=f"{emoji} ¡Se busca gente para {elegido}!",
                description=f"{message.author.mention} está buscando gente para jugar.",
                color=discord.Color.green(),
                timestamp=datetime.datetime.now(datetime.timezone.utc),
            )
            if message.author.display_avatar:
                embed.set_thumbnail(url=message.author.display_avatar.url)
            embed.set_footer(text="CHARLETA⭐")

            await canal_dest.send(content=rol.mention, embed=embed)

            if len(hist) >= 2:
                cd_juego[elegido] = ahora_ts + 600
                avisos_juego[elegido] = []
                await canal_dest.send(
                    f"⏳ Se ha llegado al límite de anuncios de **{elegido}**. Se podrá volver a avisar en **10 minutos**.",
                    delete_after=600,
                )

            return f"Aviso enviado en {canal_dest.mention} mencionando a {elegido}."

        instrucciones = (
            "Eres la IA integrada de CharletaBot en Discord. "
            "Responde siempre de forma seca, directa, clara y concisa. "
            "PROHIBIDO el colegueo, chistes, introducciones largas o lenguaje de NPC. "
            "Si el usuario pide una acción del servidor (IP/estado de FiveM, reinicios, avisar para jugar o resetear cooldowns), "
            "usa las herramientas disponibles y confirma el resultado en una o dos líneas máximo. "
            "Si es una consulta general, responde con datos precisos."
        )

        async with message.channel.typing():
            try:
                # Detección directa de orden de aviso de juego (async)
                m_aviso = re.search(r"\b(avisa|anuncia|busca)\b.*\b(" + "|".join(re.escape(k) for k in juegos.keys()) + r")\b", prompt_usuario, flags=re.IGNORECASE)
                if m_aviso and juegos:
                    res_aviso = await ejecutar_aviso_juego(m_aviso.group(2))
                    await message.reply(res_aviso)
                    return

                response = await cliente_ia.aio.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt_usuario,
                    config=types.GenerateContentConfig(
                        system_instruction=instrucciones,
                        tools=[
                            fn_consultar_servidor_fivem,
                            fn_consultar_reinicios,
                            fn_resetear_cooldowns,
                        ],
                        temperature=0.3,
                    ),
                )

                texto_final = (response.text or "").strip()
                if not texto_final:
                    # Fallback con búsqueda web si no se activó función local
                    resp_web = await cliente_ia.aio.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=prompt_usuario,
                        config=types.GenerateContentConfig(
                            system_instruction=instrucciones,
                            tools=[{"google_search": {}}],
                            temperature=0.3,
                        ),
                    )
                    texto_final = (resp_web.text or "Sin respuesta.").strip()

                if len(texto_final) > 1950:
                    texto_final = texto_final[:1950] + "..."

                await message.reply(texto_final)
            except Exception as e:
                print(f"Error en IA CharletaBot: {e}")
                await message.reply(f"❌ Error ejecutando la consulta de IA: `{e}`", delete_after=10)
