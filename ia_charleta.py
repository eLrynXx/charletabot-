import os
import sys
import re
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import discord
from discord.ext import commands
from google import genai
from google.genai import types

ZONA_ES = ZoneInfo("Europe/Madrid")

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
ADMINS_SOLICITUDES_IA = [1476943581276147743, 933767465580777513]

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖┆ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖┆ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES_IA = "📩┆ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

COLOR_IA = 0x5865F2
COLOR_OK = 0x2ECC71
COLOR_ERR = 0xE74C3C

MODELO_IA = "gemini-3.5-flash-lite"

_historial_canales = {}
_solicitudes_pendientes = set()


def _obtener_main():
    return sys.modules.get("__main__")


def _obtener_servidores():
    main_mod = _obtener_main()
    if main_mod and hasattr(main_mod, "SERVIDORES_FIVEM"):
        return main_mod.SERVIDORES_FIVEM
    return {}


def _obtener_juegos():
    main_mod = _obtener_main()
    if main_mod and hasattr(main_mod, "JUEGOS"):
        return main_mod.JUEGOS
    return {}


def _extraer_datos_enlace_fivem(enlace: str):
    enlace = (enlace or "").strip()
    cfx_id = None
    url_join = None
    connect_cmd = None

    m_cfx = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", enlace, re.IGNORECASE)
    if m_cfx:
        cfx_id = m_cfx.group(1)
        url_join = f"https://cfx.re/join/{cfx_id}"
        connect_cmd = f"connect cfx.re/join/{cfx_id}"
        return cfx_id, url_join, connect_cmd

    if enlace.lower().startswith("connect "):
        host = enlace[8:].strip()
        connect_cmd = f"connect {host}"
        url_join = None
        return None, url_join, connect_cmd

    if enlace.startswith("http://") or enlace.startswith("https://"):
        url_join = enlace
        host = re.sub(r"^https?://", "", enlace).strip("/")
        connect_cmd = f"connect {host}"
        return None, url_join, connect_cmd

    if re.fullmatch(r"[a-zA-Z0-9]{5,8}", enlace):
        cfx_id = enlace
        url_join = f"https://cfx.re/join/{cfx_id}"
        connect_cmd = f"connect cfx.re/join/{cfx_id}"
        return cfx_id, url_join, connect_cmd

    connect_cmd = f"connect {enlace}"
    return None, None, connect_cmd


def _buscar_servidor(nombre: str):
    servidores = _obtener_servidores()
    if not nombre:
        return None, None
    objetivo = nombre.strip().lower()
    for k, v in servidores.items():
        if k.lower() == objetivo:
            return k, v
    for k, v in servidores.items():
        if objetivo in k.lower() or k.lower() in objetivo:
            return k, v
    return None, None


def _es_canal_ia(channel: discord.abc.GuildChannel) -> bool:
    if not channel or not isinstance(channel, discord.TextChannel):
        return False
    nombre = channel.name.lower()
    if "ᴄʜᴀᴛ-ɪᴀ" in nombre or "chat-ia" in nombre:
        return True
    if channel.category and "inteligencia artificial" in channel.category.name.lower():
        if "ɢᴜɪᴀ" not in nombre and "guia" not in nombre and "ꜱᴏʟɪᴄɪᴛᴜᴅ" not in nombre and "solicitud" not in nombre:
            return True
    return False


def _es_admin_servidor(member: discord.Member) -> bool:
    if not member:
        return False
    if member.id in ADMINS_SOLICITUDES_IA:
        return True
    return member.guild_permissions.administrator


async def _actualizar_canal_reinicios(guild: discord.Guild):
    canal = guild.get_channel(CANAL_REINICIOS_ID)
    if not canal or not isinstance(canal, discord.TextChannel):
        return False
    servidores = _obtener_servidores()
    embed = discord.Embed(
        title="🔄 HORARIOS DE REINICIO - FIVEM",
        description="Horarios oficiales de reinicio (Hora peninsular española **Europe/Madrid**):",
        color=0x3498DB,
        timestamp=datetime.datetime.now(ZONA_ES),
    )
    if not servidores:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
    else:
        for nombre, datos in servidores.items():
            horas = datos.get("reinicios") or []
            texto_horas = ", ".join(f"`{h}`" for h in horas) if horas else "*Sin horarios configurados*"
            embed.add_field(name=f"🎮 {nombre}", value=texto_horas, inline=False)
    embed.set_footer(text="CharletaBot • Actualizado automáticamente")

    try:
        async for msg in canal.history(limit=15):
            if msg.author == guild.me and msg.embeds:
                await msg.edit(embed=embed)
                return True
        await canal.send(embed=embed)
        return True
    except Exception:
        return False


def _construir_embed_guia_ia() -> discord.Embed:
    embed = discord.Embed(
        title="📖 GUÍA DE USO — CHARLETA IA",
        description=(
            "En este canal puedes hablar directamente con **CharletaBot IA** sin necesidad de comandos raros.\n"
            "Solo escribe tu mensaje o sube una imagen aquí mismo."
        ),
        color=COLOR_IA,
    )
    embed.add_field(
        name="💬 Consultas generales e imágenes",
        value=(
            "• Pregunta cualquier duda, resúmenes, ideas o ayuda con juegos.\n"
            "• Adjunta una captura (por ejemplo horarios de reinicio o errores) para que la analice."
        ),
        inline=False,
    )
    embed.add_field(
        name="🎮 Órdenes rápidas del servidor",
        value=(
            "• Consultar IP, jugadores o reinicios de FiveM (*«dame la ip de Origen LS»*, *«cuándo reinicia Check point»*).\n"
            "• Buscar gente para jugar (*«avisa a los de Valorant que buscamos gente»*).\n"
            "• *(Admins)* Añadir servidores a `ip`, editar reinicios y actualizar `#reinicios-fivem`."
        ),
        inline=False,
    )
    return embed


class VistaBotonSolicitudIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="🤖 Solicitar / Quitar acceso IA",
        style=discord.ButtonStyle.primary,
        custom_id="charleta_ia_solicitar_rol",
    )
    async def boton_solicitar(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol_ia:
            await interaction.response.send_message(
                "⚠️ El rol de IA aún no está creado. Un administrador debe ejecutar `!rolia`.",
                ephemeral=True,
            )
            return

        if rol_ia in member.roles:
            try:
                await member.remove_roles(rol_ia, reason="Usuario se quitó el rol de IA")
                await interaction.response.send_message(
                    f"✅ Se te ha quitado el rol **{NOMBRE_ROL_IA}**.",
                    ephemeral=True,
                )
            except Exception as e:
                await interaction.response.send_message(f"❌ No pude quitarte el rol: {e}", ephemeral=True)
            return

        clave_pendiente = (guild.id, member.id)
        if clave_pendiente in _solicitudes_pendientes:
            await interaction.response.send_message(
                "⏳ Ya tienes una solicitud pendiente de revisión.",
                ephemeral=True,
            )
            return

        canal_solicitudes = discord.utils.get(guild.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_solicitudes:
            await interaction.response.send_message(
                "⚠️ No se encontró el canal de solicitudes. Avisa a un administrador para que ejecute `!rolia`.",
                ephemeral=True,
            )
            return

        _solicitudes_pendientes.add(clave_pendiente)
        embed = discord.Embed(
            title="📩 Nueva solicitud de acceso a IA",
            description=f"El usuario {member.mention} (`{member.name}`) solicita el rol **{NOMBRE_ROL_IA}**.",
            color=COLOR_IA,
            timestamp=datetime.datetime.now(ZONA_ES),
        )
        embed.add_field(name="ID de usuario", value=f"`{member.id}`", inline=True)
        if member.display_avatar:
            embed.set_thumbnail(url=member.display_avatar.url)

        vista_admin = VistaAprobarSolicitudIA(user_id=member.id)
        await canal_solicitudes.send(embed=embed, view=vista_admin)
        await interaction.response.send_message(
            "📩 Solicitud enviada. Cuando la revisen recibirás acceso a la categoría de IA.",
            ephemeral=True,
        )


class VistaAprobarSolicitudIA(discord.ui.View):
    def __init__(self, user_id: int = 0):
        super().__init__(timeout=None)
        self.user_id = user_id

    def _extraer_user_id(self, interaction: discord.Interaction) -> int:
        if self.user_id:
            return self.user_id
        if interaction.message and interaction.message.embeds:
            for field in interaction.message.embeds[0].fields:
                if "ID" in field.name:
                    digs = re.sub(r"\D", "", field.value)
                    if digs:
                        return int(digs)
        return 0

    @discord.ui.button(
        label="✅ Aceptar",
        style=discord.ButtonStyle.success,
        custom_id="charleta_ia_aprobar_btn",
    )
    async def boton_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("⛔ No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return

        guild = interaction.guild
        uid = self._extraer_user_id(interaction)
        _solicitudes_pendientes.discard((guild.id, uid))

        member = guild.get_member(uid)
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        if not member:
            await interaction.response.send_message("⚠️ El usuario ya no está en el servidor.", ephemeral=True)
            return
        if not rol_ia:
            await interaction.response.send_message("⚠️ No existe el rol de IA.", ephemeral=True)
            return

        await member.add_roles(rol_ia, reason=f"Aprobado por {interaction.user}")

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        embed.color = COLOR_OK
        embed.add_field(name="Estado", value=f"✅ **Aprobado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=embed, view=self)

        try:
            await member.send(f"✅ Tu solicitud para acceder a **{NOMBRE_CATEGORIA_IA}** en **{guild.name}** ha sido aprobada.")
        except Exception:
            pass

    @discord.ui.button(
        label="❌ Rechazar",
        style=discord.ButtonStyle.danger,
        custom_id="charleta_ia_rechazar_btn",
    )
    async def boton_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("⛔ No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return

        guild = interaction.guild
        uid = self._extraer_user_id(interaction)
        _solicitudes_pendientes.discard((guild.id, uid))

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        embed.color = COLOR_ERR
        embed.add_field(name="Estado", value=f"❌ **Rechazado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=embed, view=self)


def _ejecutar_herramienta(nombre_fn: str, args: dict, member: discord.Member, guild: discord.Guild):
    servidores = _obtener_servidores()
    es_admin = _es_admin_servidor(member)

    if nombre_fn == "consultar_servidor_fivem":
        nombre = args.get("nombre_servidor", "")
        clave, datos = _buscar_servidor(nombre)
        if not clave:
            disponibles = ", ".join(servidores.keys()) if servidores else "ninguno"
            return {"ok": False, "mensaje": f"No encontré ese servidor. Disponibles: {disponibles}"}
        return {
            "ok": True,
            "servidor": clave,
            "connect": datos.get("connect"),
            "url_join": datos.get("url_join"),
            "cfx_id": datos.get("cfx_id"),
            "reinicios": datos.get("reinicios", []),
        }

    if nombre_fn == "listar_servidores_fivem":
        resumen = {}
        for k, v in servidores.items():
            resumen[k] = {
                "connect": v.get("connect"),
                "url_join": v.get("url_join"),
                "reinicios": v.get("reinicios", []),
            }
        return {"ok": True, "servidores": resumen}

    if nombre_fn == "consultar_reinicios":
        ahora = datetime.datetime.now(ZONA_ES)
        info = {}
        for k, v in servidores.items():
            info[k] = v.get("reinicios", [])
        return {
            "ok": True,
            "hora_actual_madrid": ahora.strftime("%H:%M"),
            "reinicios_por_servidor": info,
        }

    if nombre_fn == "anadir_o_editar_servidor_fivem":
        if not es_admin:
            return {"ok": False, "mensaje": "Permiso denegado: solo administradores pueden añadir o editar servidores."}
        nombre = (args.get("nombre_servidor") or "").strip()
        enlace = (args.get("enlace_o_connect") or "").strip()
        horas = args.get("horas_reinicio") or []

        if not nombre:
            return {"ok": False, "mensaje": "Falta el nombre del servidor."}

        clave_existente, datos_existentes = _buscar_servidor(nombre)
        clave_final = clave_existente or nombre

        if enlace:
            cfx_id, url_join, connect_cmd = _extraer_datos_enlace_fivem(enlace)
        elif datos_existentes:
            cfx_id = datos_existentes.get("cfx_id")
            url_join = datos_existentes.get("url_join")
            connect_cmd = datos_existentes.get("connect")
        else:
            return {
                "ok": False,
                "mensaje": "Falta el enlace cfx.re/join/... o el comando connect para poder dar de alta el servidor.",
            }

        horas_limpias = []
        for h in horas:
            m = re.search(r"(\d{1,2}:\d{2})", str(h))
            if m:
                partes = m.group(1).split(":")
                horas_limpias.append(f"{int(partes[0]):02d}:{int(partes[1]):02d}")
        if not horas_limpias and datos_existentes:
            horas_limpias = datos_existentes.get("reinicios", [])

        servidores[clave_final] = {
            "cfx_id": cfx_id,
            "url_join": url_join,
            "connect": connect_cmd,
            "reinicios": horas_limpias,
            "logo": datos_existentes.get("logo") if datos_existentes else None,
        }
        return {
            "ok": True,
            "accion": "guardado",
            "servidor": clave_final,
            "connect": connect_cmd,
            "url_join": url_join,
            "cfx_id": cfx_id,
            "reinicios": horas_limpias,
            "actualizar_canal_reinicios": True,
        }

    if nombre_fn == "eliminar_servidor_fivem":
        if not es_admin:
            return {"ok": False, "mensaje": "Permiso denegado: solo administradores."}
        nombre = (args.get("nombre_servidor") or "").strip()
        clave, _ = _buscar_servidor(nombre)
        if not clave:
            return {"ok": False, "mensaje": f"No existe ningún servidor llamado '{nombre}'."}
        del servidores[clave]
        return {"ok": True, "eliminado": clave, "actualizar_canal_reinicios": True}

    return {"ok": False, "mensaje": "Herramienta no reconocida."}


def _construir_declaraciones_tools():
    return [
        types.FunctionDeclaration(
            name="consultar_servidor_fivem",
            description="Obtiene el connect, enlace y reinicios de un servidor de FiveM configurado en el bot (Oryzon RP, Check point, Origen LS, etc.).",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor de FiveM"),
                },
                required=["nombre_servidor"],
            ),
        ),
        types.FunctionDeclaration(
            name="listar_servidores_fivem",
            description="Lista todos los servidores de FiveM configurados actualmente en el comando ip con sus connect y horarios de reinicio.",
            parameters=types.Schema(type=types.Type.OBJECT, properties={}),
        ),
        types.FunctionDeclaration(
            name="consultar_reinicios",
            description="Consulta la hora actual en España (Europe/Madrid) y todos los horarios de reinicio de los servidores de FiveM.",
            parameters=types.Schema(type=types.Type.OBJECT, properties={}),
        ),
        types.FunctionDeclaration(
            name="anadir_o_editar_servidor_fivem",
            description="Añade un servidor nuevo o actualiza su enlace/connect y horas de reinicio en la lista del comando ip y en #reinicios-fivem (solo admins).",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre exacto del servidor"),
                    "enlace_o_connect": types.Schema(type=types.Type.STRING, description="Enlace cfx.re/join/... o comando connect ..."),
                    "horas_reinicio": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING),
                        description="Lista de horas en formato HH:MM (ej. ['08:00', '16:00'])",
                    ),
                },
                required=["nombre_servidor"],
            ),
        ),
        types.FunctionDeclaration(
            name="eliminar_servidor_fivem",
            description="Elimina un servidor de FiveM de la lista del comando ip y de #reinicios-fivem (solo admins).",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor a eliminar"),
                },
                required=["nombre_servidor"],
            ),
        ),
    ]


async def _procesar_mensaje_ia(message: discord.Message):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")
        return

    client = genai.Client(api_key=api_key)
    servidores_actuales = list(_obtener_servidores().keys())
    juegos_actuales = list(_obtener_juegos().keys())

    instruccion_sistema = (
        "Eres la IA integrada de CharletaBot en el servidor de Discord 'CHARLETA⭐'. "
        "Hablas en español natural, directo y cercano, sin parecer un robot ni pasarte de colegueo. "
        "Respondes tanto a preguntas generales de cualquier tema como a peticiones y dudas sobre este servidor de Discord. "
        f"Servidores de FiveM configurados actualmente en el comando 'ip': {', '.join(servidores_actuales) if servidores_actuales else 'ninguno'}. "
        f"Juegos configurados en el comando 'jugar': {', '.join(juegos_actuales) if juegos_actuales else 'Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us'}. "
        "Cómo funcionan los comandos del servidor por si te preguntan: "
        "- 'ip': abre un desplegable con los servidores de FiveM, muestra su estado en vivo, jugadores conectados, comando connect para F8 y botón verde para entrar directo. "
        "- '!estado': muestra jugadores conectados y cola en vivo de los servidores. "
        "- '!reinicios': muestra la cuenta atrás para el próximo reinicio en hora española. "
        "- 'jugar [juego]': menciona al rol de ese juego en su canal para buscar gente (con cooldown de 1m30s por usuario y 10m tras 2 avisos). "
        "- Cuevas de voz: al entrar en 'Crear cueva' se crea una sala privada temporal con botones para cambiar nombre, límite o cerrarla. "
        "Si un administrador te pide añadir o configurar un servidor nuevo pero NO te ha pasado todavía el enlace (cfx.re/join/... o connect) o las horas de reinicio, pregúntaselo de forma natural y breve antes de inventar nada. "
        "Si el usuario adjunta una imagen (por ejemplo horarios de reinicio), léela y extrae los datos directamente."
    )

    partes_usuario = []
    texto = (message.content or "").strip()
    if texto:
        partes_usuario.append(texto)

    for adj in message.attachments:
        if adj.content_type and adj.content_type.startswith("image/"):
            try:
                img_bytes = await adj.read()
                partes_usuario.append(types.Part.from_bytes(data=img_bytes, mime_type=adj.content_type))
            except Exception:
                pass

    if not partes_usuario:
        return

    canal_id = message.channel.id
    historial = _historial_canales.setdefault(canal_id, [])
    historial.append(types.Content(role="user", parts=[types.Part.from_text(text=texto) if isinstance(p, str) else p for p in partes_usuario]))
    if len(historial) > 12:
        historial[:] = historial[-12:]

    config = types.GenerateContentConfig(
        system_instruction=instruccion_sistema,
        tools=[types.Tool(function_declarations=_construir_declaraciones_tools())],
        temperature=0.4,
    )

    try:
        resp = await asyncio.to_thread(
            client.models.generate_content,
            model=MODELO_IA,
            contents=historial,
            config=config,
        )

        necesita_actualizar_reinicios = False

        while resp.function_calls:
            historial.append(resp.candidates[0].content)
            respuestas_fn = []
            for fc in resp.function_calls:
                resultado = _ejecutar_herramienta(fc.name, dict(fc.args or {}), message.author, message.guild)
                if resultado.get("actualizar_canal_reinicios"):
                    necesita_actualizar_reinicios = True
                respuestas_fn.append(
                    types.Part.from_function_response(
                        name=fc.name,
                        response=resultado,
                    )
                )
            historial.append(types.Content(role="user", parts=respuestas_fn))
            resp = await asyncio.to_thread(
                client.models.generate_content,
                model=MODELO_IA,
                contents=historial,
                config=config,
            )

        if necesita_actualizar_reinicios and message.guild:
            await _actualizar_canal_reinicios(message.guild)

        texto_final = (resp.text or "Listo.").strip()
        historial.append(types.Content(role="model", parts=[types.Part.from_text(text=texto_final)]))

        if len(texto_final) <= 1950:
            await message.reply(texto_final)
        else:
            for i in range(0, len(texto_final), 1950):
                await message.channel.send(texto_final[i : i + 1950])

    except Exception as e:
        await message.reply(f"⚠️ Error al consultar la IA: `{type(e).__name__}: {str(e)[:300]}`")


def registrar_ia(bot: commands.Bot, **kwargs):
    bot.add_view(VistaBotonSolicitudIA())
    bot.add_view(VistaAprobarSolicitudIA())

    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canales_ia(ctx: commands.Context, accion: str = ""):
        accion = accion.lower().strip()
        guild = ctx.guild
        if not guild:
            return

        if accion == "crear":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if not cat:
                cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

            canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
            if not canal_guia:
                overwrites_guia = {
                    guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
                    guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
                }
                canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
                await canal_guia.send(embed=_construir_embed_guia_ia())

            canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
            if not canal_chat:
                canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)

            await ctx.send(f"✅ Categoría **{NOMBRE_CATEGORIA_IA}** lista con {canal_guia.mention} y {canal_chat.mention}.")

        elif accion == "borrar":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if not cat:
                await ctx.send("⚠️ No existe la categoría de IA.")
                return
            for ch in list(cat.channels):
                await ch.delete()
            await cat.delete()
            await ctx.send("🗑️ Categoría y canales de IA eliminados.")
        else:
            await ctx.send("Uso: `!canalesia crear` o `!canalesia borrar`.")

    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rol_ia(ctx: commands.Context):
        guild = ctx.guild
        if not guild:
            return

        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA), reason="Rol de acceso a IA")

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        await cat.edit(overwrites=overwrites_cat)

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        overwrites_guia = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        }
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
            await canal_guia.send(embed=_construir_embed_guia_ia())
        else:
            await canal_guia.edit(overwrites=overwrites_guia)

        canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
        overwrites_chat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        }
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat, overwrites=overwrites_chat)
        else:
            await canal_chat.edit(overwrites=overwrites_chat)

        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True),
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_sol[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(NOMBRE_CANAL_SOLICITUDES_IA, category=cat, overwrites=overwrites_sol)
        else:
            await canal_sol.edit(overwrites=overwrites_sol)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos and isinstance(canal_rangos, discord.TextChannel):
            embed_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    f"Pulsa el botón de abajo para solicitar el rol **{NOMBRE_ROL_IA}** y desbloquear la categoría de Inteligencia Artificial.\n"
                    "*(Si ya tienes el rol, púlsalo de nuevo para quitártelo).* "
                ),
                color=COLOR_IA,
            )
            await canal_rangos.send(embed=embed_rango, view=VistaBotonSolicitudIA())

        await ctx.send(
            f"✅ Sistema de rol **{NOMBRE_ROL_IA}** configurado: categoría cerrada, canal privado {canal_sol.mention} listo y botón publicado en <#{CANAL_RANGOS_ID}>."
        )

    @bot.listen("on_message")
    async def _listener_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = (message.content or "").strip()
        if contenido.startswith("!"):
            return

        if _es_canal_ia(message.channel):
            async with message.channel.typing():
                await _procesar_mensaje_ia(message)
            return

        mencionado = bot.user in message.mentions if bot.user else False
        empieza_charleta = contenido.lower().startswith("charleta ")
        if mencionado or empieza_charleta:
            canal_ia = None
            for ch in message.guild.text_channels:
                if _es_canal_ia(ch):
                    canal_ia = ch
                    break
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
