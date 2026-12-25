import os
import re
import asyncio
import datetime
from zoneinfo import ZoneInfo
import aiohttp
import discord
from discord.ext import commands
from google import genai
from google.genai import types

# =====================================================================
# MODULO INDEPENDIENTE DE INTELIGENCIA ARTIFICIAL - CHARLETABOT
# Archivo: ia_charleta.py
# =====================================================================

CANAL_RANGOS_ID = 1476985011650691172
APROBADORES_IA_IDS = {1476943581276147743, 933767465580777513}

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖・ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖・ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES_IA = "📩・ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

COLOR_IA = 0x5865F2
COLOR_OK = 0x57F287
COLOR_ERR = 0xED4245
COLOR_WARN = 0xFEE75C

solicitudes_pendientes = set()


def _obtener_cliente_gemini():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def _es_admin_o_aprobador(member: discord.Member) -> bool:
    if member.id in APROBADORES_IA_IDS:
        return True
    return member.guild_permissions.administrator


def _buscar_categoria_ia(guild: discord.Guild):
    for cat in guild.categories:
        if "INTELIGENCIA ARTIFICIAL" in cat.name.upper():
            return cat
    return None


def _buscar_canal_chat_ia(guild: discord.Guild):
    cat = _buscar_categoria_ia(guild)
    if cat:
        for ch in cat.text_channels:
            if "ᴄʜᴀᴛ-ɪᴀ" in ch.name.lower() or "chat-ia" in ch.name.lower():
                return ch
    for ch in guild.text_channels:
        if "ᴄʜᴀᴛ-ɪᴀ" in ch.name.lower() or "chat-ia" in ch.name.lower():
            return ch
    return None


def _buscar_canal_solicitudes_ia(guild: discord.Guild):
    cat = _buscar_categoria_ia(guild)
    if cat:
        for ch in cat.text_channels:
            if "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name.lower() or "solicitudes-ia" in ch.name.lower():
                return ch
    for ch in guild.text_channels:
        if "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name.lower() or "solicitudes-ia" in ch.name.lower():
            return ch
    return None


def _obtener_o_crear_rol_ia_sync(guild: discord.Guild):
    for rol in guild.roles:
        if rol.name == NOMBRE_ROL_IA or "IA" == rol.name.strip():
            return rol
    return None


class VistaDecisionIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_user_id(self, interaction: discord.Interaction):
        if not interaction.message or not interaction.message.embeds:
            return None
        embed = interaction.message.embeds[0]
        if embed.footer and embed.footer.text:
            m = re.search(r"ID:\s*(\d+)", embed.footer.text)
            if m:
                return int(m.group(1))
        return None

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅", custom_id="ia_sol_aceptar")
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in APROBADORES_IA_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("⛔ No tienes permiso para aprobar solicitudes de IA.", ephemeral=True)
            return

        uid = self._extraer_user_id(interaction)
        if not uid or not interaction.guild:
            await interaction.response.send_message("⚠️ No se pudo identificar al usuario de la solicitud.", ephemeral=True)
            return

        solicitudes_pendientes.discard(uid)
        miembro = interaction.guild.get_member(uid)
        if not miembro:
            try:
                miembro = await interaction.guild.fetch_member(uid)
            except Exception:
                miembro = None

        rol_ia = _obtener_o_crear_rol_ia_sync(interaction.guild)
        if not rol_ia:
            rol_ia = await interaction.guild.create_role(name=NOMBRE_ROL_IA, colour=discord.Colour(COLOR_IA))

        if miembro:
            try:
                await miembro.add_roles(rol_ia, reason=f"Acceso IA aprobado por {interaction.user}")
            except Exception:
                pass
            try:
                await miembro.send(f"✅ Tu solicitud para acceder a **{NOMBRE_ROL_IA}** en **{interaction.guild.name}** ha sido aprobada.")
            except Exception:
                pass

        embed = interaction.message.embeds[0]
        embed.color = COLOR_OK
        embed.add_field(name="Estado", value=f"✅ **Aprobado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌", custom_id="ia_sol_rechazar")
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in APROBADORES_IA_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("⛔ No tienes permiso para rechazar solicitudes de IA.", ephemeral=True)
            return

        uid = self._extraer_user_id(interaction)
        if uid:
            solicitudes_pendientes.discard(uid)

        embed = interaction.message.embeds[0]
        embed.color = COLOR_ERR
        embed.add_field(name="Estado", value=f"❌ **Rechazado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=embed, view=self)


class VistaSolicitarRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Solicitar / Quitar acceso IA", style=discord.ButtonStyle.primary, emoji="🤖", custom_id="ia_pedir_rol_btn")
    async def btn_solicitar_ia(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        rol_ia = _obtener_o_crear_rol_ia_sync(guild)
        if rol_ia and rol_ia in member.roles:
            try:
                await member.remove_roles(rol_ia, reason="Usuario se quitó el rol de IA")
                await interaction.response.send_message(f"🗑️ Se te ha quitado el rol **{NOMBRE_ROL_IA}**.", ephemeral=True)
            except Exception:
                await interaction.response.send_message("⚠️ No pude quitarte el rol. Revisa la jerarquía de roles.", ephemeral=True)
            return

        if member.id in solicitudes_pendientes:
            await interaction.response.send_message("⏳ Ya tienes una solicitud pendiente de revisión.", ephemeral=True)
            return

        canal_sol = _buscar_canal_solicitudes_ia(guild)
        if not canal_sol:
            await interaction.response.send_message("⚠️ El canal de solicitudes de IA no está configurado aún.", ephemeral=True)
            return

        solicitudes_pendientes.add(member.id)

        embed_sol = discord.Embed(
            title="📩 Nueva solicitud de acceso a IA",
            description=f"El usuario {member.mention} (`{member.name}`) solicita acceso al rol **{NOMBRE_ROL_IA}**.",
            color=COLOR_WARN,
            timestamp=datetime.datetime.now(datetime.timezone.utc)
        )
        if member.display_avatar:
            embed_sol.set_thumbnail(url=member.display_avatar.url)
        embed_sol.set_footer(text=f"CHARLETA⭐ • ID: {member.id}")

        await canal_sol.send(embed=embed_sol, view=VistaDecisionIA())
        await interaction.response.send_message("📩 **Solicitud enviada.** Te avisaremos cuando sea revisada.", ephemeral=True)


def registrar_ia(bot: commands.Bot, **kwargs):
    servidores_fivem = kwargs.get("servidores_fivem", {})
    juegos_info = kwargs.get("juegos", {})
    cd_usuario = kwargs.get("cd_usuario", {})
    cd_juegos = kwargs.get("cd_juegos", {})

    bot.add_view(VistaSolicitarRolIA())
    bot.add_view(VistaDecisionIA())

    # -----------------------------------------------------------------
    # 1. COMANDO !canalesia crear / borrar
    # -----------------------------------------------------------------
    @bot.command(name="canalesia")
    async def cmd_canalesia(ctx: commands.Context, accion: str = ""):
        if not _es_admin_o_aprobador(ctx.author):
            return
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild
        if not guild:
            return

        accion = accion.strip().lower()
        if accion == "borrar":
            cat = _buscar_categoria_ia(guild)
            if not cat:
                aviso = await ctx.send("⚠️ No existe ninguna categoría de Inteligencia Artificial.")
                await asyncio.sleep(5)
                try:
                    await aviso.delete()
                except Exception:
                    pass
                return
            for ch in list(cat.channels):
                try:
                    await ch.delete()
                except Exception:
                    pass
            try:
                await cat.delete()
            except Exception:
                pass
            aviso = await ctx.send("🗑️ Categoría y canales de IA eliminados.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        if accion != "crear":
            aviso = await ctx.send("Uso: `!canalesia crear` o `!canalesia borrar`")
            await asyncio.sleep(6)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        cat = _buscar_categoria_ia(guild)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        canal_guia = None
        canal_chat = None
        for ch in cat.text_channels:
            if "ɢᴜɪᴀ-ɪᴀ" in ch.name.lower() or "guia-ia" in ch.name.lower():
                canal_guia = ch
            elif "ᴄʜᴀᴛ-ɪᴀ" in ch.name.lower() or "chat-ia" in ch.name.lower():
                canal_chat = ch

        overwrites_guia = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)
        }
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)

        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)

        await canal_guia.purge(limit=10)
        embed_guia = discord.Embed(
            title="🤖 GUÍA DE CHARLETA IA",
            description=(
                f"Usa exclusivamente {canal_chat.mention} para interactuar con la IA del servidor.\n\n"
                "**📌 Cómo activarla:**\n"
                "• Escribe `charleta` seguido de tu pregunta u orden.\n"
                f"• O menciona directamente a {bot.user.mention}.\n\n"
                "**🌐 Consultas generales (con búsqueda web en vivo):**\n"
                "• *\"Charleta qué temperatura hace ahora en Madrid\"*\n"
                "• *\"Charleta resúmeme las notas del último parche de Valorant\"*\n\n"
                "**⚙️ Órdenes directas del servidor:**\n"
                "• *\"Charleta dame la ip de Origen LS\"*\n"
                "• *\"Charleta cuánto falta para el reinicio de Check point\"*\n"
                "• *\"Charleta avisa a los de Valorant que buscamos gente\"*\n"
                "• *\"Charleta resetea los cooldowns\"* *(Solo Admins)*"
            ),
            color=COLOR_IA
        )
        embed_guia.set_footer(text="CHARLETA⭐ • Inteligencia Artificial")
        await canal_guia.send(embed=embed_guia)

        aviso = await ctx.send(f"✅ Categoría de IA creada: {canal_guia.mention} y {canal_chat.mention}")
        await asyncio.sleep(6)
        try:
            await aviso.delete()
        except Exception:
            pass

    # -----------------------------------------------------------------
    # 2. COMANDO !rolia (Rol IA + Permisos privados + Canal solicitudes + Botón en #rangos)
    # -----------------------------------------------------------------
    @bot.command(name="rolia")
    async def cmd_rolia(ctx: commands.Context):
        if not _es_admin_o_aprobador(ctx.author):
            return
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild
        if not guild:
            return

        rol_ia = _obtener_o_crear_rol_ia_sync(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, colour=discord.Colour(COLOR_IA))

        cat = _buscar_categoria_ia(guild)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, embed_links=True)
        }
        for uid in APROBADORES_IA_IDS:
            m = guild.get_member(uid)
            if not m:
                try:
                    m = await guild.fetch_member(uid)
                except Exception:
                    m = None
            if m:
                overwrites_cat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        await cat.edit(overwrites=overwrites_cat)

        canal_guia = None
        canal_chat = _buscar_canal_chat_ia(guild)
        for ch in cat.text_channels:
            if "ɢᴜɪᴀ-ɪᴀ" in ch.name.lower() or "guia-ia" in ch.name.lower():
                canal_guia = ch
                break

        overwrites_guia = dict(overwrites_cat)
        overwrites_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
        else:
            await canal_guia.edit(overwrites=overwrites_guia)

        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat, overwrites=overwrites_cat)
        else:
            await canal_chat.edit(overwrites=overwrites_cat)

        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, embed_links=True)
        }
        for uid in APROBADORES_IA_IDS:
            m = guild.get_member(uid)
            if not m:
                try:
                    m = await guild.fetch_member(uid)
                except Exception:
                    m = None
            if m:
                overwrites_sol[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = _buscar_canal_solicitudes_ia(guild)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(NOMBRE_CANAL_SOLICITUDES_IA, category=cat, overwrites=overwrites_sol)
        else:
            await canal_sol.edit(overwrites=overwrites_sol)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos:
            embed_rango = discord.Embed(
                title="🤖 ACCESO A INTELIGENCIA ARTIFICIAL",
                description=(
                    f"Pulsa el botón de abajo para solicitar el rol **{NOMBRE_ROL_IA}** y desbloquear la categoría de IA.\n"
                    "*(Tu solicitud será revisada por administración; si ya tienes el rol, puedes pulsarlo para quitártelo).*"
                ),
                color=COLOR_IA
            )
            embed_rango.set_footer(text="CHARLETA⭐ • Acceso bajo aprobación")
            await canal_rangos.send(embed=embed_rango, view=VistaSolicitarRolIA())

        aviso = await ctx.send(
            f"✅ Configuración de IA lista:\n"
            f"• Rol: {rol_ia.mention}\n"
            f"• Solicitudes privadas: {canal_sol.mention}\n"
            f"• Botón publicado en <#{CANAL_RANGOS_ID}>"
        )
        await asyncio.sleep(7)
        try:
            await aviso.delete()
        except Exception:
            pass

    # -----------------------------------------------------------------
    # 3. HERRAMIENTAS DE EJECUCION DIRECTA PARA GEMINI
    # -----------------------------------------------------------------
    async def _ejecutar_orden_servidor(canal: discord.TextChannel, autor: discord.Member, prompt: str):
        p = prompt.lower()

        if any(w in p for w in ["resetea", "resetear", "borra", "quita"]) and ("cooldown" in p or "cd" in p):
            if not _es_admin_o_aprobador(autor):
                return "⛔ Permiso denegado: solo administradores."
            cd_usuario.clear()
            cd_juegos.clear()
            return "✅ Cooldowns de usuario y juegos reseteados."

        if "reinicio" in p or "reinicia" in p:
            if not servidores_fivem:
                return "No hay servidores configurados."
            tz = ZoneInfo("Europe/Madrid")
            ahora = datetime.datetime.now(tz)
            lineas = []
            for nombre, datos in servidores_fivem.items():
                horas = datos.get("reinicios", [])
                if not horas:
                    continue
                deltas = []
                for h_str in horas:
                    hh, mm = map(int, h_str.split(":"))
                    objetivo = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
                    if objetivo <= ahora:
                        objetivo += datetime.timedelta(days=1)
                    deltas.append((objetivo - ahora, h_str))
                deltas.sort(key=lambda x: x[0])
                diff, prox_h = deltas[0]
                mins_tot = int(diff.total_seconds() // 60)
                lineas.append(f"• **{nombre}**: próximo a las `{prox_h}` (en **{mins_tot // 60}h {mins_tot % 60}m**)")
            return "\n".join(lineas) if lineas else "No hay horarios de reinicio configurados."

        if any(w in p for w in ["ip", "connect", "estado", "jugadores", "gente", "cola"]):
            for nombre, datos in servidores_fivem.items():
                if nombre.lower() in p or any(tok in p for tok in nombre.lower().split() if len(tok) > 3):
                    codigo = datos.get("codigo", "")
                    connect_cmd = datos.get("connect", f"connect {codigo}")
                    url_api = f"https://servers-frontend.fivem.net/api/servers/single/{codigo}"
                    headers = {"User-Agent": "Mozilla/5.0"}
                    estado_txt = "🔴 OFFLINE"
                    jugadores_txt = "0 / 0"
                    try:
                        async with aiohttp.ClientSession() as session:
                            async with session.get(url_api, headers=headers, timeout=6) as resp:
                                if resp.status == 200:
                                    js = await resp.json()
                                    data = js.get("Data", {})
                                    clients = data.get("clients", 0)
                                    sv_max = data.get("sv_maxclients", 0)
                                    estado_txt = "🟢 ONLINE"
                                    jugadores_txt = f"{clients} / {sv_max}"
                                elif resp.status in (403, 429):
                                    estado_txt = "🟡 PROTEGIDO"
                                    jugadores_txt = "Oculto por escudo"
                    except Exception:
                        pass
                    return (
                        f"**{nombre}** — {estado_txt}\n"
                        f"• Jugadores: `{jugadores_txt}`\n"
                        f"• F8: `{connect_cmd}`\n"
                        f"• Directo: https://cfx.re/join/{codigo}"
                    )

        if any(w in p for w in ["avisa", "avisar", "busca", "buscar", "jugar"]):
            for juego, info in juegos_info.items():
                if juego.lower() in p or (juego == "Dead By Daylight" and "dbd" in p) or (juego == "Valorant" and "valo" in p):
                    rol_id = info["rol_id"]
                    canal_dest_id = info["canal_id"]
                    emoji = info.get("emoji", "🎮")
                    rol = canal.guild.get_role(rol_id)
                    if not rol or rol not in autor.roles:
                        return f"⛔ No tienes el rol **{juego}**. Póntelo en <#{CANAL_RANGOS_ID}>."

                    ahora_ts = datetime.datetime.now().timestamp()
                    ult_u = cd_usuario.get(autor.id, 0)
                    if ahora_ts - ult_u < 90:
                        rest = int(90 - (ahora_ts - ult_u))
                        return f"⏳ Espera **{rest}s** antes de volver a avisar."

                    hist = [t for t in cd_juegos.get(juego, []) if ahora_ts - t < 600]
                    if len(hist) >= 2:
                        rest_m = int((600 - (ahora_ts - hist[0])) // 60) + 1
                        return f"⏳ Límite de avisos alcanzado para **{juego}**. Disponible en **{rest_m} min**."

                    hist.append(ahora_ts)
                    cd_juegos[juego] = hist
                    cd_usuario[autor.id] = ahora_ts

                    canal_dest = canal.guild.get_channel(canal_dest_id)
                    if canal_dest:
                        embed = discord.Embed(
                            title=f"{emoji} ¡Se busca gente para {juego}!",
                            description=f"{autor.mention} está buscando gente para jugar.",
                            color=info.get("color", COLOR_IA),
                            timestamp=datetime.datetime.now(datetime.timezone.utc)
                        )
                        if autor.display_avatar:
                            embed.set_thumbnail(url=autor.display_avatar.url)
                        embed.set_footer(text="CHARLETA⭐")
                        await canal_dest.send(content=f"<@&{rol_id}>", embed=embed)
                        return f"✅ Aviso de **{juego}** enviado en {canal_dest.mention}."
        return None

    # -----------------------------------------------------------------
    # 4. LISTENER DE MENSAJES PARA LA IA (Restringido a chat-ia)
    # -----------------------------------------------------------------
    @bot.listen("on_message")
    async def listener_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = message.content.strip()
        if not contenido or contenido.startswith("!") or contenido.startswith("/"):
            return

        mencionado = bot.user in message.mentions
        prefijo_charleta = contenido.lower().startswith("charleta")
        canal_chat = _buscar_canal_chat_ia(message.guild)

        en_canal_ia = canal_chat is not None and message.channel.id == canal_chat.id

        if not (en_canal_ia or mencionado or prefijo_charleta):
            return

        if canal_chat and not en_canal_ia:
            try:
                await message.delete()
            except Exception:
                pass
            aviso = await message.channel.send(f"🤖 Usa {canal_chat.mention} para hablar con la IA.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        prompt = contenido
        if mencionado:
            prompt = prompt.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if prompt.lower().startswith("charleta"):
            prompt = prompt[8:].lstrip(" ,:.-").strip()

        if not prompt:
            return

        async with message.channel.typing():
            res_orden = await _ejecutar_orden_servidor(message.channel, message.author, prompt)
            if res_orden:
                await message.reply(res_orden, mention_author=False)
                return

            client = _obtener_cliente_gemini()
            if not client:
                await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.", mention_author=False)
                return

            try:
                config = types.GenerateContentConfig(
                    system_instruction=(
                        "Eres CharletaIA, un asistente directo, preciso y neutral en español. "
                        "Responde de forma clara, concisa y sin colegueo ni rodeos innecesarios. "
                        "Usa búsqueda web cuando necesites datos actuales."
                    ),
                    tools=[{"google_search": {}}],
                    temperature=0.4,
                    max_output_tokens=900
                )
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config=config
                )
                texto = (resp.text or "").strip()
                if not texto:
                    texto = "No se obtuvo respuesta."
                if len(texto) > 1950:
                    texto = texto[:1947] + "..."
                await message.reply(texto, mention_author=False)
            except Exception as e:
                await message.reply(f"⚠️ Error al consultar la IA: `{type(e).__name__}`", mention_author=False)
