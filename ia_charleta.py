import os
import re
import sys
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import discord
from discord.ext import commands
from google import genai
from google.genai import types

# ==============================================================================
# MODULO INDEPENDIENTE DE INTELIGENCIA ARTIFICIAL - CHARLETABOT
# ==============================================================================

MODELO_IA = "gemini-3.5-flash-lite"

# IDs autorizados para aprobar o rechazar solicitudes de acceso a la IA
ADMINS_SOLICITUDES_IA = {
    1476943581276147743,
    933767465580777513,
}

# IDs de canales del servidor (fallback si no vienen en kwargs)
ID_CANAL_RANGOS_DEFAULT = 1476985011650691172
ID_CANAL_REINICIOS_DEFAULT = 1477019801435242566

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖┆ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖┆ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES_IA = "📩┆ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

ZONA_ESPANA = ZoneInfo("Europe/Madrid")

# Memoria breve por canal/usuario para conversaciones naturales
historial_chat = {}
solicitudes_pendientes = set()


def _obtener_cliente_gemini():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def _obtener_servidores_vivos(servidores_fallback=None):
    main_mod = sys.modules.get("__main__")
    servs = getattr(main_mod, "SERVIDORES_FIVEM", None)
    if isinstance(servs, dict):
        # Asegurar compatibilidad de claves ("url", "url_join", "cfx_id", "connect", "reinicios", "logo")
        for nombre, datos in servs.items():
            if isinstance(datos, dict):
                enlace = datos.get("url") or datos.get("url_join") or "https://servers.fivem.net/"
                datos["url"] = enlace
                datos["url_join"] = enlace
                datos.setdefault("cfx_id", "")
                datos.setdefault("connect", f"connect {enlace}")
                datos.setdefault("reinicios", [])
                datos.setdefault("logo", None)
        return servs
    if isinstance(servidores_fallback, dict):
        return servidores_fallback
    return {}


def _obtener_juegos_vivos(juegos_fallback=None):
    main_mod = sys.modules.get("__main__")
    juegos = getattr(main_mod, "JUEGOS_CONFIG", None)
    if isinstance(juegos, dict):
        return juegos
    if isinstance(juegos_fallback, dict):
        return juegos_fallback
    return {}


def _formatear_tabla_reinicios(servidores: dict) -> str:
    ahora = datetime.datetime.now(ZONA_ESPANA)
    lineas = [
        "**⏰ HORARIOS DE REINICIO DE SERVIDORES FIVEM (Hora España)**",
        f"*Última actualización: {ahora.strftime('%d/%m/%Y %H:%M')}*\n",
    ]
    if not servidores:
        lineas.append("No hay servidores configurados actualmente.")
        return "\n".join(lineas)

    for nombre, info in servidores.items():
        horas = info.get("reinicios") or []
        connect_cmd = info.get("connect", "")
        if horas:
            horas_txt = " • ".join(f"`{h}`" for h in sorted(horas))
        else:
            horas_txt = "*Sin reinicios fijos configurados*"
        lineas.append(f"🔹 **{nombre}**")
        lineas.append(f"   • **Reinicios:** {horas_txt}")
        if connect_cmd:
            lineas.append(f"   • **F8:** `{connect_cmd}`")
        lineas.append("")

    return "\n".join(lineas).strip()


async def _actualizar_canal_reinicios(guild: discord.Guild, servidores: dict, id_canal_reinicios: int):
    if not guild:
        return
    canal = guild.get_channel(id_canal_reinicios)
    if not canal:
        for ch in guild.text_channels:
            if "reinicios" in ch.name.lower():
                canal = ch
                break
    if not canal:
        return

    embed = discord.Embed(
        title="⏰ Reinicios Automáticos FiveM",
        description=_formatear_tabla_reinicios(servidores),
        color=discord.Color.blue(),
    )
    embed.set_footer(text="CharletaBot • Actualizado automáticamente")

    try:
        mensaje_bot = None
        async for msg in canal.history(limit=15):
            if msg.author.id == guild.me.id:
                mensaje_bot = msg
                break
        if mensaje_bot:
            await mensaje_bot.edit(content=None, embed=embed)
        else:
            await canal.send(embed=embed)
    except Exception as e:
        print(f"⚠️ No se pudo actualizar #reinicios-fivem: {e}")


def _es_canal_ia(channel: discord.abc.GuildChannel) -> bool:
    if not isinstance(channel, discord.TextChannel):
        return False
    nombre = channel.name.lower()
    if "ᴄʜᴀᴛ-ɪᴀ" in nombre or "chat-ia" in nombre:
        return True
    if channel.category and "inteligencia artificial" in channel.category.name.lower():
        if "ɢᴜɪᴀ" not in nombre and "guia" not in nombre and "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ" not in nombre and "solicitudes" not in nombre:
            return True
    return False


def _buscar_canal_ia(guild: discord.Guild):
    for ch in guild.text_channels:
        if _es_canal_ia(ch):
            return ch
    return None


def _buscar_rol_ia(guild: discord.Guild):
    for rol in guild.roles:
        if rol.name == NOMBRE_ROL_IA or "ia" == rol.name.strip().lower():
            return rol
    return None


# ==============================================================================
# VISTAS PERSISTENTES (BOTON EN RANGOS Y APROBAR/RECHAZAR SOLICITUDES)
# ==============================================================================

class VistaAprobacionIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_solicitante_id(self, interaction: discord.Interaction) -> int | None:
        if not interaction.message or not interaction.message.embeds:
            return None
        emb = interaction.message.embeds[0]
        if emb.footer and emb.footer.text:
            m = re.search(r"ID:\s*(\d+)", emb.footer.text)
            if m:
                return int(m.group(1))
        for field in emb.fields:
            m = re.search(r"(\d{17,20})", str(field.value))
            if m:
                return int(m.group(1))
        return None

    @discord.ui.button(
        label="Aceptar",
        style=discord.ButtonStyle.success,
        emoji="✅",
        custom_id="charleta_ia_aprobar_btn",
    )
    async def boton_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA:
            await interaction.response.send_message(
                "❌ Solo los responsables autorizados pueden aprobar solicitudes de IA.",
                ephemeral=True,
            )
            return

        guild = interaction.guild
        solicitante_id = self._extraer_solicitante_id(interaction)
        if not guild or not solicitante_id:
            await interaction.response.send_message(
                "⚠️ No se pudo identificar al usuario de esta solicitud.",
                ephemeral=True,
            )
            return

        miembro = guild.get_member(solicitante_id)
        if not miembro:
            try:
                miembro = await guild.fetch_member(solicitante_id)
            except Exception:
                miembro = None

        rol_ia = _buscar_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(
                name=NOMBRE_ROL_IA,
                color=discord.Color.from_rgb(88, 101, 242),
                reason="Rol de acceso a Inteligencia Artificial",
            )

        if miembro:
            try:
                await miembro.add_roles(rol_ia, reason=f"Aprobado por {interaction.user}")
            except Exception as e:
                await interaction.response.send_message(
                    f"⚠️ Error asignando el rol: `{e}`",
                    ephemeral=True,
                )
                return

        solicitudes_pendientes.discard(solicitante_id)

        emb = interaction.message.embeds[0]
        emb.color = discord.Color.green()
        emb.add_field(
            name="Estado",
            value=f"✅ **Aprobado por {interaction.user.mention}**",
            inline=False,
        )

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=emb, view=self)

        if miembro:
            try:
                canal_ia = _buscar_canal_ia(guild)
                mencion_canal = canal_ia.mention if canal_ia else "el canal de IA"
                await miembro.send(
                    f"✅ Tu solicitud para usar **Charleta IA** en **{guild.name}** ha sido aprobada por **{interaction.user.display_name}**. Ya puedes entrar en {mencion_canal}."
                )
            except Exception:
                pass

    @discord.ui.button(
        label="Rechazar",
        style=discord.ButtonStyle.danger,
        emoji="❌",
        custom_id="charleta_ia_rechazar_btn",
    )
    async def boton_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA:
            await interaction.response.send_message(
                "❌ Solo los responsables autorizados pueden rechazar solicitudes de IA.",
                ephemeral=True,
            )
            return

        solicitante_id = self._extraer_solicitante_id(interaction)
        if solicitante_id:
            solicitudes_pendientes.discard(solicitante_id)

        emb = interaction.message.embeds[0]
        emb.color = discord.Color.red()
        emb.add_field(
            name="Estado",
            value=f"❌ **Rechazado por {interaction.user.mention}**",
            inline=False,
        )

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=emb, view=self)


class VistaSolicitarRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Solicitar / Quitar acceso IA",
        style=discord.ButtonStyle.primary,
        emoji="🤖",
        custom_id="charleta_ia_solicitar_rol_btn",
    )
    async def boton_solicitar(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        miembro = interaction.user
        if not guild or not isinstance(miembro, discord.Member):
            return

        rol_ia = _buscar_rol_ia(guild)
        if rol_ia and rol_ia in miembro.roles:
            try:
                await miembro.remove_roles(rol_ia, reason="Usuario se quitó el acceso IA")
                await interaction.response.send_message(
                    f"🔕 Se te ha quitado el rol **{rol_ia.name}**. Si quieres volver a entrar más adelante, pulsa el botón de nuevo para solicitarlo.",
                    ephemeral=True,
                )
            except Exception as e:
                await interaction.response.send_message(f"⚠️ No pude quitarte el rol: `{e}`", ephemeral=True)
            return

        if miembro.id in solicitudes_pendientes:
            await interaction.response.send_message(
                "⏳ Ya tienes una solicitud pendiente de revisión. Espera a que la acepten o rechacen.",
                ephemeral=True,
            )
            return

        canal_solicitudes = None
        for ch in guild.text_channels:
            if "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name.lower() or "solicitudes-ia" in ch.name.lower():
                canal_solicitudes = ch
                break

        if not canal_solicitudes:
            await interaction.response.send_message(
                "⚠️ El canal privado de solicitudes aún no está configurado. Avisa a un administrador para que ejecute `!rolia`.",
                ephemeral=True,
            )
            return

        solicitudes_pendientes.add(miembro.id)

        emb = discord.Embed(
            title="📩 Nueva Solicitud de Acceso a IA",
            description=f"El usuario {miembro.mention} (`{miembro.name}`) solicita acceso a la categoría de **Inteligencia Artificial**.",
            color=discord.Color.blurple(),
            timestamp=datetime.datetime.now(ZONA_ESPANA),
        )
        emb.set_thumbnail(url=miembro.display_avatar.url)
        emb.add_field(name="Usuario", value=f"{miembro.mention}", inline=True)
        emb.add_field(name="ID", value=f"`{miembro.id}`", inline=True)
        emb.set_footer(text=f"ID: {miembro.id}")

        await canal_solicitudes.send(embed=emb, view=VistaAprobacionIA())
        await interaction.response.send_message(
            "📩 **Solicitud enviada.** Te avisaré en cuanto sea revisada.",
            ephemeral=True,
        )


# ==============================================================================
# REGISTRO PRINCIPAL DEL MODULO EN EL BOT
# ==============================================================================

def registrar_ia(bot: commands.Bot, **kwargs):
    servidores_fallback = kwargs.get("servidores") or kwargs.get("SERVIDORES_FIVEM") or {}
    juegos_fallback = kwargs.get("juegos") or kwargs.get("JUEGOS_CONFIG") or {}
    id_canal_rangos = kwargs.get("id_canal_rangos") or ID_CANAL_RANGOS_DEFAULT
    id_canal_reinicios = kwargs.get("id_canal_reinicios") or ID_CANAL_REINICIOS_DEFAULT

    # Registrar vistas persistentes al arrancar para que los botones no caduquen tras reinicios
    async def _registrar_vistas_persistentes():
        await bot.wait_until_ready()
        bot.add_view(VistaSolicitarRolIA())
        bot.add_view(VistaAprobacionIA())

    bot.loop.create_task(_registrar_vistas_persistentes())

    # --------------------------------------------------------------------------
    # COMANDO: !canalesia crear / borrar
    # --------------------------------------------------------------------------
    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx: commands.Context, accion: str = "crear"):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild
        accion = accion.lower().strip()

        if accion == "borrar":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if not cat:
                aviso = await ctx.send("⚠️ No existe la categoría de IA.")
                await asyncio.sleep(5)
                await aviso.delete()
                return
            for ch in list(cat.channels):
                try:
                    await ch.delete(reason="Borrado de canales IA")
                except Exception:
                    pass
            try:
                await cat.delete(reason="Borrado de categoría IA")
            except Exception:
                pass
            aviso = await ctx.send("🗑️ Categoría y canales de IA eliminados.")
            await asyncio.sleep(5)
            await aviso.delete()
            return

        if accion != "crear":
            aviso = await ctx.send("⚠️ Usa `!canalesia crear` o `!canalesia borrar`.")
            await asyncio.sleep(5)
            await aviso.delete()
            return

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        overwrites_guia = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True),
        }
        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
            embed_guia = discord.Embed(
                title="📖 Guía de uso — Charleta IA",
                description=(
                    "Bienvenido al canal de **Inteligencia Artificial** del servidor.\n\n"
                    "**¿Qué puedes hacer aquí?**\n"
                    "• Escribir directamente cualquier pregunta general, duda o pasar una captura de pantalla para que la analice.\n"
                    "• Consultar información de los servidores de FiveM (`ip`, jugadores, horarios de reinicio).\n"
                    "• Pedir avisos para buscar gente a juegos (`Valorant`, `LoL`, `FiveM`, `Fortnite`, `REPO`, `Minecraft`, etc.).\n"
                    "• *(Solo Admins)* Añadir o editar servidores de FiveM, configurar sus horas de reinicio y actualizar `#reinicios-fivem` hablando natural."
                ),
                color=discord.Color.blurple(),
            )
            await canal_guia.send(embed=embed_guia)

        canal_chat = _buscar_canal_ia(guild)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)

        aviso = await ctx.send(f"✅ Categoría de IA lista en {canal_chat.mention}.")
        await asyncio.sleep(6)
        await aviso.delete()

    # --------------------------------------------------------------------------
    # COMANDO: !rolia (Crea rol 🤖 IA, cierra categoría, crea canal solicitudes y botón en #rangos)
    # --------------------------------------------------------------------------
    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild

        # 1. Crear o recuperar rol 🤖 IA
        rol_ia = _buscar_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(
                name=NOMBRE_ROL_IA,
                color=discord.Color.from_rgb(88, 101, 242),
                reason="Rol de acceso exclusivo a Inteligencia Artificial",
            )

        # 2. Asegurar categoría de IA
        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        # Permisos base de la categoría (solo ven quienes tengan rol 🤖 IA o admins autorizados)
        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True),
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_cat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        await cat.edit(overwrites=overwrites_cat)

        # Ajustar permisos de guía (solo lectura) y chat
        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if canal_guia:
            ow_guia = dict(overwrites_cat)
            ow_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
            await canal_guia.edit(overwrites=ow_guia)

        canal_chat = _buscar_canal_ia(guild)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat, overwrites=overwrites_cat)
        else:
            await canal_chat.edit(overwrites=overwrites_cat)

        # 3. Crear canal privado de solicitudes (SOLO visible para las 2 IDs autorizadas y el bot)
        overwrites_solicitudes = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, read_message_history=True),
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if not m:
                try:
                    m = await guild.fetch_member(uid)
                except Exception:
                    m = None
            if m:
                overwrites_solicitudes[m] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                )

        canal_sol = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(
                NOMBRE_CANAL_SOLICITUDES_IA,
                category=cat,
                overwrites=overwrites_solicitudes,
            )
        else:
            await canal_sol.edit(overwrites=overwrites_solicitudes)

        # 4. Publicar tarjeta con botón permanente en #rangos
        canal_rangos = guild.get_channel(id_canal_rangos)
        if not canal_rangos:
            for ch in guild.text_channels:
                if "rangos" in ch.name.lower():
                    canal_rangos = ch
                    break

        if canal_rangos:
            embed_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    "Pulsa el botón de abajo para **solicitar acceso** a la categoría y chat de Inteligencia Artificial "
                    "(o para quitarte el rol si ya lo tienes).\n\n"
                    "🔒 *Las solicitudes son revisadas manualmente por los administradores.*"
                ),
                color=discord.Color.from_rgb(88, 101, 242),
            )
            await canal_rangos.send(embed=embed_rango, view=VistaSolicitarRolIA())

        aviso = await ctx.send(
            f"✅ Sistema de rol IA configurado: rol **{rol_ia.name}** creado, categoría privada, canal {canal_sol.mention} blindado y botón publicado en {canal_rangos.mention if canal_rangos else '#rangos'}."
        )
        await asyncio.sleep(8)
        await aviso.delete()

    # --------------------------------------------------------------------------
    # HERRAMIENTAS DE ACCION PARA GEMINI (Function Calling)
    # --------------------------------------------------------------------------
    def _construir_herramientas():
        return [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name="consultar_servidores_fivem",
                        description="Devuelve la lista de servidores de FiveM configurados en este Discord con su comando connect, enlace cfx.re y horarios de reinicio.",
                        parameters=types.Schema(type=types.Type.OBJECT, properties={}),
                    ),
                    types.FunctionDeclaration(
                        name="guardar_servidor_fivem",
                        description="Añade un servidor nuevo de FiveM o actualiza los datos/reinicios de uno existente en ip, !estado y #reinicios-fivem. Solo funciona si el usuario es Administrador.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "nombre": types.Schema(type=types.Type.STRING, description="Nombre del servidor, ej. FamilyRP"),
                                "enlace_o_connect": types.Schema(type=types.Type.STRING, description="Enlace https://cfx.re/join/xxxxx o dominio/IP connect, ej. https://cfx.re/join/mlr53a"),
                                "reinicios": types.Schema(
                                    type=types.Type.ARRAY,
                                    items=types.Schema(type=types.Type.STRING),
                                    description="Lista de horas de reinicio en formato HH:MM hora España, ej. ['04:00', '12:00', '20:00']",
                                ),
                            },
                            required=["nombre"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="eliminar_servidor_fivem",
                        description="Elimina un servidor de FiveM de la lista de ip y actualiza #reinicios-fivem. Solo Admins.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "nombre": types.Schema(type=types.Type.STRING, description="Nombre exacto del servidor a eliminar"),
                            },
                            required=["nombre"],
                        ),
                    ),
                    types.FunctionDeclaration(
                        name="avisar_para_jugar",
                        description="Lanza un aviso en el canal del juego indicado mencionando su rol para buscar gente.",
                        parameters=types.Schema(
                            type=types.Type.OBJECT,
                            properties={
                                "juego": types.Schema(type=types.Type.STRING, description="Nombre del juego (Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, etc.)"),
                                "nota": types.Schema(type=types.Type.STRING, description="Mensaje o detalle opcional, ej. faltan 2"),
                            },
                            required=["juego"],
                        ),
                    ),
                ]
            )
        ]

    async def _ejecutar_herramienta(nombre_fn: str, args: dict, message: discord.Message) -> str:
        servidores = _obtener_servidores_vivos(servidores_fallback)
        juegos = _obtener_juegos_vivos(juegos_fallback)
        es_admin = isinstance(message.author, discord.Member) and message.author.guild_permissions.administrator

        if nombre_fn == "consultar_servidores_fivem":
            if not servidores:
                return "No hay servidores configurados ahora mismo."
            resumen = []
            for nom, info in servidores.items():
                rein = ", ".join(info.get("reinicios") or []) or "sin reinicios fijos"
                resumen.append(
                    f"- {nom}: connect=`{info.get('connect', '')}` | url=`{info.get('url', '')}` | cfx_id=`{info.get('cfx_id', '')}` | reinicios={rein}"
                )
            return "\n".join(resumen)

        if nombre_fn == "guardar_servidor_fivem":
            if not es_admin:
                return "Permiso denegado: solo los administradores pueden añadir o editar servidores."

            nombre = (args.get("nombre") or "").strip()
            if not nombre:
                return "Falta el nombre del servidor."

            # Buscar si ya existe ignorando mayúsculas
            clave_existente = None
            for k in servidores:
                if k.lower() == nombre.lower():
                    clave_existente = k
                    break
            clave_final = clave_existente or nombre
            datos_previos = dict(servidores.get(clave_final, {}))

            raw_link = (args.get("enlace_o_connect") or "").strip()
            cfx_id = datos_previos.get("cfx_id", "")
            url_final = datos_previos.get("url") or datos_previos.get("url_join") or ""
            connect_final = datos_previos.get("connect", "")

            if raw_link:
                limpio = re.sub(r"^connect\s+", "", raw_link, flags=re.IGNORECASE).strip()
                m_cfx = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", limpio, flags=re.IGNORECASE)
                if m_cfx:
                    cfx_id = m_cfx.group(1)
                    url_final = f"https://cfx.re/join/{cfx_id}"
                    connect_final = f"connect cfx.re/join/{cfx_id}"
                elif limpio.startswith("http://") or limpio.startswith("https://"):
                    url_final = limpio
                    dominio = re.sub(r"^https?://", "", limpio).rstrip("/")
                    connect_final = f"connect {dominio}"
                else:
                    if re.fullmatch(r"[a-zA-Z0-9]{5,8}", limpio) and "." not in limpio:
                        cfx_id = limpio
                        url_final = f"https://cfx.re/join/{cfx_id}"
                        connect_final = f"connect cfx.re/join/{cfx_id}"
                    else:
                        connect_final = f"connect {limpio}"
                        url_final = f"https://{limpio}" if not limpio.startswith("http") else limpio

            if not url_final:
                url_final = "https://servers.fivem.net/"
            if not connect_final:
                connect_final = f"connect {url_final}"

            reinicios_nuevos = args.get("reinicios")
            if isinstance(reinicios_nuevos, list) and len(reinicios_nuevos) > 0:
                reinicios_final = [str(h).strip() for h in reinicios_nuevos if str(h).strip()]
            else:
                reinicios_final = datos_previos.get("reinicios", [])

            servidores[clave_final] = {
                "cfx_id": cfx_id,
                "url": url_final,
                "url_join": url_final,
                "connect": connect_final,
                "reinicios": reinicios_final,
                "logo": datos_previos.get("logo", None),
            }

            await _actualizar_canal_reinicios(message.guild, servidores, id_canal_reinicios)

            return (
                f"Servidor '{clave_final}' guardado correctamente. "
                f"connect='{connect_final}', url='{url_final}', cfx_id='{cfx_id}', "
                f"reinicios={reinicios_final}. También se ha actualizado #reinicios-fivem."
            )

        if nombre_fn == "eliminar_servidor_fivem":
            if not es_admin:
                return "Permiso denegado: solo los administradores pueden eliminar servidores."
            nombre = (args.get("nombre") or "").strip()
            clave_borrar = None
            for k in servidores:
                if k.lower() == nombre.lower():
                    clave_borrar = k
                    break
            if not clave_borrar:
                return f"No encontré ningún servidor llamado '{nombre}'."
            del servidores[clave_borrar]
            await _actualizar_canal_reinicios(message.guild, servidores, id_canal_reinicios)
            return f"Servidor '{clave_borrar}' eliminado y canal #reinicios-fivem actualizado."

        if nombre_fn == "avisar_para_jugar":
            juego_req = (args.get("juego") or "").strip().lower()
            nota = (args.get("nota") or "").strip()
            if not juegos:
                return "No tengo cargada la configuración de juegos en este momento."

            juego_encontrado = None
            cfg_juego = None
            for nom_j, cfg in juegos.items():
                aliases = [nom_j.lower()] + [a.lower() for a in cfg.get("aliases", [])]
                if juego_req in aliases or any(juego_req in a for a in aliases):
                    juego_encontrado = nom_j
                    cfg_juego = cfg
                    break

            if not juego_encontrado or not cfg_juego:
                return f"No encontré el juego '{args.get('juego')}'. Juegos disponibles: {', '.join(juegos.keys())}."

            canal_dest = message.guild.get_channel(cfg_juego.get("canal_id"))
            rol_dest = message.guild.get_role(cfg_juego.get("rol_id"))
            if not canal_dest:
                return f"No encuentro el canal configurado para {juego_encontrado}."

            embed = discord.Embed(
                title=f"🎮 ¡Buscando gente para {juego_encontrado}!",
                description=(
                    f"{message.author.mention} está buscando gente para echar unas partidas a **{juego_encontrado}**."
                    + (f"\n📝 **Nota:** {nota}" if nota else "")
                ),
                color=discord.Color.green(),
            )
            mencion_rol = rol_dest.mention if rol_dest else f"**@{juego_encontrado}**"
            await canal_dest.send(content=mencion_rol, embed=embed)
            return f"Aviso enviado correctamente en {canal_dest.mention} mencionando a {juego_encontrado}."

        return "Herramienta desconocida."

    # --------------------------------------------------------------------------
    # ESCUCHA DE MENSAJES EN #🤖┆ᴄʜᴀᴛ-ɪᴀ (TEXTO + IMAGENES)
    # --------------------------------------------------------------------------
    @bot.listen("on_message")
    async def ia_on_message(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        # Ignorar comandos clásicos con prefijo !
        contenido = (message.content or "").strip()
        if contenido.startswith("!"):
            return

        en_canal_ia = _es_canal_ia(message.channel)
        invocado_fuera = (
            not en_canal_ia
            and (
                contenido.lower().startswith("charleta ")
                or contenido.lower() == "charleta"
                or (bot.user and bot.user in message.mentions)
            )
        )

        # Si intentan invocar la IA fuera de su canal dedicado, avisar y borrar
        if invocado_fuera:
            canal_ia = _buscar_canal_ia(message.guild)
            if canal_ia:
                try:
                    await message.delete()
                except Exception:
                    pass
                aviso = await message.channel.send(
                    f"🤖 {message.author.mention}, usa {canal_ia.mention} para hablar con la IA."
                )
                await asyncio.sleep(5)
                try:
                    await aviso.delete()
                except Exception:
                    pass
            return

        if not en_canal_ia:
            return

        # Verificar que haya texto o al menos una imagen adjunta
        imagenes_adjuntas = [
            att for att in message.attachments
            if (att.content_type and att.content_type.startswith("image/"))
            or att.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
        ]
        if not contenido and not imagenes_adjuntas:
            return

        cliente = _obtener_cliente_gemini()
        if not cliente:
            await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en las variables de entorno de Render.")
            return

        # Limpiar posible prefijo "charleta" o mención al bot si lo escribieron dentro del canal
        texto_usuario = contenido
        if bot.user:
            texto_usuario = texto_usuario.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        texto_usuario = re.sub(r"^charleta[\s,:-]*", "", texto_usuario, flags=re.IGNORECASE).strip()
        if not texto_usuario and imagenes_adjuntas:
            texto_usuario = "Analiza esta imagen y dime qué contiene o si hay horarios/datos relevantes."

        # Construir partes multimodales (texto + imágenes si hay)
        partes_usuario = [types.Part.from_text(text=texto_usuario)]
        for att in imagenes_adjuntas[:3]:
            try:
                img_bytes = await att.read()
                mime = att.content_type or "image/png"
                partes_usuario.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))
            except Exception as e:
                print(f"⚠️ Error leyendo imagen adjunta: {e}")

        servidores_actuales = _obtener_servidores_vivos(servidores_fallback)
        lista_servs_txt = ", ".join(servidores_actuales.keys()) if servidores_actuales else "ninguno"

        instrucciones_sistema = (
            "Eres CharletaBot, la IA integrada en el servidor de Discord 'CHARLETA'. "
            "Tu tono es natural, directo, cercano y resolutivo en español de España (sin ser un payaso ni sonar a robot corporativo). "
            "Respondes a cualquier pregunta general de forma clara y concisa, y además ejecutas acciones reales en el servidor cuando te lo piden.\n\n"
            "CONOCIMIENTO DEL SERVIDOR:\n"
            f"- Servidores FiveM actuales en memoria: {lista_servs_txt}.\n"
            "- Comando 'ip': muestra un desplegable con los servidores FiveM, su comando 'connect' para F8, jugadores en vivo y botón para entrar.\n"
            "- Comando '!estado': muestra jugadores conectados y cola en vivo de los servidores.\n"
            "- Comando '!reinicios': muestra la cuenta atrás para los reinicios en hora española.\n"
            "- Comando 'jugar': avisa al rol de un juego en su canal dedicado.\n\n"
            "REGLAS IMPORTANTES:\n"
            "- Si un administrador te pide añadir un servidor nuevo a FiveM pero NO te ha dado todavía el enlace (cfx.re/join/xxxxx o IP connect), "
            "pregúntale de forma natural por el enlace/código y las horas de reinicio antes de guardarlo (o guárdalo si ya te dio el enlace y pregúntale si quiere añadir horas de reinicio).\n"
            "- Si el usuario sube una imagen con horarios de reinicio o datos de un servidor y pide configurarlo, extrae los datos de la imagen y usa 'guardar_servidor_fivem'.\n"
            "- No inventes códigos cfx.re ni enlaces que no te haya dado el usuario o que no estén en la imagen."
        )

        # Recuperar historial corto del usuario en este canal
        clave_hist = (message.channel.id, message.author.id)
        mem = historial_chat.get(clave_hist, [])
        mem.append(types.Content(role="user", parts=partes_usuario))
        if len(mem) > 10:
            mem = mem[-10:]

        config = types.GenerateContentConfig(
            system_instruction=instrucciones_sistema,
            tools=_construir_herramientas(),
            temperature=0.6,
        )

        async with message.channel.typing():
            try:
                response = await asyncio.to_thread(
                    cliente.models.generate_content,
                    model=MODELO_IA,
                    contents=mem,
                    config=config,
                )

                # Bucle de ejecución de herramientas si Gemini solicita alguna
                iteraciones = 0
                while response.function_calls and iteraciones < 3:
                    iteraciones += 1
                    # Añadir la respuesta con function_call al historial
                    if response.candidates and response.candidates[0].content:
                        mem.append(response.candidates[0].content)

                    partes_respuestas_fn = []
                    for fc in response.function_calls:
                        resultado_fn = await _ejecutar_herramienta(fc.name, dict(fc.args or {}), message)
                        partes_respuestas_fn.append(
                            types.Part.from_function_response(
                                name=fc.name,
                                response={"result": resultado_fn},
                            )
                        )

                    mem.append(types.Content(role="user", parts=partes_respuestas_fn))
                    response = await asyncio.to_thread(
                        cliente.models.generate_content,
                        model=MODELO_IA,
                        contents=mem,
                        config=config,
                    )

                texto_final = (response.text or "").strip()
                if not texto_final:
                    texto_final = "Hecho."

                if response.candidates and response.candidates[0].content:
                    mem.append(response.candidates[0].content)
                historial_chat[clave_hist] = mem[-10:]

                # Trocear si supera el límite de Discord (2000 caracteres)
                if len(texto_final) <= 1950:
                    await message.reply(texto_final, mention_author=False)
                else:
                    for i in range(0, len(texto_final), 1950):
                        await message.channel.send(texto_final[i : i + 1950])

            except Exception as e:
                await message.reply(f"⚠️ Error de IA ({type(e).__name__}): `{str(e)[:400]}`", mention_author=False)
