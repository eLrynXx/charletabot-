import os
import re
import sys
import json
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import aiohttp
import discord
from discord.ext import commands
from google import genai
from google.genai import types

# =========================================================
# CONFIGURACION Y CONSTANTES DE LA IA (CHARLETABOT)
# =========================================================
MODELO_IA = "gemini-3.5-flash-lite"
ZONA_HORARIA = ZoneInfo("Europe/Madrid")

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
ADMINS_SOLICITUDES_IA = [1476943581276147743, 933767465580777513]

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖┆ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖┆ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES_IA = "📩┆ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

COLOR_IA = 0x5865F2
COLOR_OK = 0x57F287
COLOR_ERR = 0xED4245
COLOR_WARN = 0xFEE75C

_solicitudes_pendientes = set()
_historial_chat = {}  # channel_id -> list[types.Content]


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


def _es_canal_chat_ia(channel: discord.abc.GuildChannel) -> bool:
    if not isinstance(channel, discord.TextChannel):
        return False
    nombre = channel.name.lower()
    if "ᴄʜᴀᴛ-ɪᴀ" in nombre or "chat-ia" in nombre or "chat_ia" in nombre:
        return True
    if channel.category and "inteligencia artificial" in channel.category.name.lower():
        if "ɢᴜɪᴀ" not in nombre and "guia" not in nombre and "ꜱᴏʟɪᴄɪᴛᴜᴅ" not in nombre and "solicitud" not in nombre:
            return True
    return False


def _buscar_canal_chat_ia(guild: discord.Guild):
    for ch in guild.text_channels:
        if _es_canal_chat_ia(ch):
            return ch
    return None


def _buscar_canal_solicitudes_ia(guild: discord.Guild):
    for ch in guild.text_channels:
        nombre = ch.name.lower()
        if "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in nombre or "solicitudes-ia" in nombre:
            return ch
    return None


def _buscar_rol_ia(guild: discord.Guild):
    for r in guild.roles:
        if r.name == NOMBRE_ROL_IA or r.name.lower() in ("ia", "🤖 ia"):
            return r
    return None


def _normalizar_connect(enlace: str) -> str:
    txt = enlace.strip()
    if txt.lower().startswith("connect "):
        return txt
    m = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", txt)
    if m:
        return f"connect {m.group(1)}"
    if "://" in txt:
        host = txt.split("://", 1)[1].strip("/")
        return f"connect {host}"
    return f"connect {txt}"


def _construir_embed_reinicios(servidores: dict) -> discord.Embed:
    ahora = datetime.now(ZONA_HORARIA)
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO — FIVEM",
        description="Consulta cuándo se reinicia cada servidor (hora peninsular española) y cuánto falta para el próximo reinicio.",
        color=0x2B2D31
    )
    if not servidores:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
        return embed

    for nombre, datos in servidores.items():
        horas = datos.get("reinicios", [])
        if not horas:
            embed.add_field(name=f"🖥️ {nombre}", value="• Sin horarios configurados.", inline=False)
            continue

        proximos = []
        for h_str in sorted(horas):
            try:
                hh, mm = map(int, h_str.split(":"))
                objetivo = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
                if objetivo <= ahora:
                    objetivo += timedelta(days=1)
                diff = objetivo - ahora
                total_min = int(diff.total_seconds() // 60)
                hrs, mins = divmod(total_min, 60)
                proximos.append((diff.total_seconds(), h_str, f"{hrs}h {mins}m"))
            except Exception:
                continue

        proximos.sort(key=lambda x: x[0])
        lista_horas = " | ".join(f"`{h}`" for h in sorted(horas))
        if proximos:
            _, prox_h, falta = proximos[0]
            valor = f"• **Horarios:** {lista_horas}\n• **Próximo:** `{prox_h}` (en **{falta}**)"
        else:
            valor = f"• **Horarios:** {lista_horas}"
        embed.add_field(name=f"🖥️ {nombre}", value=valor, inline=False)

    embed.set_footer(text=f"Actualizado automáticamente • {ahora.strftime('%d/%m/%Y %H:%M')}")
    return embed


async def _actualizar_canal_reinicios(guild: discord.Guild, servidores: dict) -> str:
    canal = guild.get_channel(CANAL_REINICIOS_ID)
    if not isinstance(canal, discord.TextChannel):
        return "No encontré el canal `#reinicios-fivem` para actualizarlo."

    embed = _construir_embed_reinicios(servidores)
    try:
        async for msg in canal.history(limit=15):
            if msg.author.id == guild.me.id and msg.embeds:
                await msg.edit(embed=embed)
                return f"Canal <#{CANAL_REINICIOS_ID}> actualizado."
        await canal.send(embed=embed)
        return f"Publicado nuevo panel en <#{CANAL_REINICIOS_ID}>."
    except Exception as e:
        return f"No pude editar `#reinicios-fivem`: {e}"


async def _consultar_cfx_jugadores(connect_str: str):
    code = connect_str.replace("connect ", "").strip()
    if "/" in code:
        code = code.rstrip("/").split("/")[-1]
    if not code or "." in code:
        return None

    url = f"https://servers-frontend.fivem.net/api/servers/single/{code}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        timeout = aiohttp.ClientTimeout(total=5)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    srv_data = data.get("Data", {})
                    clients = srv_data.get("clients", 0)
                    sv_max = srv_data.get("sv_maxclients", "?")
                    return f"🟢 Online ({clients}/{sv_max} jugadores)"
    except Exception:
        pass
    return None


# =========================================================
# VISTAS PERSISTENTES DE SOLICITUD DE ROL IA
# =========================================================
class VistaAprobarSolicitudIA(discord.ui.View):
    def __init__(self, user_id: int = 0):
        super().__init__(timeout=None)
        self.user_id = user_id

    def _extraer_usuario_id(self, interaction: discord.Interaction) -> int:
        if self.user_id:
            return self.user_id
        if interaction.message and interaction.message.embeds:
            emb = interaction.message.embeds[0]
            if emb.footer and emb.footer.text:
                m = re.search(r"ID:\s*(\d+)", emb.footer.text)
                if m:
                    return int(m.group(1))
        return 0

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅", custom_id="ia_sol_aceptar")
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("No tienes permiso para gestionar solicitudes.", ephemeral=True)

        uid = self._extraer_usuario_id(interaction)
        _solicitudes_pendientes.discard(uid)

        guild = interaction.guild
        miembro = guild.get_member(uid)
        rol_ia = _buscar_rol_ia(guild)

        if miembro and rol_ia:
            try:
                await miembro.add_roles(rol_ia, reason=f"Acceso IA aprobado por {interaction.user}")
            except Exception as e:
                return await interaction.response.send_message(f"Error al asignar el rol: {e}", ephemeral=True)

        emb = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        emb.color = COLOR_OK
        emb.add_field(name="Estado", value=f"✅ **Aprobado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=emb, view=self)

        if miembro:
            try:
                await miembro.send(f"✅ Tu solicitud para usar la IA en **{guild.name}** ha sido aprobada por **{interaction.user.display_name}**.")
            except Exception:
                pass

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌", custom_id="ia_sol_rechazar")
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("No tienes permiso para gestionar solicitudes.", ephemeral=True)

        uid = self._extraer_usuario_id(interaction)
        _solicitudes_pendientes.discard(uid)

        emb = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        emb.color = COLOR_ERR
        emb.add_field(name="Estado", value=f"❌ **Rechazado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=emb, view=self)


class VistaBotonRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Solicitar / Quitar acceso IA", style=discord.ButtonStyle.primary, emoji="🤖", custom_id="ia_pedir_rol_btn")
    async def btn_pedir_rol(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        miembro = interaction.user
        rol_ia = _buscar_rol_ia(guild)

        if not rol_ia:
            return await interaction.response.send_message("El rol de IA aún no está configurado.", ephemeral=True)

        if rol_ia in miembro.roles:
            try:
                await miembro.remove_roles(rol_ia, reason="Usuario se quitó el rol IA")
                return await interaction.response.send_message("🗑️ Se te ha retirado el rol **🤖 IA**.", ephemeral=True)
            except Exception as e:
                return await interaction.response.send_message(f"No se pudo quitar el rol: {e}", ephemeral=True)

        if miembro.id in ADMINS_SOLICITUDES_IA:
            await miembro.add_roles(rol_ia, reason="Acceso directo administrador IA")
            return await interaction.response.send_message("✅ Acceso **🤖 IA** activado directamente.", ephemeral=True)

        if miembro.id in _solicitudes_pendientes:
            return await interaction.response.send_message("⏳ Ya tienes una solicitud pendiente de revisión.", ephemeral=True)

        canal_sol = _buscar_canal_solicitudes_ia(guild)
        if not canal_sol:
            return await interaction.response.send_message("No se encontró el canal de solicitudes. Avisa a un administrador.", ephemeral=True)

        _solicitudes_pendientes.add(miembro.id)

        emb = discord.Embed(
            title="📩 Nueva solicitud de acceso a la IA",
            description=f"El usuario {miembro.mention} (`{miembro.name}`) solicita acceso a la categoría de Inteligencia Artificial.",
            color=COLOR_WARN,
            timestamp=datetime.now(ZONA_HORARIA)
        )
        if miembro.display_avatar:
            emb.set_thumbnail(url=miembro.display_avatar.url)
        emb.add_field(name="Usuario", value=f"{miembro.mention}", inline=True)
        emb.add_field(name="Roles actuales", value=", ".join(r.mention for r in miembro.roles if r.name != "@everyone") or "Ninguno", inline=True)
        emb.set_footer(text=f"ID: {miembro.id}")

        menciones = " ".join(f"<@{uid}>" for uid in ADMINS_SOLICITUDES_IA)
        await canal_sol.send(content=menciones, embed=emb, view=VistaAprobarSolicitudIA(miembro.id))
        await interaction.response.send_message("📩 **Solicitud enviada.** Espera a que la aprueben.", ephemeral=True)


# =========================================================
# REGISTRO DEL MODULO EN EL BOT PRINCIPAL
# =========================================================
def registrar_ia(bot: commands.Bot, **kwargs):
    bot.add_view(VistaBotonRolIA())
    bot.add_view(VistaAprobarSolicitudIA())

    def _get_gemini_client():
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return None
        return genai.Client(api_key=api_key)

    # ---------------------------------------------------------
    # COMANDO !canalesia crear / borrar
    # ---------------------------------------------------------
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
            eliminados = 0
            for ch in list(guild.channels):
                if "inteligencia artificial" in ch.name.lower() or "ɢᴜɪᴀ-ɪᴀ" in ch.name.lower() or "ᴄʜᴀᴛ-ɪᴀ" in ch.name.lower() or "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name.lower():
                    try:
                        await ch.delete(reason="Borrado de sección IA")
                        eliminados += 1
                    except Exception:
                        pass
            aviso = await ctx.send(f"🗑️ Sección de IA eliminada ({eliminados} elementos borrados).")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        overwrites_guia = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
        }
        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
            emb_guia = discord.Embed(
                title="🤖 GUÍA DE USO — CHARLETA IA",
                description=(
                    "Bienvenido al canal de Inteligencia Artificial del servidor.\n\n"
                    "**¿Qué puedes pedirle?**\n"
                    "• **Consultas generales:** Dudas, resúmenes, ideas, traducciones o cualquier pregunta normal.\n"
                    "• **Servidores FiveM:** Consultar estado, jugadores o IP (`dame la ip de Origen LS`, `cuándo reinicia Check point`).\n"
                    "• **Avisos para jugar:** Pedir que avise al rol de un juego (`avisa a los de Valorant que buscamos gente`).\n"
                    "• **Administración (Admins):** Añadir servidores nuevos a `ip`, configurar horas de reinicio y actualizar `#reinicios-fivem`."
                ),
                color=COLOR_IA
            )
            emb_guia.set_footer(text="Escribe directamente en #🤖┆ᴄʜᴀᴛ-ɪᴀ sin necesidad de usar prefijos.")
            await canal_guia.send(embed=emb_guia)

        canal_chat = _buscar_canal_chat_ia(guild)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)

        aviso = await ctx.send(f"✅ Sección de IA creada: {canal_guia.mention} y {canal_chat.mention}.")
        await asyncio.sleep(6)
        try:
            await aviso.delete()
        except Exception:
            pass

    # ---------------------------------------------------------
    # COMANDO !rolia (Rol + Permisos + Canal Solicitudes + Botón en #rangos)
    # ---------------------------------------------------------
    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild

        rol_ia = _buscar_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA), reason="Rol de acceso a IA")

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_cat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        await cat.edit(overwrites=overwrites_cat)

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if canal_guia:
            ow_guia = dict(overwrites_cat)
            ow_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
            await canal_guia.edit(overwrites=ow_guia)

        canal_chat = _buscar_canal_chat_ia(guild)
        if canal_chat:
            await canal_chat.edit(overwrites=overwrites_cat)

        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_sol[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = _buscar_canal_solicitudes_ia(guild)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(NOMBRE_CANAL_SOLICITUDES_IA, category=cat, overwrites=overwrites_sol)
        else:
            await canal_sol.edit(overwrites=overwrites_sol)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if isinstance(canal_rangos, discord.TextChannel):
            emb_rangos = discord.Embed(
                title="🤖 ACCESO A INTELIGENCIA ARTIFICIAL",
                description=(
                    "Pulsa el botón de abajo para solicitar acceso al canal de **Charleta IA**.\n"
                    "• Un administrador revisará tu solicitud.\n"
                    "• Si ya tienes el rol, pulsa el mismo botón para quitártelo."
                ),
                color=COLOR_IA
            )
            await canal_rangos.send(embed=emb_rangos, view=VistaBotonRolIA())

        aviso = await ctx.send(f"✅ Rol {rol_ia.mention} configurado, categoría cerrada, canal {canal_sol.mention} blindado y botón publicado en <#{CANAL_RANGOS_ID}>.")
        await asyncio.sleep(7)
        try:
            await aviso.delete()
        except Exception:
            pass

    # ---------------------------------------------------------
    # HERRAMIENTAS DE ACCION PARA GEMINI (FUNCTION CALLING)
    # ---------------------------------------------------------
    declaraciones = [
        types.FunctionDeclaration(
            name="consultar_servidor_fivem",
            description="Consulta la IP/connect, estado, jugadores conectados y próximos reinicios de los servidores de FiveM configurados en este Discord.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "nombre_servidor": types.Schema(
                        type=types.Type.STRING,
                        description="Nombre del servidor (ej: Origen LS, Oryzon RP, Check point) o 'todos' para listar todos."
                    )
                },
                required=["nombre_servidor"]
            )
        ),
        types.FunctionDeclaration(
            name="consultar_reinicios_fivem",
            description="Consulta las horas de reinicio y cuánto falta para el siguiente reinicio de uno o todos los servidores de FiveM.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "nombre_servidor": types.Schema(
                        type=types.Type.STRING,
                        description="Nombre del servidor o 'todos'."
                    )
                },
                required=["nombre_servidor"]
            )
        ),
        types.FunctionDeclaration(
            name="avisar_jugar",
            description="Envía un aviso al canal correspondiente de un juego mencionando al rol para buscar gente para jugar.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "juego": types.Schema(
                        type=types.Type.STRING,
                        description="Nombre del juego (Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us)."
                    )
                },
                required=["juego"]
            )
        ),
        types.FunctionDeclaration(
            name="gestionar_servidor_fivem",
            description="Solo para administradores: añade o actualiza un servidor en la lista ip/estado/reinicios, configura sus horas de reinicio y actualiza automáticamente el canal #reinicios-fivem.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "nombre_servidor": types.Schema(
                        type=types.Type.STRING,
                        description="Nombre del servidor a crear o editar."
                    ),
                    "enlace_o_connect": types.Schema(
                        type=types.Type.STRING,
                        description="Enlace cfx.re/join/..., IP o comando connect. Opcional si solo se editan reinicios de un servidor ya existente."
                    ),
                    "horas_reinicio": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING),
                        description="Lista de horas en formato HH:MM (ej: ['06:00', '14:00', '22:00']). Opcional."
                    )
                },
                required=["nombre_servidor"]
            )
        ),
        types.FunctionDeclaration(
            name="eliminar_servidor_fivem",
            description="Solo para administradores: elimina un servidor de la lista de FiveM y actualiza el canal #reinicios-fivem.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "nombre_servidor": types.Schema(
                        type=types.Type.STRING,
                        description="Nombre exacto o aproximado del servidor a eliminar."
                    )
                },
                required=["nombre_servidor"]
            )
        )
    ]

    async def _ejecutar_herramienta(nombre_fn: str, args: dict, message: discord.Message) -> str:
        servidores = _obtener_servidores()
        juegos = _obtener_juegos()
        es_admin = message.author.guild_permissions.administrator or (message.author.id in ADMINS_SOLICITUDES_IA)

        if nombre_fn == "consultar_servidor_fivem":
            if not servidores:
                return "No hay servidores de FiveM configurados ahora mismo."
            buscado = (args.get("nombre_servidor") or "todos").strip().lower()
            resultados = []
            for srv_nombre, datos in servidores.items():
                if buscado in ("todos", "all", "") or buscado in srv_nombre.lower():
                    conn = datos.get("connect", "Sin enlace")
                    estado_vivo = await _consultar_cfx_jugadores(conn)
                    estado_txt = estado_vivo if estado_vivo else "⚪ Sin datos en vivo / IP directa"
                    horas = ", ".join(datos.get("reinicios", [])) or "Sin horarios"
                    resultados.append(f"• **{srv_nombre}** | {estado_txt}\n  - Comando F8: `{conn}`\n  - Reinicios: `{horas}`")
            if not resultados:
                disponibles = ", ".join(servidores.keys())
                return f"No encontré ningún servidor llamado '{args.get('nombre_servidor')}'. Los disponibles son: {disponibles}."
            return "\n".join(resultados)

        if nombre_fn == "consultar_reinicios_fivem":
            if not servidores:
                return "No hay servidores configurados."
            ahora = datetime.now(ZONA_HORARIA)
            buscado = (args.get("nombre_servidor") or "todos").strip().lower()
            lineas = []
            for srv_nombre, datos in servidores.items():
                if buscado in ("todos", "all", "") or buscado in srv_nombre.lower():
                    horas = sorted(datos.get("reinicios", []))
                    if not horas:
                        lineas.append(f"• **{srv_nombre}**: sin horarios configurados.")
                        continue
                    proximos = []
                    for h_str in horas:
                        try:
                            hh, mm = map(int, h_str.split(":"))
                            obj = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
                            if obj <= ahora:
                                obj += timedelta(days=1)
                            mins_tot = int((obj - ahora).total_seconds() // 60)
                            hrs, mins = divmod(mins_tot, 60)
                            proximos.append((mins_tot, h_str, f"{hrs}h {mins}m"))
                        except Exception:
                            pass
                    proximos.sort(key=lambda x: x[0])
                    if proximos:
                        _, ph, falta = proximos[0]
                        lineas.append(f"• **{srv_nombre}**: horarios `{', '.join(horas)}` — próximo a las `{ph}` (en **{falta}**).")
                    else:
                        lineas.append(f"• **{srv_nombre}**: horarios `{', '.join(horas)}`.")
            return "\n".join(lineas) if lineas else "No encontré ese servidor."

        if nombre_fn == "avisar_jugar":
            if not juegos:
                return "No se encontró la configuración de juegos."
            j_in = (args.get("juego") or "").strip().lower()
            clave_encontrada = None
            for k in juegos.keys():
                if j_in == k.lower() or j_in in k.lower() or k.lower() in j_in:
                    clave_encontrada = k
                    break
            if not clave_encontrada:
                return f"No tengo configurado ese juego. Disponibles: {', '.join(juegos.keys())}."

            info_j = juegos[clave_encontrada]
            rol_id = info_j.get("rol_id")
            canal_id = info_j.get("canal_id")
            rol = message.guild.get_role(rol_id) if rol_id else None
            canal_dest = message.guild.get_channel(canal_id) if canal_id else None

            if rol and rol not in message.author.roles and not es_admin:
                return f"No tienes el rol {rol.mention}. Pídetelo primero en <#{CANAL_RANGOS_ID}>."

            if not canal_dest:
                return "No encontré el canal destino de ese juego."

            emb = discord.Embed(
                title=f"🎮 ¡SE BUSCA GENTE PARA {clave_encontrada.upper()}!",
                description=f"{message.author.mention} está buscando gente para echar unas partidas a **{clave_encontrada}**.",
                color=COLOR_OK,
                timestamp=datetime.now(ZONA_HORARIA)
            )
            mencion = rol.mention if rol else ""
            await canal_dest.send(content=mencion, embed=emb)
            return f"Aviso enviado en {canal_dest.mention} para **{clave_encontrada}**."

        if nombre_fn == "gestionar_servidor_fivem":
            if not es_admin:
                return "Solo los administradores pueden añadir o editar servidores."
            nombre_srv = (args.get("nombre_servidor") or "").strip()
            if not nombre_srv:
                return "Falta el nombre del servidor."

            clave_real = nombre_srv
            for k in servidores.keys():
                if k.lower() == nombre_srv.lower():
                    clave_real = k
                    break

            enlace = (args.get("enlace_o_connect") or "").strip()
            horas = args.get("horas_reinicio") or []

            if clave_real not in servidores and not enlace:
                return f"Para añadir **{nombre_srv}** como servidor nuevo necesito que me pases su enlace de FiveM (`cfx.re/join/...`) o su comando `connect`."

            if clave_real not in servidores:
                servidores[clave_real] = {
                    "connect": _normalizar_connect(enlace),
                    "reinicios": [],
                    "logo": ""
                }
            elif enlace:
                servidores[clave_real]["connect"] = _normalizar_connect(enlace)

            if horas:
                horas_limpias = []
                for h in horas:
                    m = re.match(r"^(\d{1,2}):(\d{2})$", str(h).strip())
                    if m:
                        hh, mm = int(m.group(1)), int(m.group(2))
                        if 0 <= hh <= 23 and 0 <= mm <= 59:
                            horas_limpias.append(f"{hh:02d}:{mm:02d}")
                if horas_limpias:
                    servidores[clave_real]["reinicios"] = sorted(list(set(horas_limpias)))

            res_canal = await _actualizar_canal_reinicios(message.guild, servidores)
            conn_actual = servidores[clave_real].get("connect", "")
            rein_actual = ", ".join(servidores[clave_real].get("reinicios", [])) or "Sin horarios"
            return f"✅ Servidor **{clave_real}** guardado (`{conn_actual}` | Reinicios: `{rein_actual}`). {res_canal}"

        if nombre_fn == "eliminar_servidor_fivem":
            if not es_admin:
                return "Solo los administradores pueden eliminar servidores."
            nombre_srv = (args.get("nombre_servidor") or "").strip().lower()
            clave_borrar = None
            for k in servidores.keys():
                if k.lower() == nombre_srv or nombre_srv in k.lower():
                    clave_borrar = k
                    break
            if not clave_borrar:
                return f"No encontré ningún servidor llamado '{args.get('nombre_servidor')}'."
            del servidores[clave_borrar]
            res_canal = await _actualizar_canal_reinicios(message.guild, servidores)
            return f"🗑️ Servidor **{clave_borrar}** eliminado. {res_canal}"

        return "Acción no reconocida."

    # ---------------------------------------------------------
    # LISTENER DE MENSAJES PARA LA IA
    # ---------------------------------------------------------
    @bot.listen("on_message")
    async def listener_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        ctx = await bot.get_context(message)
        if ctx.valid:
            return

        contenido = message.content.strip()
        if not contenido:
            return

        en_canal_ia = _es_canal_chat_ia(message.channel)
        mencionado = bot.user in message.mentions
        prefijo_charleta = contenido.lower().startswith("charleta ") or contenido.lower() == "charleta"

        if not en_canal_ia and (mencionado or prefijo_charleta):
            canal_ia = _buscar_canal_chat_ia(message.guild)
            try:
                await message.delete()
            except Exception:
                pass
            destino = canal_ia.mention if canal_ia else "el canal de IA"
            aviso = await message.channel.send(f"🤖 Usa {destino} para hablar con la IA.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        if not en_canal_ia:
            return

        texto_usuario = contenido
        if bot.user:
            texto_usuario = texto_usuario.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if texto_usuario.lower().startswith("charleta "):
            texto_usuario = texto_usuario[9:].strip()
        elif texto_usuario.lower() == "charleta":
            texto_usuario = "Hola"

        if not texto_usuario:
            return

        client = _get_gemini_client()
        if not client:
            return await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")

        servidores_actuales = list(_obtener_servidores().keys())
        juegos_actuales = list(_obtener_juegos().keys())

        instruccion_sistema = (
            "Eres CharletaIA, el asistente integrado del servidor de Discord 'CHARLETA'. "
            "Tono: natural, cercano, directo y resolutivo, sin sonar robótico ni exageradamente colegueo/NPC. Ve al grano con respuestas claras y cortas. "
            "Conocimiento del servidor Discord:\n"
            f"- Servidores FiveM activos ahora mismo: {', '.join(servidores_actuales) if servidores_actuales else 'Ninguno'}.\n"
            f"- Juegos configurados para avisar: {', '.join(juegos_actuales) if juegos_actuales else 'Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us'}.\n"
            "- Comandos del servidor: 'ip' (muestra servidores FiveM, jugadores y botón de conexión F8), '!estado' (jugadores y cola), '!reinicios' (horarios en hora española), 'jugar' (avisa al rol de un juego), cuevas de voz automáticas al entrar a '➕ Crear Cueva'.\n"
            "Reglas de comportamiento:\n"
            "1. Si el usuario pregunta dudas generales (cultura, código, ideas, etc.), respóndele directamente con normalidad.\n"
            "2. Si pregunta por la IP, jugadores o reinicios de un servidor FiveM del Discord, usa 'consultar_servidor_fivem' o 'consultar_reinicios_fivem'.\n"
            "3. Si pide avisar para jugar a un juego, usa 'avisar_jugar'.\n"
            "4. Si un administrador te pide añadir o configurar un servidor de FiveM o sus reinicios:\n"
            "   - Si te da el nombre pero NO te da el enlace (cfx.re/join/... o connect ...) para un servidor nuevo, pregúntale de forma natural qué enlace/connect tiene y a qué horas se reinicia antes de llamar a la herramienta.\n"
            "   - Si ya tienes los datos (o solo te pide cambiar horas de reinicio de uno que ya existe), llama a 'gestionar_servidor_fivem' directamente.\n"
            "5. No inventes enlaces cfx.re ni horas de reinicio si no te las han dado."
        )

        hist = _historial_chat.setdefault(message.channel.id, [])
        hist.append(types.Content(role="user", parts=[types.Part.from_text(text=f"[{message.author.display_name}]: {texto_usuario}")]))
        if len(hist) > 12:
            hist[:] = hist[-12:]

        async with message.channel.typing():
            try:
                config = types.GenerateContentConfig(
                    system_instruction=instruccion_sistema,
                    tools=[types.Tool(function_declarations=declaraciones)],
                    temperature=0.35
                )

                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=MODELO_IA,
                    contents=hist,
                    config=config
                )

                partes_fn = []
                if resp.candidates and resp.candidates[0].content and resp.candidates[0].content.parts:
                    for p in resp.candidates[0].content.parts:
                        if p.function_call:
                            partes_fn.append(p.function_call)

                if partes_fn:
                    hist.append(resp.candidates[0].content)
                    respuestas_tools = []
                    for fc in partes_fn:
                        args_dict = dict(fc.args) if fc.args else {}
                        resultado_str = await _ejecutar_herramienta(fc.name, args_dict, message)
                        respuestas_tools.append(
                            types.Part.from_function_response(
                                name=fc.name,
                                response={"resultado": resultado_str}
                            )
                        )
                    hist.append(types.Content(role="user", parts=respuestas_tools))

                    resp_final = await asyncio.to_thread(
                        client.models.generate_content,
                        model=MODELO_IA,
                        contents=hist,
                        config=config
                    )
                    texto_salida = (resp_final.text or "Hecho.").strip()
                    if resp_final.candidates and resp_final.candidates[0].content:
                        hist.append(resp_final.candidates[0].content)
                else:
                    texto_salida = (resp.text or "No he podido generar respuesta.").strip()
                    if resp.candidates and resp.candidates[0].content:
                        hist.append(resp.candidates[0].content)

                if len(texto_salida) > 1950:
                    texto_salida = texto_salida[:1947] + "..."

                await message.reply(texto_salida, mention_author=False)

            except Exception as e:
                await message.reply(f"⚠️ Error de IA ({type(e).__name__}): `{str(e)[:280]}`", mention_author=False)
