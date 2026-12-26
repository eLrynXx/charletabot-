import os
import sys
import re
import asyncio
import json
import aiohttp
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands
from google import genai
from google.genai import types

# ==========================================================
# CONFIGURACIÓN DEL MÓDULO IA (CHARLETA IA)
# ==========================================================
MODELO_IA = "gemini-3.5-flash-lite"

ADMINS_SOLICITUDES_IA = [
    1476943581276147743,
    933767465580777513,
]

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566

NOMBRE_ROL_IA = "🤖 IA"
NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖┆ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖┆ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES_IA = "📩┆ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"

COLOR_IA = 0x5865F2
COLOR_OK = 0x57F287
COLOR_ERR = 0xED4245
COLOR_WARN = 0xFEE75C

ZONA_HORARIA = ZoneInfo("Europe/Madrid")

historial_conversacion = {}
solicitudes_pendientes = set()


def _obtener_contexto_bot(kwargs):
    """Obtiene referencias en vivo desde __main__ (bot.py) o kwargs."""
    main_mod = sys.modules.get("__main__")

    servidores = (
        getattr(main_mod, "SERVIDORES_FIVEM", None)
        or kwargs.get("servidores")
        or kwargs.get("servidores_fivem")
        or {}
    )
    juegos = (
        getattr(main_mod, "JUEGOS", None)
        or kwargs.get("juegos")
        or {}
    )
    cooldown_usuario = (
        getattr(main_mod, "cooldown_usuario", None)
        or kwargs.get("cooldown_usuario")
        or {}
    )
    cooldown_juego = (
        getattr(main_mod, "cooldown_juego", None)
        or kwargs.get("cooldown_juego")
        or {}
    )
    historial_avisos_juego = (
        getattr(main_mod, "historial_avisos_juego", None)
        or kwargs.get("historial_avisos_juego")
        or {}
    )
    return {
        "main_mod": main_mod,
        "servidores": servidores,
        "juegos": juegos,
        "cooldown_usuario": cooldown_usuario,
        "cooldown_juego": cooldown_juego,
        "historial_avisos_juego": historial_avisos_juego,
    }


def _es_canal_chat_ia(channel: discord.abc.GuildChannel) -> bool:
    if not channel or not hasattr(channel, "name"):
        return False
    nombre = channel.name.lower()
    if "ᴄʜᴀᴛ-ɪᴀ" in nombre or "chat-ia" in nombre:
        return True
    if getattr(channel, "category", None) and "inteligencia artificial" in channel.category.name.lower():
        if "ɢᴜɪᴀ" not in nombre and "guia" not in nombre and "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ" not in nombre and "solicitudes" not in nombre:
            return True
    return False


def _buscar_canal_chat_ia(guild: discord.Guild):
    if not guild:
        return None
    for ch in guild.text_channels:
        if _es_canal_chat_ia(ch):
            return ch
    return None


def _buscar_categoria_ia(guild: discord.Guild):
    if not guild:
        return None
    for cat in guild.categories:
        if "inteligencia artificial" in cat.name.lower() or "charleta ia" in cat.name.lower():
            return cat
    return None


def _normalizar_connect(enlace: str) -> str:
    enlace = enlace.strip()
    if enlace.lower().startswith("connect "):
        return enlace
    m = re.search(r"(?:https?://)?cfx\.re/join/([a-zA-Z0-9]+)", enlace, re.IGNORECASE)
    if m:
        return f"connect cfx.re/join/{m.group(1)}"
    return f"connect {enlace}"


def _extraer_codigo_cfx(connect_str: str):
    m = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", connect_str, re.IGNORECASE)
    return m.group(1) if m else None


async def _consultar_api_fivem(codigo_cfx: str):
    if not codigo_cfx:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{codigo_cfx}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        timeout = aiohttp.ClientTimeout(total=6)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, headers=headers) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                info = data.get("Data", {})
                return {
                    "jugadores": info.get("clients", 0),
                    "maximos": info.get("sv_maxclients", 0),
                    "hostname": info.get("hostname", ""),
                }
    except Exception:
        return None


def _calcular_proximo_reinicio(horas_lista):
    if not horas_lista:
        return None
    ahora = datetime.now(ZONA_HORARIA)
    candidatos = []
    for h_str in horas_lista:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += timedelta(days=1)
            candidatos.append((dt, f"{hh:02d}:{mm:02d}"))
        except Exception:
            continue
    if not candidatos:
        return None
    candidatos.sort(key=lambda x: x[0])
    prox_dt, prox_str = candidatos[0]
    diff = prox_dt - ahora
    total_min = int(diff.total_seconds() // 60)
    horas = total_min // 60
    minutos = total_min % 60
    return prox_str, horas, minutos


async def _actualizar_mensaje_reinicios(guild: discord.Guild, servidores: dict):
    """Actualiza o publica la tabla de reinicios en #reinicios-fivem."""
    if not guild:
        return False
    canal = guild.get_channel(CANAL_REINICIOS_ID)
    if not canal:
        return False

    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — FIVEM",
        description="Horarios oficiales en hora española (`Europe/Madrid`).",
        color=COLOR_IA,
    )
    if not servidores:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
    else:
        for nombre, datos in servidores.items():
            reinicios = datos.get("reinicios", [])
            if reinicios:
                horas_txt = " • ".join(f"`{h}`" for h in reinicios)
                prox = _calcular_proximo_reinicio(reinicios)
                extra = f"\n⏳ Próximo: **{prox[0]}** (en {prox[1]}h {prox[2]}m)" if prox else ""
                embed.add_field(name=f"🎮 {nombre}", value=f"{horas_txt}{extra}", inline=False)
            else:
                embed.add_field(name=f"🎮 {nombre}", value="Sin horarios configurados.", inline=False)

    embed.set_footer(text="Actualizado automáticamente por CharletaBot IA")

    try:
        async for msg in canal.history(limit=15):
            if msg.author == guild.me and msg.embeds:
                await msg.edit(embed=embed)
                return True
        await canal.send(embed=embed)
        return True
    except Exception:
        return False


def _embed_guia_ia() -> discord.Embed:
    embed = discord.Embed(
        title="🤖 GUÍA DE CHARLETA IA",
        description=(
            "Asistente inteligente integrado en **CHARLETA⭐**.\n"
            "Escribe directamente en **`#🤖┆ᴄʜᴀᴛ-ɪᴀ`** sin necesidad de usar comandos raros."
        ),
        color=COLOR_IA,
    )
    embed.add_field(
        name="💬 Qué puedes hacer",
        value=(
            "• **Preguntar cualquier duda:** Tecnología, juegos, resúmenes, ideas o ayuda general.\n"
            "• **Enviar imágenes o capturas:** Sube una foto o captura (con o sin texto) para que la analice.\n"
            "• **Consultar FiveM en vivo:** *\"Dame la IP de Origen LS\"*, *\"¿Cuánta gente hay en Check point?\"*.\n"
            "• **Mirar reinicios:** *\"¿Cuándo reinicia Oryzon RP?\"*.\n"
            "• **Avisar para jugar:** *\"Avisa a los de Valorant que buscamos gente\"*."
        ),
        inline=False,
    )
    embed.add_field(
        name="🛠️ Funciones de Administración",
        value=(
            "Los administradores pueden pedirle directamente que añada servidores nuevos a `ip`, "
            "configure horas de reinicio (actualizando también `#reinicios-fivem`) o resetee cooldowns."
        ),
        inline=False,
    )
    embed.set_footer(text="Uso exclusivo dentro de #🤖┆ᴄʜᴀᴛ-ɪᴀ")
    return embed


# ==========================================================
# VISTAS PERSISTENTES PARA ROLES Y SOLICITUDES DE IA
# ==========================================================
class VistaAprobarSolicitudIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_user_id(self, interaction: discord.Interaction) -> int:
        if interaction.message and interaction.message.embeds:
            footer = interaction.message.embeds[0].footer.text or ""
            m = re.search(r"ID:\s*(\d+)", footer)
            if m:
                return int(m.group(1))
        return 0

    @discord.ui.button(
        label="Aceptar",
        style=discord.ButtonStyle.success,
        emoji="✅",
        custom_id="charleta_ia_aprobar_solicitud",
    )
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("⛔ No tienes permiso para gestionar solicitudes.", ephemeral=True)

        user_id = self._extraer_user_id(interaction)
        guild = interaction.guild
        miembro = guild.get_member(user_id) if guild and user_id else None
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA) if guild else None

        if miembro and rol_ia:
            try:
                await miembro.add_roles(rol_ia, reason=f"Acceso IA aprobado por {interaction.user}")
            except Exception as e:
                return await interaction.response.send_message(f"⚠️ Error asignando el rol: {e}", ephemeral=True)

        solicitudes_pendientes.discard(user_id)

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        embed.color = COLOR_OK
        embed.add_field(
            name="Estado",
            value=f"✅ **Aprobado por** {interaction.user.mention}",
            inline=False,
        )
        await interaction.response.edit_message(embed=embed, view=None)

        if miembro:
            try:
                await miembro.send(
                    f"✅ Tu solicitud para usar **Charleta IA** en **{guild.name}** ha sido aprobada por **{interaction.user.display_name}**."
                )
            except Exception:
                pass

    @discord.ui.button(
        label="Rechazar",
        style=discord.ButtonStyle.danger,
        emoji="❌",
        custom_id="charleta_ia_rechazar_solicitud",
    )
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("⛔ No tienes permiso para gestionar solicitudes.", ephemeral=True)

        user_id = self._extraer_user_id(interaction)
        solicitudes_pendientes.discard(user_id)

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        embed.color = COLOR_ERR
        embed.add_field(
            name="Estado",
            value=f"❌ **Rechazado por** {interaction.user.mention}",
            inline=False,
        )
        await interaction.response.edit_message(embed=embed, view=None)


class VistaSolicitarAccesoIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Solicitar / Quitar acceso IA",
        style=discord.ButtonStyle.primary,
        emoji="🤖",
        custom_id="charleta_ia_solicitar_rol",
    )
    async def btn_solicitar(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        miembro = interaction.user
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        if not rol_ia:
            return await interaction.response.send_message(
                "⚠️ El rol de IA aún no está creado. Pide a un administrador que ejecute `!rolia`.",
                ephemeral=True,
            )

        if rol_ia in miembro.roles:
            try:
                await miembro.remove_roles(rol_ia, reason="Usuario se quitó el rol de IA")
                return await interaction.response.send_message(
                    f"🗑️ Se te ha quitado el rol **{NOMBRE_ROL_IA}**.",
                    ephemeral=True,
                )
            except Exception as e:
                return await interaction.response.send_message(f"⚠️ No se pudo quitar el rol: {e}", ephemeral=True)

        if miembro.id in ADMINS_SOLICITUDES_IA:
            await miembro.add_roles(rol_ia, reason="Acceso directo administrador IA")
            return await interaction.response.send_message(
                f"✅ Rol **{NOMBRE_ROL_IA}** activado directamente.",
                ephemeral=True,
            )

        if miembro.id in solicitudes_pendientes:
            return await interaction.response.send_message(
                "⏳ Ya tienes una solicitud pendiente de revisión.",
                ephemeral=True,
            )

        canal_solicitudes = discord.utils.get(guild.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_solicitudes:
            for ch in guild.text_channels:
                if "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name.lower() or "solicitudes-ia" in ch.name.lower():
                    canal_solicitudes = ch
                    break

        if not canal_solicitudes:
            return await interaction.response.send_message(
                "⚠️ No se encontró el canal privado de solicitudes. Avisa a un administrador.",
                ephemeral=True,
            )

        solicitudes_pendientes.add(miembro.id)

        embed = discord.Embed(
            title="📩 NUEVA SOLICITUD DE ACCESO A IA",
            description=f"El usuario {miembro.mention} (**{miembro.display_name}**) solicita acceso al rol **{NOMBRE_ROL_IA}**.",
            color=COLOR_WARN,
            timestamp=datetime.now(ZONA_HORARIA),
        )
        embed.set_thumbnail(url=miembro.display_avatar.url)
        embed.add_field(name="Usuario", value=f"{miembro} (`{miembro.name}`)", inline=True)
        embed.add_field(name="Cuenta creada", value=miembro.created_at.strftime("%d/%m/%Y"), inline=True)
        embed.set_footer(text=f"ID: {miembro.id}")

        menciones = " ".join(f"<@{uid}>" for uid in ADMINS_SOLICITUDES_IA)
        await canal_solicitudes.send(content=menciones, embed=embed, view=VistaAprobarSolicitudIA())

        await interaction.response.send_message(
            "📩 Solicitud enviada. Te avisaremos en cuanto sea revisada.",
            ephemeral=True,
        )


# ==========================================================
# REGISTRO PRINCIPAL EN EL BOT
# ==========================================================
def registrar_ia(bot: commands.Bot, **kwargs):
    if getattr(bot, "_ia_charleta_registrada", False):
        return
    bot._ia_charleta_registrada = True

    async def _setup_vistas():
        bot.add_view(VistaSolicitarAccesoIA())
        bot.add_view(VistaAprobarSolicitudIA())

    old_setup_hook = getattr(bot, "setup_hook", None)

    async def _nuevo_setup_hook():
        if old_setup_hook:
            await old_setup_hook()
        await _setup_vistas()

    bot.setup_hook = _nuevo_setup_hook

    # ------------------------------------------------------
    # COMANDO: !canalesia crear / borrar
    # ------------------------------------------------------
    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx: commands.Context, accion: str = "crear"):
        accion = accion.lower().strip()
        guild = ctx.guild

        if accion == "borrar":
            cat = _buscar_categoria_ia(guild)
            if not cat:
                return await ctx.send("⚠️ No existe ninguna categoría de Inteligencia Artificial para borrar.", delete_after=6)
            for ch in list(cat.channels):
                try:
                    await ch.delete(reason="Borrado solicitado con !canalesia borrar")
                except Exception:
                    pass
            try:
                await cat.delete(reason="Borrado solicitado con !canalesia borrar")
            except Exception:
                pass
            return await ctx.send("🗑️ Categoría y canales de IA eliminados.", delete_after=6)

        if accion != "crear":
            return await ctx.send("Uso: `!canalesia crear` o `!canalesia borrar`", delete_after=6)

        cat = _buscar_categoria_ia(guild)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA, reason="Creación de sección IA")

        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        overwrites_guia = {
            guild.default_role: discord.PermissionOverwrite(view_channel=bool(not rol_ia), send_messages=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True),
        }
        overwrites_chat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=bool(not rol_ia), send_messages=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True, attach_files=True),
        }
        if rol_ia:
            overwrites_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False)
            overwrites_chat[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True)

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
            await canal_guia.send(embed=_embed_guia_ia())

        canal_chat = _buscar_canal_chat_ia(guild)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat, overwrites=overwrites_chat)

        await ctx.send(
            f"✅ Sección de IA lista: {canal_guia.mention} y {canal_chat.mention}.\n"
            f"*(Si quieres restringirla por rol con sistema de aprobación, ejecuta `!rolia`)*.",
            delete_after=10,
        )

    # ------------------------------------------------------
    # COMANDO: !rolia (Rol + Permisos + Canal privado + Botón)
    # ------------------------------------------------------
    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        guild = ctx.guild

        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol_ia:
            rol_ia = await guild.create_role(
                name=NOMBRE_ROL_IA,
                color=discord.Color(COLOR_IA),
                mentionable=False,
                reason="Rol de acceso a Charleta IA",
            )

        cat = _buscar_categoria_ia(guild)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA, reason="Sección IA")

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, embed_links=True),
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_cat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        await cat.edit(overwrites=overwrites_cat)

        overwrites_guia = dict(overwrites_cat)
        overwrites_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False)

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
            await canal_guia.send(embed=_embed_guia_ia())
        else:
            await canal_guia.edit(overwrites=overwrites_guia)

        overwrites_chat = dict(overwrites_cat)
        overwrites_chat[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True)

        canal_chat = _buscar_canal_chat_ia(guild)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat, overwrites=overwrites_chat)
        else:
            await canal_chat.edit(overwrites=overwrites_chat)

        overwrites_solicitudes = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True),
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_solicitudes[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        canal_sol = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(
                NOMBRE_CANAL_SOLICITUDES_IA,
                category=cat,
                overwrites=overwrites_solicitudes,
                reason="Canal privado de solicitudes IA",
            )
        else:
            await canal_sol.edit(overwrites=overwrites_solicitudes)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos:
            embed_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    f"Pulsa el botón de abajo para solicitar acceso a **{NOMBRE_ROL_IA}** "
                    f"(o para quitártelo si ya lo tienes).\n"
                    f"Las solicitudes son revisadas manualmente antes de activar el acceso."
                ),
                color=COLOR_IA,
            )
            await canal_rangos.send(embed=embed_rango, view=VistaSolicitarAccesoIA())

        await ctx.send(
            f"✅ Sistema de rol y solicitudes de IA configurado:\n"
            f"• Rol: {rol_ia.mention}\n"
            f"• Chat IA: {canal_chat.mention}\n"
            f"• Solicitudes privadas: {canal_sol.mention}\n"
            f"• Botón publicado en <#{CANAL_RANGOS_ID}>.",
            delete_after=12,
        )

    # ------------------------------------------------------
    # HERRAMIENTAS DE GEMINI (FUNCTION CALLING)
    # ------------------------------------------------------
    def _declaraciones_herramientas():
        return [
            types.FunctionDeclaration(
                name="consultar_servidor_fivem",
                description="Consulta la IP de conexión (connect), estado, jugadores conectados y cola de un servidor de FiveM configurado en el bot.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre aproximado del servidor (ej: Origen LS, Check point, Oryzon RP). Déjalo vacío para listar todos.",
                        )
                    },
                ),
            ),
            types.FunctionDeclaration(
                name="consultar_reinicios_fivem",
                description="Consulta las horas de reinicio y cuánto falta para el próximo reinicio de uno o todos los servidores de FiveM.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre aproximado del servidor. Déjalo vacío para ver todos.",
                        )
                    },
                ),
            ),
            types.FunctionDeclaration(
                name="avisar_jugar",
                description="Envía un aviso mencionando al rol de un juego en su canal correspondiente para buscar gente para jugar.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "juego": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del juego (ej: Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us).",
                        ),
                        "mensaje_extra": types.Schema(
                            type=types.Type.STRING,
                            description="Texto opcional adicional (ej: falta 1 para ranked).",
                        ),
                    },
                    required=["juego"],
                ),
            ),
            types.FunctionDeclaration(
                name="admin_gestionar_servidor_fivem",
                description="SOLO ADMINS: Añade o actualiza un servidor de FiveM con su enlace de conexión (cfx.re/join/... o connect ...) y opcionalmente sus horas de reinicio, actualizando también #reinicios-fivem.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre exacto del servidor (ej: SpainRP).",
                        ),
                        "enlace_conexion": types.Schema(
                            type=types.Type.STRING,
                            description="Enlace cfx.re/join/... o comando connect ...",
                        ),
                        "horas_reinicio": types.Schema(
                            type=types.Type.ARRAY,
                            items=types.Schema(type=types.Type.STRING),
                            description="Lista de horas en formato HH:MM (ej: ['06:00', '18:00']).",
                        ),
                    },
                    required=["nombre_servidor"],
                ),
            ),
            types.FunctionDeclaration(
                name="admin_resetear_cooldowns",
                description="SOLO ADMINS: Resetea los tiempos de espera (cooldowns) de los avisos para jugar.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "juego": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del juego a resetear o 'todos'.",
                        )
                    },
                ),
            ),
        ]

    async def _ejecutar_herramienta(nombre_fn: str, args: dict, message: discord.Message, ctx_bot: dict) -> str:
        servidores = ctx_bot["servidores"]
        juegos = ctx_bot["juegos"]
        es_admin = (
            message.author.guild_permissions.administrator
            or message.author.id in ADMINS_SOLICITUDES_IA
        )

        # 1. Consultar servidor FiveM
        if nombre_fn == "consultar_servidor_fivem":
            if not servidores:
                return "No hay servidores de FiveM configurados en este momento."
            busq = (args.get("nombre_servidor") or "").strip().lower()
            encontrados = []
            for k, v in servidores.items():
                if not busq or busq in k.lower() or k.lower() in busq:
                    encontrados.append((k, v))
            if not encontrados:
                lista = ", ".join(servidores.keys())
                return f"No encontré '{busq}'. Servidores disponibles: {lista}."

            resultados = []
            for nombre, datos in encontrados:
                conn = datos.get("connect", "Sin IP")
                cod = _extraer_codigo_cfx(conn)
                api_info = await _consultar_api_fivem(cod)
                if api_info:
                    estado_txt = f"🟢 Online ({api_info['jugadores']}/{api_info['maximos']} jugadores)"
                else:
                    estado_txt = "⚪ Estado en vivo no disponible (usa el comando connect en F8)"
                resultados.append(f"- **{nombre}**: `{conn}` | {estado_txt}")
            return "\n".join(resultados)

        # 2. Consultar reinicios
        if nombre_fn == "consultar_reinicios_fivem":
            if not servidores:
                return "No hay servidores configurados."
            busq = (args.get("nombre_servidor") or "").strip().lower()
            encontrados = [
                (k, v) for k, v in servidores.items()
                if not busq or busq in k.lower() or k.lower() in busq
            ]
            if not encontrados:
                lista = ", ".join(servidores.keys())
                return f"No encontré '{busq}'. Servidores disponibles: {lista}."

            lineas = []
            for nombre, datos in encontrados:
                reins = datos.get("reinicios", [])
                if not reins:
                    lineas.append(f"- **{nombre}**: Sin horarios de reinicio configurados.")
                else:
                    prox = _calcular_proximo_reinicio(reins)
                    horas_str = ", ".join(reins)
                    if prox:
                        lineas.append(
                            f"- **{nombre}**: Horarios `{horas_str}` (Europe/Madrid) -> Próximo a las **{prox[0]}** (en {prox[1]}h {prox[2]}m)."
                        )
                    else:
                        lineas.append(f"- **{nombre}**: Horarios `{horas_str}`.")
            return "\n".join(lineas)

        # 3. Avisar para jugar
        if nombre_fn == "avisar_jugar":
            if not juegos:
                return "No hay configuración de juegos cargada en el bot."
            busq = (args.get("juego") or "").strip().lower()
            juego_clave = None
            juego_datos = None
            for k, v in juegos.items():
                if busq == k.lower() or busq in k.lower() or k.lower() in busq:
                    juego_clave = k
                    juego_datos = v
                    break
            if not juego_datos:
                return f"No encontré el juego '{busq}'. Juegos disponibles: {', '.join(juegos.keys())}."

            rol_id = juego_datos.get("rol_id")
            canal_id = juego_datos.get("canal_id")
            rol = message.guild.get_role(rol_id) if rol_id else None
            canal = message.guild.get_channel(canal_id) if canal_id else None

            if not canal:
                return f"No se encontró el canal configurado para **{juego_clave}**."
            if rol and rol not in message.author.roles and not es_admin:
                return f"No tienes el rol **{rol.name}** necesario para lanzar avisos de **{juego_clave}**."

            ahora_ts = datetime.now().timestamp()
            cd_u = ctx_bot["cooldown_usuario"]
            ult_u = cd_u.get(message.author.id, 0)
            if not es_admin and (ahora_ts - ult_u) < 90:
                rest = int(90 - (ahora_ts - ult_u))
                return f"Debes esperar {rest}s antes de lanzar otro aviso para jugar."

            cd_u[message.author.id] = ahora_ts
            extra = (args.get("mensaje_extra") or "").strip()
            desc = f"{message.author.mention} está buscando gente para jugar a **{juego_clave}**."
            if extra:
                desc += f"\n💬 *{extra}*"

            embed = discord.Embed(
                title=f"🎮 ¡A JUGAR A {juego_clave.upper()}!",
                description=desc,
                color=COLOR_OK,
            )
            embed.set_footer(text=f"Aviso lanzado por {message.author.display_name}")
            mencion_rol = rol.mention if rol else ""
            await canal.send(content=mencion_rol, embed=embed)
            return f"Aviso enviado en {canal.mention} para **{juego_clave}**."

        # 4. Admin gestionar servidor y reinicios
        if nombre_fn == "admin_gestionar_servidor_fivem":
            if not es_admin:
                return "Solo los administradores pueden añadir o editar servidores y reinicios."

            nombre = args.get("nombre_servidor", "").strip()
            enlace = (args.get("enlace_conexion") or "").strip()
            horas = args.get("horas_reinicio")

            clave_real = nombre
            for k in list(servidores.keys()):
                if k.lower() == nombre.lower():
                    clave_real = k
                    break

            if clave_real not in servidores:
                if not enlace:
                    return (
                        f"Falta el enlace o IP de conexión para crear **{clave_real}**. "
                        f"Pídele al usuario que te pase el enlace `cfx.re/join/...` o el `connect ...` (y las horas de reinicio si quiere)."
                    )
                servidores[clave_real] = {
                    "connect": _normalizar_connect(enlace),
                    "reinicios": [],
                }
            else:
                if enlace:
                    servidores[clave_real]["connect"] = _normalizar_connect(enlace)

            if horas is not None:
                horas_limpias = []
                for h in horas:
                    m = re.match(r"^(\d{1,2}):(\d{2})$", str(h).strip())
                    if m:
                        horas_limpias.append(f"{int(m.group(1)):02d}:{int(m.group(2)):02d}")
                servidores[clave_real]["reinicios"] = horas_limpias

            await _actualizar_mensaje_reinicios(message.guild, servidores)
            datos_finales = servidores[clave_real]
            return (
                f"Servidor **{clave_real}** guardado correctamente.\n"
                f"• Conexión: `{datos_finales['connect']}`\n"
                f"• Reinicios: `{datos_finales.get('reinicios', [])}`\n"
                f"• Canal `#reinicios-fivem` actualizado."
            )

        # 5. Admin resetear cooldowns
        if nombre_fn == "admin_resetear_cooldowns":
            if not es_admin:
                return "Solo los administradores pueden resetear cooldowns."
            ctx_bot["cooldown_usuario"].clear()
            ctx_bot["cooldown_juego"].clear()
            ctx_bot["historial_avisos_juego"].clear()
            return "Cooldowns de avisos reseteados correctamente."

        return "Herramienta no reconocida."

    # ------------------------------------------------------
    # PROCESAMIENTO DE MENSAJES E IMÁGENES EN #chat-ia
    # ------------------------------------------------------
    async def _procesar_mensaje_ia(message: discord.Message):
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en las variables de entorno de Render.")

        ctx_bot = _obtener_contexto_bot(kwargs)
        servidores_lista = ", ".join(ctx_bot["servidores"].keys()) or "Ninguno"
        juegos_lista = ", ".join(ctx_bot["juegos"].keys()) or "Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us"

        es_admin = (
            message.author.guild_permissions.administrator
            or message.author.id in ADMINS_SOLICITUDES_IA
        )

        texto_usuario = message.content or ""
        if bot.user:
            texto_usuario = texto_usuario.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "")
        texto_usuario = re.sub(r"^charleta\b[,:\s]*", "", texto_usuario.strip(), flags=re.IGNORECASE).strip()

        # Recopilar imágenes adjuntas
        partes_imagen = []
        for att in message.attachments:
            ct = (att.content_type or "").lower()
            nombre_att = att.filename.lower()
            if ct.startswith("image/") or nombre_att.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
                if att.size <= 12 * 1024 * 1024:
                    try:
                        img_bytes = await att.read()
                        mime = ct if ct.startswith("image/") else "image/png"
                        partes_imagen.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))
                    except Exception:
                        pass

        if not texto_usuario and not partes_imagen:
            return

        if not texto_usuario and partes_imagen:
            texto_usuario = "Analiza esta imagen y dime qué aparece o si contiene horarios/datos relevantes."

        instruccion_sistema = (
            "Eres CharletaBot IA, el asistente integrado en el servidor de Discord 'CHARLETA⭐'.\n"
            "TONO Y ESTILO:\n"
            "- Responde en español de España de forma natural, directa, cercana y resolutiva. Sin formalidades de robot ni colegueo exagerado.\n"
            "- Ve al grano. Si te falta algún dato para ejecutar una orden (como el enlace cfx.re/connect de un servidor o las horas de reinicio), pídelo de forma natural y breve.\n"
            "- Puedes responder cualquier duda general y analizar imágenes o capturas que envíe el usuario.\n\n"
            "CONOCIMIENTO DEL SERVIDOR DISCORD:\n"
            f"- Servidores FiveM actuales en `ip` / `!estado` / `!reinicios`: {servidores_lista}.\n"
            f"- Juegos configurados para avisos de `jugar`: {juegos_lista}.\n"
            "- Comandos clásicos del servidor: `ip` (muestra comando connect de FiveM y jugadores en vivo), `!estado` (jugadores y cola), `!reinicios` (horarios en hora española), `jugar <juego>` (menciona al rol en su canal con cooldown de 1m 30s).\n"
            f"- El usuario que escribe ahora se llama '{message.author.display_name}' y su nivel es: {'ADMINISTRADOR' if es_admin else 'USUARIO NORMAL'}.\n"
            "- Si el usuario sube una captura con horarios de reinicio de un servidor y es Administrador, léelos de la imagen y usa `admin_gestionar_servidor_fivem` para guardarlos y actualizar `#reinicios-fivem`."
        )

        canal_id = message.channel.id
        hist = historial_conversacion.setdefault(canal_id, [])

        contenido_actual = []
        contenido_actual.extend(partes_imagen)
        contenido_actual.append(f"[{message.author.display_name}]: {texto_usuario}")

        contents = []
        for turno in hist[-6:]:
            contents.append(turno)
        contents.append(types.Content(role="user", parts=[
            p if isinstance(p, types.Part) else types.Part.from_text(text=str(p))
            for p in contenido_actual
        ]))

        client = genai.Client(api_key=api_key)
        declaraciones = _declaraciones_herramientas()

        config = types.GenerateContentConfig(
            system_instruction=instruccion_sistema,
            tools=[types.Tool(function_declarations=declaraciones)],
            temperature=0.4,
        )

        try:
            async with message.channel.typing():
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=MODELO_IA,
                    contents=contents,
                    config=config,
                )

                if resp.function_calls:
                    contents.append(resp.candidates[0].content)
                    partes_respuesta_fn = []

                    for fc in resp.function_calls:
                        fn_args = dict(fc.args) if fc.args else {}
                        resultado_fn = await _ejecutar_herramienta(fc.name, fn_args, message, ctx_bot)
                        partes_respuesta_fn.append(
                            types.Part.from_function_response(
                                name=fc.name,
                                response={"resultado": resultado_fn},
                            )
                        )

                    contents.append(types.Content(role="user", parts=partes_respuesta_fn))
                    resp = await asyncio.to_thread(
                        client.models.generate_content,
                        model=MODELO_IA,
                        contents=contents,
                        config=config,
                    )

                texto_respuesta = (resp.text or "").strip()
                if not texto_respuesta:
                    texto_respuesta = "Hecho."

                hist.append(types.Content(role="user", parts=[types.Part.from_text(text=f"[{message.author.display_name}]: {texto_usuario}")]))
                hist.append(types.Content(role="model", parts=[types.Part.from_text(text=texto_respuesta)]))
                if len(hist) > 10:
                    historial_conversacion[canal_id] = hist[-10:]

                if len(texto_respuesta) <= 2000:
                    await message.reply(texto_respuesta)
                else:
                    for i in range(0, len(texto_respuesta), 1950):
                        await message.channel.send(texto_respuesta[i:i + 1950])

        except Exception as e:
            err_msg = str(e)
            if len(err_msg) > 400:
                err_msg = err_msg[:400] + "..."
            await message.reply(f"⚠️ Error de IA ({type(e).__name__}): `{err_msg}`")

    # ------------------------------------------------------
    # LISTENER DE MENSAJES (SOLO EN CANAL IA)
    # ------------------------------------------------------
    @bot.listen("on_message")
    async def _listener_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = (message.content or "").strip()
        if contenido.startswith("!"):
            return

        en_canal_ia = _es_canal_chat_ia(message.channel)
        invocado_fuera = (
            (bot.user and bot.user in message.mentions)
            or bool(re.match(r"^charleta\b", contenido, flags=re.IGNORECASE))
        )

        if not en_canal_ia and invocado_fuera:
            canal_ia = _buscar_canal_chat_ia(message.guild)
            if canal_ia:
                try:
                    await message.delete()
                except Exception:
                    pass
                return await message.channel.send(
                    f"🤖 {message.author.mention}, usa {canal_ia.mention} para hablar con la IA.",
                    delete_after=6,
                )
            return

        if en_canal_ia:
            await _procesar_mensaje_ia(message)
