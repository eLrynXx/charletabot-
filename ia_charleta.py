import os
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import discord
from discord.ext import commands
from google import genai
from google.genai import types

ZONA_ES = ZoneInfo("Europe/Madrid")
ARCHIVO_CONFIG_IA = "config_ia.json"

INSTRUCCIONES_IA = (
    "Eres CharletaBot, un asistente de inteligencia artificial integrado en un servidor de Discord. "
    "Responde siempre de forma directa, objetiva, precisa y concisa. "
    "No uses lenguaje informal de colegueo, bromas innecesarias, ni rodeos; ve estrictamente al grano. "
    "Si el usuario pide ejecutar una acción del servidor (consultar servidores de FiveM, ver reinicios, avisar para jugar, "
    "resetear cooldowns o añadir servidores), utiliza las herramientas disponibles y confirma la ejecución brevemente. "
    "Si el usuario hace cualquier consulta general (clima, datos, dudas, cálculos, búsquedas), responde con precisión utilizando la búsqueda web si es necesario."
)

def cargar_config_ia():
    if os.path.exists(ARCHIVO_CONFIG_IA):
        try:
            with open(ARCHIVO_CONFIG_IA, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"canal_ia_id": None, "categoria_ia_id": None, "canal_guia_id": None}

def guardar_config_ia(data):
    try:
        with open(ARCHIVO_CONFIG_IA, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass

def registrar_ia(bot, servidores_fivem, juegos_config, canal_rangos_id, cooldown_usuario, cooldown_juego, historial_avisos_juego, consultar_api_fivem_fn, guardar_servidores_fn):
    config_ia = cargar_config_ia()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    cliente_gemini = genai.Client(api_key=api_key) if api_key else None

    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx, accion: str = ""):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        accion = accion.lower().strip()
        guild = ctx.guild

        if accion == "crear":
            if config_ia.get("canal_ia_id"):
                canal_existente = guild.get_channel(config_ia["canal_ia_id"])
                if canal_existente:
                    await ctx.send(f"⚠️ Los canales de IA ya están creados en {canal_existente.mention}. Usa `!canalesia borrar` si quieres recrearlos.", delete_after=8)
                    return

            overwrites_guia = {
                guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True)
            }
            overwrites_chat = {
                guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, embed_links=True)
            }

            categoria = await guild.create_category("🤖 INTELIGENCIA ARTIFICIAL")
            canal_guia = await guild.create_text_channel("📖・ɢᴜɪᴀ-ɪᴀ", category=categoria, overwrites=overwrites_guia)
            canal_chat = await guild.create_text_channel("🤖・ᴄʜᴀᴛ-ɪᴀ", category=categoria, overwrites=overwrites_chat)

            config_ia["categoria_ia_id"] = categoria.id
            config_ia["canal_guia_id"] = canal_guia.id
            config_ia["canal_ia_id"] = canal_chat.id
            guardar_config_ia(config_ia)

            embed_guia = discord.Embed(
                title="🤖 GUÍA DE USO — INTELIGENCIA ARTIFICIAL",
                description=(
                    f"Este asistente responde únicamente en {canal_chat.mention} para mantener ordenados el resto de canales.\n\n"
                    "**Cómo activarlo:**\n"
                    "• Escribe **`charleta`** seguido de tu consulta u orden.\n"
                    "• O menciona directamente a **`@CharletaBot`**.\n\n"
                    "**Consultas generales (con búsqueda web en tiempo real):**\n"
                    "• *\"Charleta qué temperatura hace ahora en Madrid\"*\n"
                    "• *\"Charleta resume en 3 puntos cómo funciona...\"*\n\n"
                    "**Órdenes del servidor:**\n"
                    "• *\"Charleta estado de Origen LS\"* / *\"Charleta ip de Check point\"*\n"
                    "• *\"Charleta cuándo reinicia Oryzon RP\"*\n"
                    "• *\"Charleta avisa para jugar a Valorant\"*\n"
                    "• *\"Charleta resetea cooldowns\"* *(Administradores)*"
                ),
                color=0x2B2D31
            )
            embed_guia.set_footer(text="CHARLETA⭐ • Sistema IA")
            await canal_guia.send(embed=embed_guia)
            await ctx.send(f"✅ Categoría y canales de IA creados correctamente: {canal_chat.mention}", delete_after=8)

        elif accion == "borrar":
            for key in ["canal_guia_id", "canal_ia_id", "categoria_ia_id"]:
                cid = config_ia.get(key)
                if cid:
                    ch = guild.get_channel(cid)
                    if ch:
                        try:
                            await ch.delete()
                        except Exception:
                            pass
                    config_ia[key] = None
            guardar_config_ia(config_ia)
            await ctx.send("🗑️ Categoría y canales de IA eliminados.", delete_after=6)
        else:
            await ctx.send("Uso: `!canalesia crear` o `!canalesia borrar`", delete_after=6)

    async def ejecutar_orden_ia(message, prompt_usuario):
        if not cliente_gemini:
            await message.reply("❌ Falta configurar la variable `GEMINI_API_KEY` en Render.", delete_after=10)
            return

        es_admin = message.author.guild_permissions.administrator
        ahora_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()
        ahora_es = datetime.datetime.now(ZONA_ES)

        def tool_estado_servidor(nombre_servidor: str) -> str:
            """Consulta el estado online/offline, jugadores actuales, máximos, IP connect y horarios de reinicio de un servidor de FiveM."""
            objetivo = nombre_servidor.lower().strip()
            encontrado = None
            nombre_real = ""
            for k, v in servidores_fivem.items():
                if objetivo in k.lower() or k.lower() in objetivo:
                    encontrado = v
                    nombre_real = k
                    break
            if not encontrado:
                return f"Servidor '{nombre_servidor}' no encontrado. Disponibles: {', '.join(servidores_fivem.keys())}."

            codigo = encontrado.get("codigo", "")
            connect_cmd = encontrado.get("connect", f"connect {codigo}")
            reinicios = ", ".join(encontrado.get("reinicios", [])) or "No configurados"
            datos = consultar_api_fivem_fn(codigo) if codigo else None

            if datos and datos.get("online"):
                jug = datos.get("jugadores", 0)
                max_j = datos.get("max", 0)
                cola = datos.get("cola", "NO (0 en cola)")
                return (
                    f"Servidor: {nombre_real} | Estado: ONLINE | Jugadores: {jug}/{max_j} | "
                    f"Cola: {cola} | Connect: {connect_cmd} | Enlace directo: https://cfx.re/join/{codigo} | Reinicios: {reinicios}"
                )
            elif datos and datos.get("protegido"):
                return (
                    f"Servidor: {nombre_real} | Estado: ONLINE (Contador protegido por escudo) | "
                    f"Connect: {connect_cmd} | Enlace directo: https://cfx.re/join/{codigo} | Reinicios: {reinicios}"
                )
            else:
                return f"Servidor: {nombre_real} | Estado: OFFLINE o sin respuesta | Connect: {connect_cmd} | Reinicios: {reinicios}"

        def tool_proximos_reinicios() -> str:
            """Calcula cuánto tiempo falta para el próximo reinicio de todos los servidores de FiveM configurados."""
            res = []
            for nombre, info in servidores_fivem.items():
                horas = info.get("reinicios", [])
                if not horas:
                    res.append(f"{nombre}: sin horarios configurados.")
                    continue
                mejores = []
                for h_str in horas:
                    try:
                        hh, mm = map(int, h_str.split(":"))
                        cand = ahora_es.replace(hour=hh, minute=mm, second=0, microsecond=0)
                        if cand <= ahora_es:
                            cand += datetime.timedelta(days=1)
                        diff = cand - ahora_es
                        mins = int(diff.total_seconds() // 60)
                        mejores.append((mins, h_str))
                    except Exception:
                        pass
                if mejores:
                    mejores.sort()
                    mins, h_str = mejores[0]
                    res.append(f"{nombre}: próximo reinicio a las {h_str} (en {mins // 60}h {mins % 60}m).")
            return "\n".join(res) if res else "No hay reinicios configurados."

        def tool_avisar_jugar(juego: str) -> str:
            """Envía un aviso al canal correspondiente del juego mencionando al rol para buscar partida, respetando roles y cooldowns."""
            obj = juego.lower().strip()
            juego_real = None
            datos_j = None
            for nombre_j, d_j in juegos_config.items():
                if obj in nombre_j.lower() or nombre_j.lower() in obj:
                    juego_real = nombre_j
                    datos_j = d_j
                    break
            if not juego_real:
                return f"Juego '{juego}' no válido. Juegos disponibles: {', '.join(juegos_config.keys())}."

            rol_id = datos_j["rol"]
            canal_id = datos_j["canal"]
            tiene_rol = any(r.id == rol_id for r in message.author.roles)
            if not tiene_rol:
                return f"Acción denegada: el usuario no tiene el rol de {juego_real}. Debe asignárselo en <#{canal_rangos_id}>."

            ultimo_u = cooldown_usuario.get(message.author.id, 0)
            if ahora_ts - ultimo_u < 90:
                rest = int(90 - (ahora_ts - ultimo_u))
                return f"Cooldown activo para el usuario: espera {rest} segundos antes de lanzar otro aviso."

            bloqueo_j = cooldown_juego.get(juego_real, 0)
            if ahora_ts < bloqueo_j:
                rest_m = int((bloqueo_j - ahora_ts) // 60) + 1
                return f"Límite alcanzado para {juego_real}: bloqueado durante {rest_m} minutos más."

            hist = [t for t in historial_avisos_juego.get(juego_real, []) if ahora_ts - t < 600]
            hist.append(ahora_ts)
            historial_avisos_juego[juego_real] = hist
            cooldown_usuario[message.author.id] = ahora_ts

            if len(hist) >= 2:
                cooldown_juego[juego_real] = ahora_ts + 600

            canal_dest = message.guild.get_channel(canal_id)
            if not canal_dest:
                return f"Error: canal de {juego_real} no encontrado."

            embed = discord.Embed(
                title=f"{datos_j['emoji']} ¡Se busca gente para {juego_real}!",
                description=f"{message.author.mention} está buscando gente para jugar. Entrad a la llamada.",
                color=datos_j.get("color", 0x5865F2),
                timestamp=datetime.datetime.now(datetime.timezone.utc)
            )
            embed.set_thumbnail(url=message.author.display_avatar.url)
            embed.set_footer(text="CHARLETA⭐")

            async def enviar_aviso():
                await canal_dest.send(content=f"<@&{rol_id}>", embed=embed)
                if len(hist) >= 2:
                    await canal_dest.send(
                        f"⏳ Se ha llegado al límite de anuncios de **{juego_real}**. Se podrá volver a avisar en **10 minutos**.",
                        delete_after=600
                    )

            bot.loop.create_task(enviar_aviso())
            return f"Aviso publicado correctamente en <#{canal_id}> para {juego_real}."

        def tool_resetear_cooldowns(juego: str = "todos") -> str:
            """Resetea los cooldowns de usuario y/o de un juego concreto. Solo administradores."""
            if not es_admin:
                return "Permiso denegado: se requiere rol de Administrador."
            obj = juego.lower().strip()
            if obj in ("", "todos", "all"):
                cooldown_usuario.clear()
                cooldown_juego.clear()
                historial_avisos_juego.clear()
                return "Todos los cooldowns de usuarios y juegos han sido reseteados."
            for nombre_j in juegos_config.keys():
                if obj in nombre_j.lower() or nombre_j.lower() in obj:
                    cooldown_juego.pop(nombre_j, None)
                    historial_avisos_juego.pop(nombre_j, None)
                    return f"Cooldown de {nombre_j} reseteado."
            return f"No se encontró el juego '{juego}'."

        herramientas = [
            tool_estado_servidor,
            tool_proximos_reinicios,
            tool_avisar_jugar,
            tool_resetear_cooldowns,
        ]

        async with message.channel.typing():
            try:
                def llamar_modelo():
                    return cliente_gemini.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=prompt_usuario,
                        config=types.GenerateContentConfig(
                            system_instruction=INSTRUCCIONES_IA,
                            tools=herramientas,
                            temperature=0.3,
                        )
                    )

                respuesta = await asyncio.to_thread(llamar_modelo)
                texto_final = (respuesta.text or "").strip()

                if not texto_final:
                    def llamar_con_busqueda():
                        return cliente_gemini.models.generate_content(
                            model="gemini-2.5-flash",
                            contents=prompt_usuario,
                            config=types.GenerateContentConfig(
                                system_instruction=INSTRUCCIONES_IA,
                                tools=[{"google_search": {}}],
                                temperature=0.3,
                            )
                        )
                    respuesta_web = await asyncio.to_thread(llamar_con_busqueda)
                    texto_final = (respuesta_web.text or "Orden procesada.").strip()

                if len(texto_final) > 1950:
                    texto_final = texto_final[:1947] + "..."

                await message.reply(texto_final, mention_author=False)

            except Exception as e:
                print(f"Error en IA Gemini: {e}")
                await message.reply(f"❌ Error al procesar la solicitud con la IA: `{e}`", delete_after=12)

    @bot.listen("on_message")
    async def listener_ia(message):
        if message.author.bot or not message.guild:
            return

        contenido = message.content.strip()
        if not contenido or contenido.startswith("!") or contenido.startswith("/"):
            return

        contenido_lower = contenido.lower()
        es_mencion = bot.user in message.mentions
        es_prefijo_charleta = contenido_lower == "charleta" or contenido_lower.startswith("charleta ") or contenido_lower.startswith("charleta,")

        if not (es_mencion or es_prefijo_charleta):
            return

        canal_ia_id = config_ia.get("canal_ia_id")
        if canal_ia_id:
            canal_ia = message.guild.get_channel(canal_ia_id)
            if canal_ia and message.channel.id != canal_ia_id:
                try:
                    await message.delete()
                except Exception:
                    pass
                await message.channel.send(
                    f"⚠️ {message.author.mention}, utiliza {canal_ia.mention} para interactuar con la IA.",
                    delete_after=6
                )
                return

        limpio = contenido
        if es_mencion:
            limpio = limpio.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if limpio.lower().startswith("charleta,"):
            limpio = limpio[9:].strip()
        elif limpio.lower().startswith("charleta"):
            limpio = limpio[8:].strip()

        if not limpio:
            await message.reply("Indica tu consulta u orden.", delete_after=6)
            return

        await ejecutar_orden_ia(message, limpio)
