import os
import re
import json
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
import discord
from discord.ext import commands
from google import genai
from google.genai import types

# =====================================================================
# MODULO INDEPENDIENTE DE INTELIGENCIA ARTIFICIAL - CHARLETABOT
# =====================================================================

TZ_MADRID = ZoneInfo("Europe/Madrid")
COLOR_IA = 0x5865F2
COLOR_OK = 0x57F287
COLOR_ERR = 0xED4245
COLOR_WARN = 0xFEE75C

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖・ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖・ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES = "📩・ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

CANAL_RANGOS_ID = 1476985011650691172
ADMINS_SOLICITUDES_IDS = {1476943581276147743, 933767465580777513}

MODELO_IA = "gemini-3.5-flash-lite"


def _obtener_cliente_gemini():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def _buscar_canal_por_nombre(guild: discord.Guild, nombre: str):
    for ch in guild.channels:
        if ch.name == nombre:
            return ch
    return None


def _buscar_rol_ia(guild: discord.Guild):
    for r in guild.roles:
        if r.name == NOMBRE_ROL_IA:
            return r
    return None


# =====================================================================
# VISTAS PERMANENTES (BOTON EN RANGOS + APROBAR / RECHAZAR SOLICITUD)
# =====================================================================

class VistaAprobarIA(discord.ui.View):
    def __init__(self, solicitante_id: int = 0):
        super().__init__(timeout=None)
        self.solicitante_id = solicitante_id

    def _extraer_id_solicitante(self, interaction: discord.Interaction) -> int:
        if self.solicitante_id:
            return self.solicitante_id
        if interaction.message and interaction.message.embeds:
            emb = interaction.message.embeds[0]
            if emb.footer and emb.footer.text:
                m = re.search(r"ID:\s*(\d+)", emb.footer.text)
                if m:
                    return int(m.group(1))
        return 0

    @discord.ui.button(
        label="Aceptar",
        emoji="✅",
        style=discord.ButtonStyle.success,
        custom_id="charleta_ia_aprobar_btn",
    )
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ No tienes permiso para gestionar esta solicitud.", ephemeral=True)
            return

        guild = interaction.guild
        uid = self._extraer_id_solicitante(interaction)
        miembro = guild.get_member(uid)
        if miembro is None and uid:
            try:
                miembro = await guild.fetch_member(uid)
            except Exception:
                miembro = None

        rol_ia = _buscar_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(
                name=NOMBRE_ROL_IA,
                colour=discord.Colour.blurple(),
                reason="Rol acceso IA CharletaBot",
            )

        if miembro:
            try:
                await miembro.add_roles(rol_ia, reason=f"Aprobado por {interaction.user}")
            except Exception as e:
                await interaction.response.send_message(f"⚠️ No pude asignar el rol: `{e}`", ephemeral=True)
                return

        emb = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud de Acceso IA")
        emb.color = COLOR_OK
        emb.add_field(
            name="Estado",
            value=f"✅ **Aprobado por** {interaction.user.mention}",
            inline=False,
        )

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=emb, view=self)

        if miembro:
            try:
                await miembro.send(
                    f"✅ Tu solicitud para acceder a **Charleta IA** en **{guild.name}** ha sido aprobada por **{interaction.user.display_name}**."
                )
            except Exception:
                pass

    @discord.ui.button(
        label="Rechazar",
        emoji="❌",
        style=discord.ButtonStyle.danger,
        custom_id="charleta_ia_rechazar_btn",
    )
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ No tienes permiso para gestionar esta solicitud.", ephemeral=True)
            return

        uid = self._extraer_id_solicitante(interaction)
        miembro = interaction.guild.get_member(uid) if uid else None

        emb = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud de Acceso IA")
        emb.color = COLOR_ERR
        emb.add_field(
            name="Estado",
            value=f"❌ **Rechazado por** {interaction.user.mention}",
            inline=False,
        )

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=emb, view=self)

        if miembro:
            try:
                await miembro.send(
                    f"❌ Tu solicitud para acceder a **Charleta IA** en **{interaction.guild.name}** ha sido rechazada por **{interaction.user.display_name}**."
                )
            except Exception:
                pass


class VistaSolicitarRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Solicitar / Quitar acceso IA",
        emoji="🤖",
        style=discord.ButtonStyle.primary,
        custom_id="charleta_ia_solicitar_rol_btn",
    )
    async def btn_solicitar(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        member = interaction.user
        rol_ia = _buscar_rol_ia(guild)

        if rol_ia and rol_ia in member.roles:
            try:
                await member.remove_roles(rol_ia, reason="Usuario se quito rol IA")
                await interaction.response.send_message(
                    "🗑️ Se te ha quitado el rol **🤖 IA**. Pulsa de nuevo si quieres volver a solicitarlo.",
                    ephemeral=True,
                )
            except Exception as e:
                await interaction.response.send_message(f"⚠️ Error al quitar el rol: `{e}`", ephemeral=True)
            return

        canal_sol = _buscar_canal_por_nombre(guild, NOMBRE_CANAL_SOLICITUDES)
        if not canal_sol:
            await interaction.response.send_message(
                "⚠️ El canal de solicitudes no está configurado. Avisa a un administrador para que ejecute `!rolia`.",
                ephemeral=True,
            )
            return

        # Evitar solicitudes duplicadas pendientes del mismo usuario
        try:
            async for msg in canal_sol.history(limit=30):
                if msg.author == guild.me and msg.embeds:
                    emb_old = msg.embeds[0]
                    tiene_pendiente = not any(f.name == "Estado" for f in emb_old.fields)
                    if tiene_pendiente and emb_old.footer and f"ID: {member.id}" in (emb_old.footer.text or ""):
                        await interaction.response.send_message(
                            "⏳ Ya tienes una solicitud pendiente de revisión.",
                            ephemeral=True,
                        )
                        return
        except Exception:
            pass

        if member.joined_at:
            desc_sol = (
                f"**Usuario:** {member.mention} (`{member.name}`)\n"
                f"**Cuenta creada:** <t:{int(member.created_at.timestamp())}:R>\n"
                f"**En el servidor desde:** <t:{int(member.joined_at.timestamp())}:R>"
            )
        else:
            desc_sol = f"**Usuario:** {member.mention} (`{member.name}`)"

        emb_sol = discord.Embed(
            title="📩 Solicitud de Acceso a IA",
            description=desc_sol,
            color=COLOR_WARN,
            timestamp=datetime.now(TZ_MADRID),
        )
        if member.display_avatar:
            emb_sol.set_thumbnail(url=member.display_avatar.url)
        emb_sol.set_footer(text=f"ID: {member.id}")

        await canal_sol.send(embed=emb_sol, view=VistaAprobarIA(solicitante_id=member.id))
        await interaction.response.send_message(
            "📩 **Solicitud enviada.** Te avisaremos cuando sea aprobada o rechazada.",
            ephemeral=True,
        )


# =====================================================================
# REGISTRO PRINCIPAL DEL MODULO IA
# =====================================================================

def registrar_ia(bot: commands.Bot, **kwargs):
    servidores_fivem = kwargs.get("servidores_fivem", {})
    juegos = kwargs.get("juegos", {})
    cooldown_usuario = kwargs.get("cooldown_usuario", {})
    cooldown_juego = kwargs.get("cooldown_juego", {})
    avisos_juego = kwargs.get("avisos_juego", {})
    fn_consultar_fivem = kwargs.get("consultar_fivem")
    fn_calcular_reinicios = kwargs.get("calcular_reinicios")

    # Registrar vistas persistentes al arrancar
    try:
        bot.add_view(VistaSolicitarRolIA())
        bot.add_view(VistaAprobarIA())
    except Exception:
        pass

    # -----------------------------------------------------------------
    # COMANDO: !canalesia crear / borrar
    # -----------------------------------------------------------------
    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx: commands.Context, accion: str = ""):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        accion = accion.strip().lower()
        guild = ctx.guild

        if accion == "crear":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if not cat:
                cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

            canal_guia = _buscar_canal_por_nombre(guild, NOMBRE_CANAL_GUIA_IA)
            if not canal_guia:
                overwrites_guia = {
                    guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
                    guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True),
                }
                canal_guia = await guild.create_text_channel(
                    NOMBRE_CANAL_GUIA_IA,
                    category=cat,
                    overwrites=overwrites_guia,
                )

            canal_chat = _buscar_canal_por_nombre(guild, NOMBRE_CANAL_CHAT_IA)
            if not canal_chat:
                overwrites_chat = {
                    guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
                    guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True),
                }
                canal_chat = await guild.create_text_channel(
                    NOMBRE_CANAL_CHAT_IA,
                    category=cat,
                    overwrites=overwrites_chat,
                )

            emb_guia = discord.Embed(
                title="🤖 GUÍA DE CHARLETA IA",
                description=(
                    f"Usa exclusivamente {canal_chat.mention} para interactuar con la Inteligencia Artificial.\n\n"
                    "**📌 ¿Qué puedes pedirle?**\n"
                    "• **Consultas generales:** Preguntas de cualquier tema, resúmenes, dudas, código, etc.\n"
                    "• **Órdenes del servidor:**\n"
                    "  - *\"Dame la ip de Origen LS\"*\n"
                    "  - *\"¿Cuánta gente hay en Check point?\"*\n"
                    "  - *\"¿Cuándo reinicia Oryzon RP?\"*\n"
                    "  - *\"Avisa a los de Valorant para jugar\"*\n"
                    "  - *\"Resetea los cooldowns\"* (solo Admins)\n\n"
                    "*(Escribe directamente en el canal de chat de IA sin necesidad de prefijos)*."
                ),
                color=COLOR_IA,
            )
            emb_guia.set_footer(text="CHARLETA ⭐ • Módulo IA")

            try:
                await canal_guia.purge(limit=10)
            except Exception:
                pass
            await canal_guia.send(embed=emb_guia)

            aviso = await ctx.send(f"✅ Categoría y canales de IA creados: {canal_guia.mention} y {canal_chat.mention}.")
            await asyncio.sleep(8)
            try:
                await aviso.delete()
            except Exception:
                pass

        elif accion == "borrar":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if cat:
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
            await asyncio.sleep(6)
            try:
                await aviso.delete()
            except Exception:
                pass
        else:
            aviso = await ctx.send("ℹ️ Uso: `!canalesia crear` o `!canalesia borrar`.")
            await asyncio.sleep(6)
            try:
                await aviso.delete()
            except Exception:
                pass

    # -----------------------------------------------------------------
    # COMANDO: !rolia (CREA ROL, CIERRA CATEGORIA, CREA CANAL PRIVADO Y BOTON EN RANGOS)
    # -----------------------------------------------------------------
    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild

        # 1. Crear o recuperar rol IA
        rol_ia = _buscar_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(
                name=NOMBRE_ROL_IA,
                colour=discord.Colour.blurple(),
                reason="Rol acceso IA CharletaBot",
            )

        # 2. Recuperar o crear categoria IA
        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        # Permisos base de categoria: oculta para everyone, visible para rol_ia y admins designados
        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, embed_links=True),
        }
        for admin_id in ADMINS_SOLICITUDES_IDS:
            m_adm = guild.get_member(admin_id)
            if m_adm:
                overwrites_cat[m_adm] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        await cat.edit(overwrites=overwrites_cat)

        # 3. Ajustar permisos de guia-ia y chat-ia
        canal_guia = _buscar_canal_por_nombre(guild, NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat)
        overwrites_guia = dict(overwrites_cat)
        overwrites_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
        await canal_guia.edit(category=cat, overwrites=overwrites_guia)

        canal_chat = _buscar_canal_por_nombre(guild, NOMBRE_CANAL_CHAT_IA)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)
        overwrites_chat = dict(overwrites_cat)
        overwrites_chat[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        await canal_chat.edit(category=cat, overwrites=overwrites_chat)

        # 4. Crear canal privado de solicitudes (SOLO visible para los 2 IDs indicados)
        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True, read_message_history=True),
        }
        for admin_id in ADMINS_SOLICITUDES_IDS:
            m_adm = guild.get_member(admin_id)
            if m_adm:
                overwrites_sol[m_adm] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = _buscar_canal_por_nombre(guild, NOMBRE_CANAL_SOLICITUDES)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(
                NOMBRE_CANAL_SOLICITUDES,
                category=cat,
                overwrites=overwrites_sol,
            )
        else:
            await canal_sol.edit(category=cat, overwrites=overwrites_sol)

        # 5. Enviar tarjeta permanente en #rangos
        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos:
            emb_rangos = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    f"Pulsa el botón de abajo para solicitar el rol **{NOMBRE_ROL_IA}** y desbloquear "
                    f"el canal privado de Inteligencia Artificial.\n\n"
                    "• Tu solicitud será revisada y aprobada o rechazada por administración.\n"
                    "• Si ya tienes el rol y pulsas de nuevo, se te quitará."
                ),
                color=COLOR_IA,
            )
            emb_rangos.set_footer(text="CHARLETA ⭐ • Acceso controlado a IA")
            await canal_rangos.send(embed=emb_rangos, view=VistaSolicitarRolIA())

        aviso = await ctx.send(
            f"✅ Configuración de acceso IA completada:\n"
            f"• Rol: {rol_ia.mention}\n"
            f"• Solicitudes privadas: {canal_sol.mention}\n"
            f"• Botón publicado en <#{CANAL_RANGOS_ID}>"
        )
        await asyncio.sleep(10)
        try:
            await aviso.delete()
        except Exception:
            pass

    # -----------------------------------------------------------------
    # EJECUCION DE ORDENES REALES DESDE GEMINI
    # -----------------------------------------------------------------
    async def _ejecutar_herramienta(nombre_fn: str, args: dict, message: discord.Message) -> str:
        guild = message.guild
        autor = message.author

        if nombre_fn == "consultar_servidor_fivem":
            srv_buscado = (args.get("servidor") or "").strip().lower()
            encontrado = None
            datos = None
            for nombre_srv, info in servidores_fivem.items():
                if srv_buscado in nombre_srv.lower() or nombre_srv.lower() in srv_buscado:
                    encontrado = nombre_srv
                    datos = info
                    break
            if not encontrado:
                return f"Servidor no encontrado. Disponibles: {', '.join(servidores_fivem.keys())}."

            estado_txt = "Desconocido"
            if fn_consultar_fivem and datos.get("cfx_id"):
                try:
                    res = await fn_consultar_fivem(datos["cfx_id"])
                    if res and res.get("online"):
                        jug = res.get("players", "Protegido")
                        max_j = res.get("max_players", "")
                        estado_txt = f"ONLINE ({jug}/{max_j} jugadores)" if max_j else f"ONLINE ({jug})"
                    else:
                        estado_txt = "OFFLINE o protegido"
                except Exception:
                    estado_txt = "No disponible ahora"

            connect_cmd = datos.get("connect", "Sin connect")
            return f"Servidor: {encontrado} | Estado: {estado_txt} | Comando F8: `{connect_cmd}`"

        elif nombre_fn == "consultar_reinicios_fivem":
            srv_buscado = (args.get("servidor") or "").strip().lower()
            encontrado = None
            datos = None
            for nombre_srv, info in servidores_fivem.items():
                if srv_buscado in nombre_srv.lower() or nombre_srv.lower() in srv_buscado:
                    encontrado = nombre_srv
                    datos = info
                    break
            if not encontrado:
                return f"Servidor no encontrado. Disponibles: {', '.join(servidores_fivem.keys())}."

            horas = datos.get("reinicios", [])
            if not horas:
                return f"{encontrado} no tiene horas de reinicio configuradas."
            if fn_calcular_reinicios:
                try:
                    info_r = fn_calcular_reinicios(horas)
                    return f"Reinicios de {encontrado}: {', '.join(horas)} (hora España). {info_r}"
                except Exception:
                    pass
            return f"Horarios de reinicio de {encontrado} (hora España): {', '.join(horas)}."

        elif nombre_fn == "avisar_jugar":
            juego_req = (args.get("juego") or "").strip().lower()
            juego_key = None
            juego_cfg = None
            for k, v in juegos.items():
                if juego_req in k.lower() or k.lower() in juego_req:
                    juego_key = k
                    juego_cfg = v
                    break
            if not juego_key:
                return f"Juego no reconocido. Disponibles: {', '.join(juegos.keys())}."

            rol_id = juego_cfg.get("rol_id")
            canal_id = juego_cfg.get("canal_id")
            rol = guild.get_role(rol_id) if rol_id else None
            canal_destino = guild.get_channel(canal_id) if canal_id else None

            if not rol or rol not in autor.roles:
                return f"No tienes el rol `{juego_key}` asignado para lanzar ese aviso."
            if not canal_destino:
                return f"No encuentro el canal configurado para `{juego_key}`."

            ahora = datetime.now(TZ_MADRID).timestamp()
            ult_user = cooldown_usuario.get(autor.id, 0)
            if ahora - ult_user < 90:
                restante = int(90 - (ahora - ult_user))
                return f"Cooldown personal activo. Espera {restante}s para volver a avisar."

            ult_juego = cooldown_juego.get(juego_key, 0)
            if ahora - ult_juego < 600:
                restante = int((600 - (ahora - ult_juego)) // 60) + 1
                return f"Cooldown del juego `{juego_key}` activo. Espera {restante} min."

            cooldown_usuario[autor.id] = ahora
            cuenta = avisos_juego.get(juego_key, 0) + 1
            if cuenta >= 2:
                cooldown_juego[juego_key] = ahora
                avisos_juego[juego_key] = 0
            else:
                avisos_juego[juego_key] = cuenta

            emb_j = discord.Embed(
                title=f"🎮 ¡A JUGAR A {juego_key.upper()}!",
                description=f"{autor.mention} está buscando gente para darle a **{juego_key}**.",
                color=COLOR_OK,
                timestamp=datetime.now(TZ_MADRID),
            )
            await canal_destino.send(content=rol.mention, embed=emb_j)
            return f"Aviso enviado en {canal_destino.mention} mencionando a {rol.name}."

        elif nombre_fn == "resetear_cooldowns":
            if not autor.guild_permissions.administrator and autor.id not in ADMINS_SOLICITUDES_IDS:
                return "Permiso denegado. Solo administradores pueden resetear cooldowns."
            cooldown_usuario.clear()
            cooldown_juego.clear()
            avisos_juego.clear()
            return "Todos los cooldowns de usuario y juego han sido reseteados."

        return "Acción no reconocida."

    # -----------------------------------------------------------------
    # LISTENER DE MENSAJES EN CANAL DE IA
    # -----------------------------------------------------------------
    @bot.listen("on_message")
    async def listener_ia_chat(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = message.content.strip()
        if not contenido or contenido.startswith("!"):
            return

        guild = message.guild
        canal_chat = _buscar_canal_por_nombre(guild, NOMBRE_CANAL_CHAT_IA)
        es_canal_ia = canal_chat is not None and message.channel.id == canal_chat.id

        mencionado = bot.user in message.mentions
        empieza_charleta = contenido.lower().startswith("charleta ") or contenido.lower() == "charleta"

        # Si NO esta en el canal de IA, pero intenta invocarla en otro canal -> avisar y borrar
        if not es_canal_ia:
            if (mencionado or empieza_charleta) and canal_chat is not None:
                try:
                    await message.delete()
                except Exception:
                    pass
                aviso = await message.channel.send(
                    f"ℹ️ {message.author.mention}, usa {canal_chat.mention} para hablar con la IA."
                )
                await asyncio.sleep(5)
                try:
                    await aviso.delete()
                except Exception:
                    pass
            return

        # Estamos dentro de #chat-ia: limpiar prefijo si lo puso
        prompt_usuario = contenido
        if mencionado:
            prompt_usuario = prompt_usuario.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if prompt_usuario.lower().startswith("charleta"):
            prompt_usuario = prompt_usuario[8:].strip(" ,:;-")

        if not prompt_usuario:
            return

        cliente = _obtener_cliente_gemini()
        if not cliente:
            await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en las variables de entorno de Render.", mention_author=False)
            return

        declaraciones = [
            types.FunctionDeclaration(
                name="consultar_servidor_fivem",
                description="Consulta el estado en vivo, jugadores y comando connect F8 de un servidor de FiveM del listado.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor FiveM (ej. Origen LS, Check point, Oryzon RP)")
                    },
                    required=["servidor"],
                ),
            ),
            types.FunctionDeclaration(
                name="consultar_reinicios_fivem",
                description="Consulta los horarios de reinicio en hora española de un servidor de FiveM.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor FiveM")
                    },
                    required=["servidor"],
                ),
            ),
            types.FunctionDeclaration(
                name="avisar_jugar",
                description="Envía un aviso mencionando al rol de un juego en su canal correspondiente para buscar compañeros.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "juego": types.Schema(type=types.Type.STRING, description="Nombre del juego (ej. Valorant, FiveM, LoL, REPO, Fortnite, Minecraft)")
                    },
                    required=["juego"],
                ),
            ),
            types.FunctionDeclaration(
                name="resetear_cooldowns",
                description="Resetea los cooldowns de avisos de juegos (solo administradores).",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={},
                ),
            ),
        ]

        hora_actual = datetime.now(TZ_MADRID).strftime("%d/%m/%Y %H:%M")
        instruccion_sistema = (
            f"Eres Charleta IA, un asistente directo, seco y preciso en Discord. Hora actual en España: {hora_actual}. "
            "Responde en español sin rodeos, sin saludos innecesarios ni tono de colegueo. "
            "Si el usuario pide ejecutar una acción del servidor (ip/estado FiveM, reinicios, avisar para jugar, resetear cooldowns), "
            "usa la herramienta correspondiente. Para cualquier otra pregunta general, responde directamente con precisión y brevedad."
        )

        config_ia = types.GenerateContentConfig(
            system_instruction=instruccion_sistema,
            tools=[types.Tool(function_declarations=declaraciones)],
            temperature=0.3,
        )

        async with message.channel.typing():
            try:
                resp = await asyncio.to_thread(
                    cliente.models.generate_content,
                    model=MODELO_IA,
                    contents=prompt_usuario,
                    config=config_ia,
                )

                # Comprobar si Gemini pidio ejecutar alguna funcion
                llamadas = getattr(resp, "function_calls", None)
                if llamadas:
                    resultados_fn = []
                    for fc in llamadas:
                        nombre_fn = fc.name
                        args_fn = dict(fc.args) if fc.args else {}
                        salida = await _ejecutar_herramienta(nombre_fn, args_fn, message)
                        resultados_fn.append(
                            types.Part.from_function_response(
                                name=nombre_fn,
                                response={"resultado": salida},
                            )
                        )

                    resp_final = await asyncio.to_thread(
                        cliente.models.generate_content,
                        model=MODELO_IA,
                        contents=[
                            types.Content(role="user", parts=[types.Part.from_text(text=prompt_usuario)]),
                            resp.candidates[0].content,
                            types.Content(role="user", parts=resultados_fn),
                        ],
                        config=types.GenerateContentConfig(
                            system_instruction=instruccion_sistema,
                            temperature=0.2,
                        ),
                    )
                    texto_final = (resp_final.text or "Hecho.").strip()
                else:
                    texto_final = (resp.text or "Sin respuesta.").strip()

                if len(texto_final) > 1950:
                    texto_final = texto_final[:1950] + "..."

                await message.reply(texto_final, mention_author=False)

            except Exception as e:
                err_txt = str(e)
                if len(err_txt) > 350:
                    err_txt = err_txt[:350] + "..."
                await message.reply(f"⚠️ Error de IA (`{type(e).__name__}`): `{err_txt}`", mention_author=False)
