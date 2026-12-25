import os
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import aiohttp
import discord
from discord.ext import commands
from google import genai
from google.genai import types

MODELO_IA = "gemini-3.5-flash-lite"
ZONA_ES = ZoneInfo("Europe/Madrid")

CANAL_RANGOS_ID = 1476985011650691172
USUARIOS_APROBACION_IA = {1476943581276147743, 933767465580777513}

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
_canal_chat_ia_id = None


def _es_canal_chat_ia(channel: discord.abc.GuildChannel) -> bool:
    global _canal_chat_ia_id
    if _canal_chat_ia_id and channel.id == _canal_chat_ia_id:
        return True
    nombre = getattr(channel, "name", "").lower()
    if "ᴄʜᴀᴛ-ɪᴀ" in nombre or "chat-ia" in nombre:
        _canal_chat_ia_id = channel.id
        return True
    cat = getattr(channel, "category", None)
    if cat and "inteligencia artificial" in cat.name.lower():
        if "ɢᴜɪᴀ" not in nombre and "guia" not in nombre and "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ" not in nombre and "solicitudes" not in nombre:
            _canal_chat_ia_id = channel.id
            return True
    return False


def _obtener_rol_ia(guild: discord.Guild):
    for r in guild.roles:
        if r.name == NOMBRE_ROL_IA or r.name.lower() in ("🤖 ia", "ia"):
            return r
    return None


def _obtener_canal_solicitudes(guild: discord.Guild):
    for ch in guild.text_channels:
        n = ch.name.lower()
        if "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in n or "solicitudes-ia" in n:
            return ch
    return None


class VistaAprobacionIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_solicitante_id(self, interaction: discord.Interaction):
        if interaction.message and interaction.message.embeds:
            emb = interaction.message.embeds[0]
            if emb.footer and emb.footer.text and emb.footer.text.startswith("UID:"):
                try:
                    return int(emb.footer.text.replace("UID:", "").strip())
                except ValueError:
                    pass
        return None

    def _puede_gestionar(self, user: discord.abc.User) -> bool:
        return user.id in USUARIOS_APROBACION_IA

    @discord.ui.button(
        label="Aceptar",
        style=discord.ButtonStyle.success,
        emoji="✅",
        custom_id="ia_solicitud_aceptar_v1"
    )
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._puede_gestionar(interaction.user):
            await interaction.response.send_message("No tienes permiso para gestionar solicitudes de IA.", ephemeral=True)
            return

        uid = self._extraer_solicitante_id(interaction)
        guild = interaction.guild
        if not uid or not guild:
            await interaction.response.send_message("No se pudo identificar al usuario solicitante.", ephemeral=True)
            return

        _solicitudes_pendientes.discard(uid)
        miembro = guild.get_member(uid)
        if not miembro:
            try:
                miembro = await guild.fetch_member(uid)
            except Exception:
                miembro = None

        rol_ia = _obtener_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA), reason="Rol acceso IA")

        if miembro:
            try:
                await miembro.add_roles(rol_ia, reason=f"Aprobado por {interaction.user}")
            except Exception as e:
                await interaction.response.send_message(f"Error al asignar el rol: {e}", ephemeral=True)
                return
            try:
                await miembro.send(f"✅ Tu solicitud para acceder a **{NOMBRE_CATEGORIA_IA}** en **{guild.name}** ha sido aprobada.")
            except Exception:
                pass

        emb = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud de acceso IA")
        emb.color = COLOR_OK
        emb.add_field(
            name="Estado",
            value=f"✅ **Aprobado por {interaction.user.mention}**",
            inline=False
        )
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=emb, view=self)

    @discord.ui.button(
        label="Rechazar",
        style=discord.ButtonStyle.danger,
        emoji="❌",
        custom_id="ia_solicitud_rechazar_v1"
    )
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self._puede_gestionar(interaction.user):
            await interaction.response.send_message("No tienes permiso para gestionar solicitudes de IA.", ephemeral=True)
            return

        uid = self._extraer_solicitante_id(interaction)
        if uid:
            _solicitudes_pendientes.discard(uid)

        emb = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud de acceso IA")
        emb.color = COLOR_ERR
        emb.add_field(
            name="Estado",
            value=f"❌ **Rechazado por {interaction.user.mention}**",
            inline=False
        )
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=emb, view=self)


class VistaBotonRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Solicitar / Quitar acceso IA",
        style=discord.ButtonStyle.primary,
        emoji="🤖",
        custom_id="ia_solicitar_rol_btn_v1"
    )
    async def btn_solicitar_ia(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        miembro = interaction.user
        if not guild or not isinstance(miembro, discord.Member):
            return

        rol_ia = _obtener_rol_ia(guild)
        if rol_ia and rol_ia in miembro.roles:
            try:
                await miembro.remove_roles(rol_ia, reason="Usuario se quitó rol IA")
                await interaction.response.send_message("Se te ha retirado el rol de acceso a la IA.", ephemeral=True)
            except Exception as e:
                await interaction.response.send_message(f"No se pudo quitar el rol: {e}", ephemeral=True)
            return

        if miembro.id in _solicitudes_pendientes:
            await interaction.response.send_message("Ya tienes una solicitud pendiente de revisión.", ephemeral=True)
            return

        canal_sol = _obtener_canal_solicitudes(guild)
        if not canal_sol:
            await interaction.response.send_message("El canal de solicitudes no está configurado. Avisa a un administrador.", ephemeral=True)
            return

        _solicitudes_pendientes.add(miembro.id)
        emb = discord.Embed(
            title="📩 NUEVA SOLICITUD DE ACCESO IA",
            description=f"El usuario {miembro.mention} (`{miembro.name}`) solicita acceso a la categoría de **Inteligencia Artificial**.",
            color=COLOR_WARN,
            timestamp=datetime.datetime.now(ZONA_ES)
        )
        emb.set_thumbnail(url=miembro.display_avatar.url)
        emb.add_field(name="Usuario", value=f"{miembro.mention} (`{miembro.id}`)", inline=True)
        emb.set_footer(text=f"UID:{miembro.id}")

        menciones = " ".join(f"<@{uid}>" for uid in USUARIOS_APROBACION_IA)
        await canal_sol.send(content=menciones, embed=emb, view=VistaAprobacionIA())
        await interaction.response.send_message("📩 Solicitud enviada. Espera a que sea aprobada.", ephemeral=True)


def _embed_guia_ia() -> discord.Embed:
    emb = discord.Embed(
        title="🤖 GUÍA DE CHARLETA IA",
        description=(
            "Asistente de Inteligencia Artificial integrado en el servidor.\n"
            "Escribe directamente en el canal **#🤖┆ᴄʜᴀᴛ-ɪᴀ** sin necesidad de comandos."
        ),
        color=COLOR_IA
    )
    emb.add_field(
        name="💬 Consultas generales",
        value=(
            "Pregunta cualquier duda, pide resúmenes, traducciones, ayuda con juegos o información general.\n"
            "• *Ejemplo:* `Explícame cómo funciona el recoil en Valorant`\n"
            "• *Ejemplo:* `Hazme un resumen de esto...`"
        ),
        inline=False
    )
    emb.add_field(
        name="⚡ Órdenes directas del servidor",
        value=(
            "Puedes pedir acciones reales del bot hablando normal:\n"
            "• `Dame la ip de Origen LS` / `Cómo va Check point`\n"
            "• `Cuándo reinicia Oryzon RP`\n"
            "• `Avisa a los de Valorant que buscamos gente`"
        ),
        inline=False
    )
    emb.set_footer(text="CHARLETA⭐ • Respuestas directas sin rodeos")
    return emb


def _buscar_servidor_por_nombre(servidores: dict, nombre_consulta: str):
    if not nombre_consulta:
        return None, None
    q = nombre_consulta.strip().lower()
    for nombre, datos in servidores.items():
        if q == nombre.lower() or q in nombre.lower() or nombre.lower() in q:
            return nombre, datos
    return None, None


async def _consultar_estado_fivem_texto(nombre: str, datos: dict) -> str:
    cfx_id = datos.get("cfx_id", "")
    connect_cmd = datos.get("connect", "")
    if not cfx_id:
        return f"**{nombre}** -> `{connect_cmd}` (sin ID de estado configurada)."

    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status != 200:
                    return f"**{nombre}** -> `{connect_cmd}` | Estado: Sin respuesta directa (HTTP {resp.status})."
                data = await resp.json()
                info = data.get("Data", {})
                clientes = info.get("clients", 0)
                max_clientes = info.get("sv_maxclients", "?")
                vars_srv = info.get("vars", {})
                cola = vars_srv.get("Queue", vars_srv.get("queue", "0"))
                return (
                    f"**{nombre}**\n"
                    f"• **Conectar (F8):** `{connect_cmd}`\n"
                    f"• **Jugadores:** `{clientes}/{max_clientes}` | **Cola:** `{cola}`"
                )
    except Exception:
        return f"**{nombre}** -> `{connect_cmd}` | Estado: Protegido o no disponible en este momento."


def _calcular_reinicios_texto(servidores: dict, nombre_filtro: str = "") -> str:
    ahora = datetime.datetime.now(ZONA_ES)
    lineas = []
    for nombre, datos in servidores.items():
        if nombre_filtro and nombre_filtro.lower() not in nombre.lower() and nombre.lower() not in nombre_filtro.lower():
            continue
        horas = datos.get("reinicios", [])
        if not horas:
            lineas.append(f"• **{nombre}:** Sin horarios configurados.")
            continue
        proximos = []
        for h_str in horas:
            try:
                hh, mm = map(int, h_str.split(":"))
                objetivo = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
                if objetivo <= ahora:
                    objetivo += datetime.timedelta(days=1)
                diff = objetivo - ahora
                mins_tot = int(diff.total_seconds() // 60)
                h_rest, m_rest = divmod(mins_tot, 60)
                proximos.append((mins_tot, h_str, f"{h_rest}h {m_rest}m"))
            except Exception:
                continue
        proximos.sort(key=lambda x: x[0])
        if proximos:
            _, hora_prox, falta = proximos[0]
            todas = ", ".join(horas)
            lineas.append(f"• **{nombre}:** Próximo a las `{hora_prox}` (en **{falta}**) | Horarios: `{todas}`")
    return "\n".join(lineas) if lineas else "No hay datos de reinicios para ese servidor."


def registrar_ia(bot: commands.Bot, **kwargs):
    servidores_fivem = kwargs.get("servidores", kwargs.get("SERVIDORES_FIVEM", {}))
    juegos_cfg = kwargs.get("juegos", kwargs.get("JUEGOS", {}))
    cooldown_usuario = kwargs.get("cooldown_usuario", kwargs.get("COOLDOWN_USUARIO", {}))
    cooldown_juego = kwargs.get("cooldown_juego", kwargs.get("COOLDOWN_JUEGO", {}))
    tiempo_cd_usuario = kwargs.get("tiempo_cd_usuario", 90)
    tiempo_cd_juego = kwargs.get("tiempo_cd_juego", 600)

    bot.add_view(VistaAprobacionIA())
    bot.add_view(VistaBotonRolIA())

    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx: commands.Context, accion: str = "crear"):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild
        if not guild:
            return

        accion = accion.lower().strip()
        if accion == "borrar":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if cat:
                for ch in list(cat.channels):
                    try:
                        await ch.delete(reason="Borrado categoría IA")
                    except Exception:
                        pass
                try:
                    await cat.delete(reason="Borrado categoría IA")
                except Exception:
                    pass
            aviso = await ctx.send("Categoría y canales de IA eliminados.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA, reason="Creación categoría IA")

        overwrites_guia = {
            guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True),
        }
        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(
                NOMBRE_CANAL_GUIA_IA,
                category=cat,
                overwrites=overwrites_guia,
                reason="Canal guía IA"
            )
            await canal_guia.send(embed=_embed_guia_ia())

        canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(
                NOMBRE_CANAL_CHAT_IA,
                category=cat,
                reason="Canal chat IA"
            )

        global _canal_chat_ia_id
        _canal_chat_ia_id = canal_chat.id

        aviso = await ctx.send(f"Categoría **{NOMBRE_CATEGORIA_IA}** creada con {canal_guia.mention} y {canal_chat.mention}.")
        await asyncio.sleep(6)
        try:
            await aviso.delete()
        except Exception:
            pass

    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild
        if not guild:
            return

        rol_ia = _obtener_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(
                name=NOMBRE_ROL_IA,
                color=discord.Color(COLOR_IA),
                reason="Rol exclusivo acceso IA"
            )

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA, reason="Categoría IA")

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, manage_channels=True),
        }
        for uid in USUARIOS_APROBACION_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_cat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        await cat.edit(overwrites=overwrites_cat, reason="Restringir categoría IA por rol")

        overwrites_guia = dict(overwrites_cat)
        overwrites_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
            await canal_guia.send(embed=_embed_guia_ia())
        else:
            await canal_guia.edit(overwrites=overwrites_guia)

        canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat, overwrites=overwrites_cat)
        else:
            await canal_chat.edit(overwrites=overwrites_cat)

        global _canal_chat_ia_id
        _canal_chat_ia_id = canal_chat.id

        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        }
        for uid in USUARIOS_APROBACION_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_sol[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = _obtener_canal_solicitudes(guild)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(
                NOMBRE_CANAL_SOLICITUDES_IA,
                category=cat,
                overwrites=overwrites_sol,
                reason="Canal privado solicitudes IA"
            )
        else:
            await canal_sol.edit(overwrites=overwrites_sol)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if isinstance(canal_rangos, discord.TextChannel):
            emb_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    "Pulsa el botón de abajo para **solicitar acceso** a la categoría y chat de Inteligencia Artificial "
                    "(o para quitarte el rol si ya lo tienes)."
                ),
                color=COLOR_IA
            )
            emb_rango.set_footer(text="CHARLETA⭐ • Acceso sujeto a aprobación")
            await canal_rangos.send(embed=emb_rango, view=VistaBotonRolIA())

        aviso = await ctx.send(f"Rol {rol_ia.mention}, permisos privados y canal {canal_sol.mention} configurados.")
        await asyncio.sleep(6)
        try:
            await aviso.delete()
        except Exception:
            pass

    async def _ejecutar_herramienta(message: discord.Message, nombre_fn: str, args: dict) -> str:
        guild = message.guild
        autor = message.author

        if nombre_fn == "consultar_servidor_fivem":
            srv_query = args.get("servidor", "")
            if not srv_query:
                resultados = []
                for nom, dat in servidores_fivem.items():
                    resultados.append(await _consultar_estado_fivem_texto(nom, dat))
                return "\n\n".join(resultados) if resultados else "No hay servidores configurados."
            nom, dat = _buscar_servidor_por_nombre(servidores_fivem, srv_query)
            if not nom:
                return f"No existe ningún servidor llamado '{srv_query}'. Disponibles: {', '.join(servidores_fivem.keys())}."
            return await _consultar_estado_fivem_texto(nom, dat)

        if nombre_fn == "consultar_reinicios_fivem":
            srv_query = args.get("servidor", "")
            return _calcular_reinicios_texto(servidores_fivem, srv_query)

        if nombre_fn == "avisar_jugar":
            juego_q = args.get("juego", "").strip().lower()
            if not juegos_cfg:
                return "No hay configuración de juegos cargada."
            juego_encontrado = None
            datos_juego = None
            for j_nom, j_dat in juegos_cfg.items():
                if juego_q == j_nom.lower() or juego_q in j_nom.lower() or j_nom.lower() in juego_q:
                    juego_encontrado = j_nom
                    datos_juego = j_dat
                    break
            if not juego_encontrado or not datos_juego:
                return f"Juego no encontrado. Disponibles: {', '.join(juegos_cfg.keys())}."

            if isinstance(autor, discord.Member) and guild:
                rol_id = datos_juego.get("rol_id")
                canal_id = datos_juego.get("canal_id")
                tiene_rol = any(r.id == rol_id for r in autor.roles) or autor.guild_permissions.administrator
                if not tiene_rol:
                    return f"No tienes el rol necesario para avisar en **{juego_encontrado}**."

                ahora_ts = datetime.datetime.now().timestamp()
                ult_user = cooldown_usuario.get(autor.id, 0)
                if ahora_ts - ult_user < tiempo_cd_usuario:
                    rest = int(tiempo_cd_usuario - (ahora_ts - ult_user))
                    return f"Estás en enfriamiento personal. Espera `{rest}s`."

                info_j = cooldown_juego.get(juego_encontrado, {"count": 0, "reset": 0})
                if ahora_ts > info_j.get("reset", 0):
                    info_j = {"count": 0, "reset": ahora_ts + tiempo_cd_juego}
                if info_j["count"] >= 2:
                    rest = int(info_j["reset"] - ahora_ts)
                    return f"El canal de **{juego_encontrado}** alcanzó el límite de avisos. Espera `{rest}s`."

                canal_dest = guild.get_channel(canal_id)
                if not isinstance(canal_dest, discord.TextChannel):
                    return f"No se encontró el canal de texto para **{juego_encontrado}**."

                cooldown_usuario[autor.id] = ahora_ts
                info_j["count"] += 1
                cooldown_juego[juego_encontrado] = info_j

                emb = discord.Embed(
                    title=f"🎮 ¡SE BUSCA GENTE PARA {juego_encontrado.upper()}!",
                    description=f"{autor.mention} está buscando gente para jugar a **{juego_encontrado}**.",
                    color=datos_juego.get("color", COLOR_IA)
                )
                emb.set_thumbnail(url=autor.display_avatar.url)
                await canal_dest.send(content=f"<@&{rol_id}>", embed=emb)
                return f"Aviso enviado en {canal_dest.mention} para **{juego_encontrado}**."

        if nombre_fn == "resetear_cooldowns":
            if not isinstance(autor, discord.Member) or not autor.guild_permissions.administrator:
                return "Permiso denegado. Solo administradores pueden resetear cooldowns."
            cooldown_usuario.clear()
            cooldown_juego.clear()
            return "Todos los cooldowns de usuario y juegos han sido reseteados."

        return "Herramienta desconocida."

    async def _responder_con_gemini(message: discord.Message, texto_usuario: str):
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")
            return

        client = genai.Client(api_key=api_key)

        declaraciones = [
            types.FunctionDeclaration(
                name="consultar_servidor_fivem",
                description="Consulta la IP de conexión (connect F8), jugadores conectados y cola de un servidor de FiveM (Origen LS, Oryzon RP, Check point) o de todos.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del servidor (ej. 'Origen LS', 'Oryzon RP', 'Check point') o vacío para ver todos."
                        )
                    }
                )
            ),
            types.FunctionDeclaration(
                name="consultar_reinicios_fivem",
                description="Consulta los horarios de reinicio y cuánto tiempo falta para el próximo reinicio de los servidores de FiveM.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del servidor o vacío para consultar todos."
                        )
                    }
                )
            ),
            types.FunctionDeclaration(
                name="avisar_jugar",
                description="Envía un aviso mencionando al rol de un juego (Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us) para buscar gente para jugar.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "juego": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del juego (ej. Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us)."
                        )
                    },
                    required=["juego"]
                )
            ),
            types.FunctionDeclaration(
                name="resetear_cooldowns",
                description="Resetea los tiempos de espera (cooldowns) de avisos de juegos. Solo para administradores.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={}
                )
            )
        ]

        ahora_es = datetime.datetime.now(ZONA_ES).strftime("%d/%m/%Y %H:%M")
        instruccion = (
            f"Eres CharletaBot, un asistente de IA en Discord. Fecha y hora actual en España: {ahora_es}. "
            "Responde en español de forma directa, clara, precisa y sin colegueo ni rodeos innecesarios. "
            "Si el usuario pide información general, dudas, explicaciones o cualquier tema externo, responde directamente con tu conocimiento. "
            "Si el usuario pide datos o acciones del servidor de Discord o FiveM (IPs, jugadores, reinicios, avisar para jugar, resetear cooldowns), usa las herramientas disponibles."
        )

        config = types.GenerateContentConfig(
            system_instruction=instruccion,
            tools=[types.Tool(function_declarations=declaraciones)],
            temperature=0.3
        )

        async with message.channel.typing():
            try:
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=MODELO_IA,
                    contents=texto_usuario,
                    config=config
                )

                if resp.function_calls:
                    salidas = []
                    for fc in resp.function_calls:
                        args = dict(fc.args) if fc.args else {}
                        res_fn = await _ejecutar_herramienta(message, fc.name, args)
                        salidas.append(res_fn)
                    texto_final = "\n\n".join(salidas)
                else:
                    texto_final = (resp.text or "Sin respuesta.").strip()

                if len(texto_final) > 1950:
                    texto_final = texto_final[:1950] + "..."

                await message.reply(texto_final, mention_author=False)
            except Exception as e:
                err_str = str(e)
                if len(err_str) > 350:
                    err_str = err_str[:350] + "..."
                await message.reply(f"⚠️ Error de IA ({type(e).__name__}): `{err_str}`", mention_author=False)

    @bot.listen("on_message")
    async def listener_ia_charleta(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = message.content.strip()
        if not contenido:
            return

        if contenido.startswith("!"):
            return

        en_canal_ia = _es_canal_chat_ia(message.channel)
        mencionado = bot.user in message.mentions if bot.user else False
        empieza_charleta = contenido.lower().startswith("charleta ") or contenido.lower() == "charleta"

        if en_canal_ia:
            texto_limpio = contenido
            if bot.user:
                texto_limpio = texto_limpio.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
            if texto_limpio.lower().startswith("charleta "):\
                texto_limpio = texto_limpio[9:].strip()
            if not texto_limpio:
                return
            await _responder_con_gemini(message, texto_limpio)
            return

        if mencionado or empieza_charleta:
            try:
                await message.delete()
            except Exception:
                pass
            canal_destino = None
            for ch in message.guild.text_channels:
                if _es_canal_chat_ia(ch):
                    canal_destino = ch
                    break
            destino_txt = canal_destino.mention if canal_destino else f"**#{NOMBRE_CANAL_CHAT_IA}**"
            aviso = await message.channel.send(f"{message.author.mention}, usa {destino_txt} para hablar con la IA.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
