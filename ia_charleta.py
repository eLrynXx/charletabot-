import os
import re
import time
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import discord
from discord.ext import commands
from google import genai
from google.genai import types

# ==========================================
# MÓDULO INDEPENDIENTE DE IA (ia_charleta.py)
# ==========================================
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
TZ_MADRID = ZoneInfo("Europe/Madrid")

CANAL_CHAT_IA_ID = 0

SMALL_CAPS_IA = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ ",
    "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ-"
)

def _letra_guapa(texto: str) -> str:
    return texto.translate(SMALL_CAPS_IA)

def _buscar_canal_ia(guild: discord.Guild):
    if CANAL_CHAT_IA_ID:
        ch = guild.get_channel(CANAL_CHAT_IA_ID)
        if ch:
            return ch
    for ch in guild.text_channels:
        if "ᴄʜᴀᴛ-ɪᴀ" in ch.name or "chat-ia" in ch.name.lower():
            return ch
    return None

def setup(bot: commands.Bot):
    if not GEMINI_API_KEY:
        print("⚠️ GEMINI_API_KEY no configurada en Render. Módulo IA en espera.")

    client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

    # ------------------------------------------
    # 1. COMANDO !canalesia crear / borrar
    # ------------------------------------------
    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx: commands.Context, accion: str = "crear"):
        global CANAL_CHAT_IA_ID
        try:
            await ctx.message.delete()
        except Exception:
            pass

        accion = accion.strip().lower()
        nombre_cat = "🤖 INTELIGENCIA ARTIFICIAL"
        nombre_guia = f"📖・{_letra_guapa('guia-ia')}"
        nombre_chat = f"🤖・{_letra_guapa('chat-ia')}"

        if accion == "crear":
            cat = discord.utils.get(ctx.guild.categories, name=nombre_cat)
            if not cat:
                cat = await ctx.guild.create_category(name=nombre_cat)

            overwrites_guia = {
                ctx.guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
                ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
            }
            overwrites_chat = {
                ctx.guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=True),
                ctx.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
            }

            existentes = {c.name: c for c in ctx.guild.text_channels}
            creados = []

            if nombre_guia not in existentes:
                c_guia = await ctx.guild.create_text_channel(name=nombre_guia, category=cat, overwrites=overwrites_guia)
                emb = discord.Embed(
                    title="🤖 Asistente IA de Charleta",
                    description=(
                        "Usa este canal dedicado para hacer consultas o dar órdenes directas sin llenar `#general`.\n\n"
                        "**¿Cómo activarla?**\n"
                        "• Escribe **`charleta ...`** al principio de tu mensaje o menciona a **`@CharletaBot`**.\n\n"
                        "**Ejemplos de consultas generales:**\n"
                        "• `charleta qué tiempo hace ahora mismo en Madrid`\n"
                        "• `charleta explícame cómo funciona el cambio de marchas en FiveM`\n\n"
                        "**Ejemplos de órdenes del servidor:**\n"
                        "• `charleta dame la ip de Origen LS`\n"
                        "• `charleta cómo va de gente Check point`\n"
                        "• `charleta cuándo reinicia Oryzon RP`\n"
                        "• `charleta avisa a los de Valorant para jugar`\n"
                        "• *(Admins)* `charleta resetea los cooldowns`"
                    ),
                    color=0x00A8FF
                )
                await c_guia.send(embed=emb)
                creados.append(c_guia.mention)

            if nombre_chat not in existentes:
                c_chat = await ctx.guild.create_text_channel(name=nombre_chat, category=cat, overwrites=overwrites_chat)
                CANAL_CHAT_IA_ID = c_chat.id
                creados.append(c_chat.mention)
            else:
                CANAL_CHAT_IA_ID = existentes[nombre_chat].id

            txt = f"✅ Canales de IA creados y bloqueados solo en su categoría: {', '.join(creados)}" if creados else f"ℹ️ Los canales de IA ya existían. Uso restringido a <#{CANAL_CHAT_IA_ID}>."
            aviso = await ctx.send(txt)
            await asyncio.sleep(6)
            try:
                await aviso.delete()
            except Exception:
                pass

        elif accion == "borrar":
            cat = discord.utils.get(ctx.guild.categories, name=nombre_cat)
            borrados = 0
            for ch in list(ctx.guild.text_channels):
                if ch.name in (nombre_guia, nombre_chat):
                    try:
                        await ch.delete()
                        borrados += 1
                    except Exception:
                        pass
            if cat and len(cat.channels) == 0:
                try:
                    await cat.delete()
                except Exception:
                    pass
            CANAL_CHAT_IA_ID = 0
            aviso = await ctx.send(f"🗑️ Categoría y canales de IA eliminados ({borrados} canales).")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass

    # ------------------------------------------
    # 2. EJECUTOR DE ACCIONES REALES DEL BOT
    # ------------------------------------------
    async def _ejecutar_orden_servidor(message: discord.Message, orden: dict) -> str:
        import bot as main_bot

        accion = orden.get("accion", "")
        param = orden.get("param", "").strip()

        if accion == "ip_servidor":
            clave = next((k for k in main_bot.SERVIDORES_FIVEM if param.lower() in k.lower()), None)
            if not clave:
                return f"❌ No encuentro ningún servidor destacado llamado `{param}`. Disponibles: {', '.join(main_bot.SERVIDORES_FIVEM.keys())}."
            datos = main_bot.SERVIDORES_FIVEM[clave]
            info = await main_bot.consultar_servidor_fivem(datos["codigo"], datos["connect"])
            estado = f"🟢 ONLINE ({info['jugadores']}/{info['max']})" if info["online"] else ("🟡 API bloqueada" if info.get("bloqueado_cf") else "🔴 OFFLINE")
            cola = main_bot.calcular_tiempo_cola_aprox(info)
            emb = discord.Embed(
                title=f"🚓 {clave}",
                description=f"**Comando F8:**\n```{datos['connect']}```\n**Estado:** {estado}\n**Cola:** {cola}",
                color=datos.get("color", 0x00A8FF)
            )
            if datos.get("logo"):
                emb.set_thumbnail(url=datos["logo"])
            view = discord.ui.View()
            view.add_item(discord.ui.Button(label="🎮 Conectar directo a FiveM", style=discord.ButtonStyle.success, url=f"https://cfx.re/join/{datos['codigo']}"))
            await message.channel.send(embed=emb, view=view)
            return ""

        if accion == "reinicios":
            ahora_dt = datetime.now(TZ_MADRID)
            lineas = []
            for nombre_sv, datos in main_bot.SERVIDORES_FIVEM.items():
                if param and param.lower() not in nombre_sv.lower():
                    continue
                horas = datos.get("reinicios", [])
                if not horas:
                    continue
                mejor_diff = None
                mejor_h = None
                for h_str in horas:
                    hh, mm = map(int, h_str.split(":"))
                    cand = ahora_dt.replace(hour=hh, minute=mm, second=0, microsecond=0)
                    if cand <= ahora_dt:
                        cand += timedelta(days=1)
                    diff = cand - ahora_dt
                    if mejor_diff is None or diff < mejor_diff:
                        mejor_diff = diff
                        mejor_h = h_str
                mins_tot = int(mejor_diff.total_seconds() // 60)
                h_r, m_r = divmod(mins_tot, 60)
                lineas.append(f"• **{nombre_sv}**: próximo a las **{mejor_h}** (faltan **{h_r}h {m_r}m**)")
            return "\n".join(lineas) if lineas else "No hay horarios de reinicio configurados para ese servidor."

        if accion == "avisar_juego":
            clave = next((j for j in main_bot.JUEGOS if param.lower() in j.lower()), None)
            if not clave:
                return f"❌ Juego no reconocido (`{param}`). Disponibles: {', '.join(main_bot.JUEGOS.keys())}."
            info = main_bot.JUEGOS[clave]
            ahora = time.time()

            rol = message.guild.get_role(info["rol"])
            if rol not in message.author.roles:
                return f"❌ No tienes el rol de **{clave}**. Póntelo primero en <#{main_bot.CANAL_RANGOS_ID}>."

            fin_bloq = main_bot.bloqueo_juego_hasta.get(clave, 0)
            if ahora < fin_bloq:
                m_r, s_r = divmod(int(fin_bloq - ahora), 60)
                return f"⏳ El aviso de **{clave}** está en cooldown. Faltan **{m_r}m {s_r}s**."

            ult_u = main_bot.cooldown_usuario.get(message.author.id, 0)
            if ahora - ult_u < 90:
                m_r, s_r = divmod(int(90 - (ahora - ult_u)), 60)
                return f"⏳ Espera **{m_r}m {s_r}s** antes de volver a lanzar otro aviso."

            canal_dest = message.guild.get_channel(info["canal"])
            if not canal_dest:
                return "❌ No encuentro el canal de ese juego."

            emb = discord.Embed(
                title=f"{info['emoji']} ¡Se busca gente para {clave}!",
                description=f"**{message.author.display_name}** está montando partida ahora mismo.\n¿Quién se apunta a echar unas?",
                color=info["color"],
                timestamp=datetime.now(TZ_MADRID)
            )
            emb.set_author(name=message.author.display_name, icon_url=message.author.display_avatar.url)
            emb.set_footer(text="CharletaBot • Entra a voz o responde por aquí")
            await canal_dest.send(content=f"<@&{info['rol']}>", embed=emb)

            main_bot.cooldown_usuario[message.author.id] = ahora
            lista_ts = [t for t in main_bot.historial_avisos_juego.get(clave, []) if ahora - t < 600]
            lista_ts.append(ahora)
            main_bot.historial_avisos_juego[clave] = lista_ts
            if len(lista_ts) >= 2:
                main_bot.bloqueo_juego_hasta[clave] = ahora + 600
                main_bot.historial_avisos_juego[clave] = []
                av = await canal_dest.send(f"⏸️ Ya se han mandado 2 avisos seguidos para **{clave}**. El aviso descansa **10 minutos**.")
                asyncio.create_task(main_bot.borrar_tras_tiempo(av, 600))

            return f"✅ Aviso enviado en {canal_dest.mention} para **{clave}**."

        if accion == "reset_cd":
            if not message.author.guild_permissions.administrator:
                return "❌ Solo los administradores pueden resetear cooldowns."
            if not param or param.lower() == "todos":
                main_bot.cooldown_usuario.clear()
                main_bot.historial_avisos_juego.clear()
                main_bot.bloqueo_juego_hasta.clear()
                return "✅ Todos los cooldowns han sido reseteados."
            clave = next((j for j in main_bot.JUEGOS if param.lower() in j.lower()), None)
            if clave:
                main_bot.historial_avisos_juego.pop(clave, None)
                main_bot.bloqueo_juego_hasta.pop(clave, None)
                return f"✅ Cooldown reseteado para **{clave}**."
            return f"❌ No existe el juego `{param}`."

        return ""

    # ------------------------------------------
    # 3. LISTENER DE MENSAJES PARA LA IA
    # ------------------------------------------
    @bot.listen("on_message")
    async def listener_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        txt = message.content.strip()
        mencion_bot = bot.user in message.mentions
        es_prefijo_charleta = txt.lower().startswith("charleta ") or txt.lower() == "charleta"

        if not (mencion_bot or es_prefijo_charleta):
            return

        canal_ia = _buscar_canal_ia(message.guild)
        if canal_ia and message.channel.id != canal_ia.id:
            try:
                await message.delete()
            except Exception:
                pass
            aviso = await message.channel.send(f"❌ Usa {canal_ia.mention} para hablar con la IA.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        if not client:
            return await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")

        prompt_limpio = re.sub(rf"<@!?{bot.user.id}>", "", txt).strip()
        if prompt_limpio.lower().startswith("charleta"):
            prompt_limpio = prompt_limpio[8:].strip(" ,:.-")

        if not prompt_limpio:
            return

        instrucciones_sistema = (
            "Eres el asistente de IA del servidor de Discord CHARLETA. "
            "REGLAS ESTRICTAS DE RESPUESTA: "
            "1. Sé directo, seco, preciso y conciso. Prohibido el colegueo, bromas innecesarias o introducciones largas. "
            "2. Responde a cualquier pregunta general usando tu conocimiento o búsqueda en Google (clima, noticias, dudas, datos, etc.). "
            "3. Si el usuario pide ejecutar una ACCIÓN DEL SERVIDOR, responde ÚNICAMENTE con una línea exacta en formato: "
            "[ORDEN:nombre_accion|parametro] sin añadir ningún texto extra. "
            "Acciones disponibles: "
            "- ip_servidor|NOMBRE (cuando pida IP, estado, jugadores, cola o conectar a Oryzon RP, Check point, Origen LS o cualquier servidor FiveM) "
            "- reinicios|NOMBRE_O_VACIO (cuando pregunte cuándo reinicia algún servidor o los próximos reinicios) "
            "- avisar_juego|JUEGO (cuando pida avisar/llamar gente para jugar a FiveM, Fortnite, REPO, Minecraft, Valorant, Phasmofobia, Dead By Daylight, LoL o Among Us) "
            "- reset_cd|JUEGO_O_TODOS (cuando un admin pida resetear o quitar cooldowns)."
        )

        async with message.channel.typing():
            try:
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model="gemini-2.5-flash",
                    contents=prompt_limpio,
                    config=types.GenerateContentConfig(
                        system_instruction=instrucciones_sistema,
                        tools=[{"google_search": {}}],
                        temperature=0.2
                    )
                )
                salida = (resp.text or "").strip()

                match_orden = re.search(r"\[ORDEN:([a-z_]+)\|([^\]]*)\]", salida)
                if match_orden:
                    orden = {"accion": match_orden.group(1), "param": match_orden.group(2)}
                    resultado_orden = await _ejecutar_orden_servidor(message, orden)
                    if resultado_orden:
                        await message.reply(resultado_orden, mention_author=False)
                else:
                    if len(salida) > 1950:
                        salida = salida[:1950] + "..."
                    await message.reply(salida or "Sin respuesta.", mention_author=False)

            except Exception as e:
                print(f"Error en módulo IA: {e}")
                await message.reply(f"⚠️ Error al consultar la IA: `{e}`", mention_author=False)

    print("✅ Módulo independiente ia_charleta cargado correctamente.")
