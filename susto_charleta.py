import asyncio
import datetime
import discord
from discord.ext import commands

USUARIOS_AUTORIZADOS_SUSTO = {1476943581276147743, 933767465580777513, 722233828671881267}
DUENO_PRINCIPAL_ID = 1476943581276147743

_SOLICITUDES_NOTIFICADAS: set[str] = set()
_ROLES_PENDIENTES_POR_USUARIO: dict[tuple[int, int], list[int]] = {}


def _es_autorizado(user_id: int) -> bool:
    return user_id in USUARIOS_AUTORIZADOS_SUSTO


def _es_dueno(user_id: int) -> bool:
    return user_id == DUENO_PRINCIPAL_ID


def _es_rol_separador(nombre: str) -> bool:
    limpio = nombre.strip()
    if not limpio:
        return True
    caracteres_sin_relleno = limpio.replace("-", "").replace("_", "").replace("=", "").replace("•", "").replace(" ", "")
    if not caracteres_sin_relleno:
        return True
    if limpio.startswith("---") or limpio.endswith("---"):
        solo_letras = "".join(c for c in limpio if c.isalnum())
        if len(solo_letras) <= 8 and ("bot" in solo_letras.lower() or len(solo_letras) == 0):
            return True
    return False


def _obtener_roles_asignables(guild: discord.Guild) -> list[discord.Role]:
    bot_member = guild.me
    if not bot_member:
        return []
    top_bot_pos = bot_member.top_role.position
    roles_validos = []
    for role in reversed(guild.roles):
        if role.is_default() or role.managed:
            continue
        if role.position >= top_bot_pos:
            continue
        if _es_rol_separador(role.name):
            continue
        roles_validos.append(role)
    return roles_validos[:100]


async def _aplicar_roles_usuario(guild: discord.Guild, user_id: int, role_ids: list[int]) -> list[str]:
    if not role_ids:
        return []

    member = guild.get_member(user_id)
    if member is None:
        for _ in range(8):
            await asyncio.sleep(1.0)
            member = guild.get_member(user_id)
            if member is None:
                try:
                    member = await guild.fetch_member(user_id)
                except Exception:
                    member = None
            if member is not None:
                break

    if member is None:
        _ROLES_PENDIENTES_POR_USUARIO[(guild.id, user_id)] = list(role_ids)
        return []

    roles_a_dar = []
    nombres_dados = []
    bot_top = guild.me.top_role.position if guild.me else 0
    for rid in role_ids:
        role = guild.get_role(rid)
        if role and not role.managed and not role.is_default() and role.position < bot_top:
            roles_a_dar.append(role)
            nombres_dados.append(role.name)

    if roles_a_dar:
        try:
            await member.add_roles(*roles_a_dar, reason="Roles asignados al aprobar solicitud de ingreso")
        except Exception:
            for r in roles_a_dar:
                try:
                    await member.add_roles(r, reason="Roles asignados al aprobar solicitud de ingreso")
                except Exception:
                    pass
    return nombres_dados


class SelectorRolesSolicitud(discord.ui.Select):
    def __init__(self, roles_bloque: list[discord.Role], indice_bloque: int, total_bloques: int):
        self.indice_bloque = indice_bloque
        options = []
        for role in roles_bloque:
            etiqueta = role.name[:100]
            options.append(
                discord.SelectOption(
                    label=etiqueta,
                    value=str(role.id),
                    description=f"ID: {role.id}"[:100],
                )
            )

        placeholder = (
            f"🎭 Elegir roles (Bloque {indice_bloque + 1}/{total_bloques})..."
            if total_bloques > 1
            else "🎭 Elegir roles para asignar al entrar (opcional)..."
        )
        super().__init__(
            placeholder=placeholder,
            min_values=0,
            max_values=len(options),
            options=options,
            custom_id=f"sel_roles_sol_{indice_bloque}",
        )

    async def callback(self, interaction: discord.Interaction):
        if not _es_dueno(interaction.user.id):
            await interaction.response.send_message("❌ No tienes permiso.", ephemeral=True)
            return
        vista = self.view
        if isinstance(vista, VistaSolicitudIngreso):
            vista.seleccion_por_bloque[self.indice_bloque] = [int(v) for v in self.values]
        total = sum(len(v) for v in vista.seleccion_por_bloque.values()) if isinstance(vista, VistaSolicitudIngreso) else len(self.values)
        await interaction.response.send_message(
            f"✅ Roles marcados en este bloque: **{len(self.values)}** (Total seleccionados: **{total}**). Pulsa **✅ Aceptar solicitud** cuando estés listo.",
            ephemeral=True,
        )


class VistaSolicitudIngreso(discord.ui.View):
    def __init__(
        self,
        bot: commands.Bot,
        guild: discord.Guild,
        user_id: int,
        request_id: str | None = None,
        es_prueba: bool = False,
    ):
        super().__init__(timeout=None)
        self.bot = bot
        self.guild = guild
        self.user_id = user_id
        self.request_id = request_id
        self.es_prueba = es_prueba
        self.seleccion_por_bloque: dict[int, list[int]] = {}

        roles_disponibles = _obtener_roles_asignables(guild)
        bloques = [roles_disponibles[i : i + 25] for i in range(0, len(roles_disponibles), 25)][:4]
        for idx, bloque in enumerate(bloques):
            if bloque:
                self.add_item(SelectorRolesSolicitud(bloque, idx, len(bloques)))

    def _recopilar_roles_elegidos(self) -> list[int]:
        resultado = []
        for ids in self.seleccion_por_bloque.values():
            for rid in ids:
                if rid not in resultado:
                    resultado.append(rid)
        return resultado

    @discord.ui.button(label="✅ Aceptar solicitud", style=discord.ButtonStyle.success, row=4)
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not _es_dueno(interaction.user.id):
            await interaction.response.send_message("❌ Solo el dueño autorizado puede usar esto.", ephemeral=True)
            return

        await interaction.response.defer()
        roles_elegidos = self._recopilar_roles_elegidos()

        if self.es_prueba:
            nombres = []
            for rid in roles_elegidos:
                r = self.guild.get_role(rid)
                if r:
                    nombres.append(f"`{r.name}`")
            resumen_roles = ", ".join(nombres) if nombres else "Ninguno"
            for child in self.children:
                child.disabled = True
            embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Prueba")
            embed.color = discord.Color.green()
            embed.add_field(
                name="🧪 Resultado de prueba",
                value=f"✅ Simulación aprobada.\n🎭 Roles que se habrían asignado: {resumen_roles}",
                inline=False,
            )
            await interaction.message.edit(embed=embed, view=self)
            return

        aprobado = False
        error_txt = ""

        try:
            route = discord.http.Route(
                "PUT",
                "/guilds/{guild_id}/requests/{user_id}",
                guild_id=self.guild.id,
                user_id=self.user_id,
            )
            await self.bot.http.request(route, json={"action": "APPROVED"})
            aprobado = True
        except Exception as e1:
            error_txt = f"{type(e1).__name__}: {e1}"

        if not aprobado and self.request_id:
            try:
                route_alt = discord.http.Route(
                    "PATCH",
                    "/guilds/{guild_id}/join-requests/{request_id}",
                    guild_id=self.guild.id,
                    request_id=self.request_id,
                )
                await self.bot.http.request(route_alt, json={"status": "APPROVED"})
                aprobado = True
            except Exception as e2:
                error_txt = f"{type(e2).__name__}: {e2}"

        if not aprobado:
            await interaction.followup.send(
                f"⚠️ No se pudo aprobar automáticamente la solicitud (puede que ya estuviera aceptada, cancelada o expirada).\nDetalle: `{error_txt}`",
                ephemeral=True,
            )
            return

        nombres_asignados = await _aplicar_roles_usuario(self.guild, self.user_id, roles_elegidos)
        for child in self.children:
            child.disabled = True

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud aprobada")
        embed.color = discord.Color.green()
        txt_roles = ", ".join(f"`{n}`" for n in nombres_asignados) if nombres_asignados else (
            "Pendientes de aplicar al sincronizar entrada" if roles_elegidos else "Ninguno adicional"
        )
        embed.add_field(
            name="✅ Estado final",
            value=f"**ACEPTADA** por <@{interaction.user.id}>\n🎭 **Roles asignados:** {txt_roles}",
            inline=False,
        )
        await interaction.message.edit(embed=embed, view=self)

    @discord.ui.button(label="❌ Denegar solicitud", style=discord.ButtonStyle.danger, row=4)
    async def btn_denegar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not _es_dueno(interaction.user.id):
            await interaction.response.send_message("❌ Solo el dueño autorizado puede usar esto.", ephemeral=True)
            return

        await interaction.response.defer()

        if self.es_prueba:
            for child in self.children:
                child.disabled = True
            embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Prueba")
            embed.color = discord.Color.red()
            embed.add_field(name="🧪 Resultado de prueba", value="❌ Simulación denegada.", inline=False)
            await interaction.message.edit(embed=embed, view=self)
            return

        denegado = False
        error_txt = ""

        try:
            route = discord.http.Route(
                "PUT",
                "/guilds/{guild_id}/requests/{user_id}",
                guild_id=self.guild.id,
                user_id=self.user_id,
            )
            await self.bot.http.request(route, json={"action": "REJECTED"})
            denegado = True
        except Exception as e1:
            error_txt = f"{type(e1).__name__}: {e1}"

        if not denegado and self.request_id:
            try:
                route_alt = discord.http.Route(
                    "PATCH",
                    "/guilds/{guild_id}/join-requests/{request_id}",
                    guild_id=self.guild.id,
                    request_id=self.request_id,
                )
                await self.bot.http.request(route_alt, json={"status": "REJECTED"})
                denegado = True
            except Exception as e2:
                error_txt = f"{type(e2).__name__}: {e2}"

        if not denegado:
            await interaction.followup.send(
                f"⚠️ No se pudo denegar automáticamente la solicitud.\nDetalle: `{error_txt}`",
                ephemeral=True,
            )
            return

        for child in self.children:
            child.disabled = True

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud denegada")
        embed.color = discord.Color.red()
        embed.add_field(
            name="❌ Estado final",
            value=f"**DENEGADA** por <@{interaction.user.id}>",
            inline=False,
        )
        await interaction.message.edit(embed=embed, view=self)


async def _enviar_panel_solicitud_md(
    bot: commands.Bot,
    guild: discord.Guild,
    user_id: int,
    form_responses: list[dict],
    request_id: str | None = None,
    user_data_raw: dict | None = None,
    es_prueba: bool = False,
):
    dueno = bot.get_user(DUENO_PRINCIPAL_ID)
    if dueno is None:
        try:
            dueno = await bot.fetch_user(DUENO_PRINCIPAL_ID)
        except Exception:
            return

    usuario = bot.get_user(user_id)
    if usuario is None:
        try:
            usuario = await bot.fetch_user(user_id)
        except Exception:
            usuario = None

    if usuario is not None:
        nombre_mostrar = f"{usuario.display_name} (`@{usuario.name}`)"
        avatar_url = usuario.display_avatar.url
        creada_ts = int(usuario.created_at.timestamp())
        antiguedad_txt = f"<t:{creada_ts}:F> (<t:{creada_ts}:R>)"
    else:
        raw_u = user_data_raw or {}
        uname = raw_u.get("username", "Desconocido")
        gname = raw_u.get("global_name") or uname
        nombre_mostrar = f"{gname} (`@{uname}`)"
        avatar_url = None
        antiguedad_txt = "No disponible"

    titulo = "🧪 PRUEBA DE PANEL DE SOLICITUD" if es_prueba else "📩 Nueva solicitud para entrar al servidor"
    embed = discord.Embed(
        title=titulo,
        description=f"Servidor: **{guild.name}**",
        color=discord.Color.blurple(),
        timestamp=datetime.datetime.now(datetime.timezone.utc),
    )
    if avatar_url:
        embed.set_thumbnail(url=avatar_url)

    embed.add_field(name="👤 Solicitante", value=f"{nombre_mostrar}\n<@{user_id}>", inline=True)
    embed.add_field(name="🆔 ID Numérica", value=f"`{user_id}`", inline=True)
    embed.add_field(name="📅 Cuenta creada", value=antiguedad_txt, inline=False)

    if form_responses:
        bloque_respuestas = []
        for idx, item in enumerate(form_responses, start=1):
            pregunta = item.get("label") or item.get("question") or f"Pregunta {idx}"
            respuesta = item.get("response")
            if isinstance(respuesta, list):
                respuesta_txt = ", ".join(str(x) for x in respuesta) if respuesta else "(Sin respuesta)"
            elif isinstance(respuesta, bool):
                respuesta_txt = "Sí" if respuesta else "No"
            elif respuesta is None or str(respuesta).strip() == "":
                respuesta_txt = "(Sin respuesta)"
            else:
                respuesta_txt = str(respuesta)
            bloque_respuestas.append(f"**{idx}. {pregunta}**\n> {respuesta_txt}")

        texto_final = "\n\n".join(bloque_respuestas)
        if len(texto_final) > 1000:
            texto_final = texto_final[:997] + "..."
        embed.add_field(name="📝 Respuestas al formulario", value=texto_final, inline=False)
    else:
        embed.add_field(
            name="📝 Respuestas al formulario",
            value="*(El usuario envió la solicitud sin preguntas adicionales o sin texto)*",
            inline=False,
        )

    vista = VistaSolicitudIngreso(
        bot=bot,
        guild=guild,
        user_id=user_id,
        request_id=request_id,
        es_prueba=es_prueba,
    )
    await dueno.send(embed=embed, view=vista)


async def _ejecutar_susto_voz(guild: discord.Guild, target: discord.Member) -> tuple[bool, str]:
    if not target.voice or not target.voice.channel:
        return False, f"❌ **{target.display_name}** no está conectado en ningún canal de voz ahora mismo."

    canal_original = target.voice.channel
    categoria = canal_original.category

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False, connect=False),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            connect=True,
            move_members=True,
            manage_channels=True,
        ),
        target: discord.PermissionOverwrite(view_channel=True, connect=True),
    }

    salas_creadas = []
    try:
        for _ in range(4):
            sala = await guild.create_voice_channel(
                name=".",
                category=categoria,
                overwrites=overwrites,
                reason="Susto temporal",
            )
            salas_creadas.append(sala)

        if not salas_creadas:
            return False, "❌ No pude crear las salas temporales."

        ruta = [
            salas_creadas[0],
            salas_creadas[1],
            salas_creadas[2],
            salas_creadas[3],
            salas_creadas[1],
            salas_creadas[3],
            salas_creadas[0],
            salas_creadas[2],
        ]

        for sala_destino in ruta:
            if not target.voice or not target.voice.channel:
                break
            try:
                await target.move_to(sala_destino, reason="Susto temporal")
                await asyncio.sleep(0.25)
            except Exception:
                break

        if target.voice and target.voice.channel and canal_original:
            try:
                await target.move_to(canal_original, reason="Fin susto temporal")
            except Exception:
                pass

        return True, f"👻 Susto completado a **{target.display_name}** en **{guild.name}**."
    except Exception as e:
        return False, f"❌ Error ejecutando el susto: `{type(e).__name__}: {e}`"
    finally:
        for sala in salas_creadas:
            try:
                await sala.delete(reason="Limpieza susto temporal")
            except Exception:
                pass


def registrar_susto(bot: commands.Bot):
    if getattr(bot, "_susto_modulo_registrado", False):
        return
    bot._susto_modulo_registrado = True

    @bot.listen("on_socket_response")
    async def _escuchar_solicitudes_raw(msg: dict):
        if not isinstance(msg, dict):
            return
        evento = msg.get("t")
        if evento not in ("GUILD_JOIN_REQUEST_CREATE", "GUILD_JOIN_REQUEST_UPDATE"):
            return

        data = msg.get("d") or {}
        req = data.get("request") if isinstance(data.get("request"), dict) else data
        status = str(req.get("status") or data.get("status") or "").upper()
        if status != "SUBMITTED":
            return

        guild_id_raw = req.get("guild_id") or data.get("guild_id")
        user_id_raw = req.get("user_id") or data.get("user_id")
        if not guild_id_raw or not user_id_raw:
            return

        guild_id = int(guild_id_raw)
        user_id = int(user_id_raw)
        request_id = str(req.get("id") or data.get("id") or f"{guild_id}:{user_id}")
        clave_unica = f"{guild_id}:{user_id}:{request_id}"

        if clave_unica in _SOLICITUDES_NOTIFICADAS:
            return
        _SOLICITUDES_NOTIFICADAS.add(clave_unica)

        guild = bot.get_guild(guild_id)
        if guild is None:
            try:
                guild = await bot.fetch_guild(guild_id)
            except Exception:
                return

        form_responses = req.get("form_responses") or data.get("form_responses") or []
        user_data_raw = req.get("user") or data.get("user")
        await _enviar_panel_solicitud_md(
            bot=bot,
            guild=guild,
            user_id=user_id,
            form_responses=form_responses,
            request_id=request_id,
            user_data_raw=user_data_raw,
            es_prueba=False,
        )

    @bot.listen("on_member_join")
    async def _aplicar_roles_pendientes_al_entrar(member: discord.Member):
        clave = (member.guild.id, member.id)
        pendientes = _ROLES_PENDIENTES_POR_USUARIO.pop(clave, None)
        if pendientes:
            await _aplicar_roles_usuario(member.guild, member.id, pendientes)

    @bot.command(name="testsolicitud")
    async def cmd_test_solicitud(ctx: commands.Context):
        if not _es_dueno(ctx.author.id):
            return

        if ctx.guild is not None:
            try:
                await ctx.message.delete()
            except Exception:
                pass

        guild = ctx.guild or (bot.guilds[0] if bot.guilds else None)
        if not guild:
            await ctx.author.send("❌ No encontré ningún servidor activo.")
            return

        respuestas_ejemplo = [
            {"label": "¿Quién te ha invitado al servidor?", "response": "Me invitó el dueño para jugar"},
            {"label": "¿Aceptas las normas de convivencia?", "response": "Sí, acepto"},
        ]
        await _enviar_panel_solicitud_md(
            bot=bot,
            guild=guild,
            user_id=ctx.author.id,
            form_responses=respuestas_ejemplo,
            request_id="test_preview",
            es_prueba=True,
        )
        if ctx.guild is not None:
            try:
                await ctx.author.send("📩 Te he enviado aquí arriba la vista previa del panel de solicitudes.")
            except Exception:
                pass

    @bot.command(name="susto")
    async def cmd_susto(ctx: commands.Context, objetivo: str = ""):
        if not _es_autorizado(ctx.author.id):
            return

        if ctx.guild is not None:
            try:
                await ctx.message.delete()
            except Exception:
                pass

        limpio = objetivo.strip().replace("<@", "").replace("!", "").replace(">", "")
        if not limpio.isdigit():
            if ctx.guild is None:
                await ctx.send("❌ Uso por privado: `!susto <ID_DEL_USUARIO>`")
            return

        target_id = int(limpio)

        if ctx.guild is not None:
            member = ctx.guild.get_member(target_id)
            if member is None:
                try:
                    member = await ctx.guild.fetch_member(target_id)
                except Exception:
                    member = None
            if member is None:
                return
            await _ejecutar_susto_voz(ctx.guild, member)
            return

        encontrado = False
        for g in bot.guilds:
            member = g.get_member(target_id)
            if member is None:
                try:
                    member = await g.fetch_member(target_id)
                except Exception:
                    member = None
            if member and member.voice and member.voice.channel:
                encontrado = True
                _, msg_res = await _ejecutar_susto_voz(g, member)
                await ctx.send(msg_res)
                break

        if not encontrado:
            await ctx.send("❌ Ese usuario no está conectado en ningún canal de voz ahora mismo.")

    @bot.command(name="invitacion", aliases=["invi"])
    async def cmd_invitacion(ctx: commands.Context, usos: int = 1, minutos: int = 60):
        if not _es_dueno(ctx.author.id):
            return

        if ctx.guild is not None:
            try:
                await ctx.message.delete()
            except Exception:
                pass

        guild = ctx.guild or (bot.guilds[0] if bot.guilds else None)
        if not guild:
            await ctx.author.send("❌ No encontré ningún servidor activo.")
            return

        canal = next(
            (c for c in guild.text_channels if c.permissions_for(guild.me).create_instant_invite),
            None,
        )
        if not canal:
            await ctx.author.send("❌ No tengo permiso para crear invitaciones en ningún canal.")
            return

        invitacion = await canal.create_invite(
            max_age=max(0, minutos) * 60,
            max_uses=max(0, usos),
            unique=True,
            reason="Invitación privada solicitada por el dueño",
        )

        duracion_txt = f"{minutos} min" if minutos > 0 else "Sin caducidad"
        usos_txt = str(usos) if usos > 0 else "Ilimitados"
        await ctx.author.send(
            f"🔗 **Enlace de invitación para {guild.name}:**\n{invitacion.url}\n"
            f"*(Usos: `{usos_txt}` | Duración: `{duracion_txt}`)*"
        )

    @bot.command(name="desmutear", aliases=["unmute"])
    async def cmd_desmutear(ctx: commands.Context, objetivo: str = ""):
        if not _es_dueno(ctx.author.id):
            return

        if ctx.guild is not None:
            try:
                await ctx.message.delete()
            except Exception:
                pass

        limpio = objetivo.strip().replace("<@", "").replace("!", "").replace(">", "")
        target_id = int(limpio) if limpio.isdigit() else ctx.author.id

        servidores = [ctx.guild] if ctx.guild is not None else list(bot.guilds)
        procesado = False

        for g in servidores:
            if g is None:
                continue
            member = g.get_member(target_id)
            if member is None:
                try:
                    member = await g.fetch_member(target_id)
                except Exception:
                    member = None
            if member is None:
                continue

            cambios = []
            if member.voice and (member.voice.mute or member.voice.deaf):
                try:
                    await member.edit(mute=False, deaf=False, reason="Desmuteo privado por dueño")
                    cambios.append("voz desmuteada y desensordecida")
                except Exception:
                    pass

            if member.is_timed_out():
                try:
                    await member.timeout(None, reason="Retirada de aislamiento por dueño")
                    cambios.append("aislamiento retirado")
                except Exception:
                    pass

            if cambios or target_id == ctx.author.id:
                procesado = True
                detalle = ", ".join(cambios) if cambios else "no tenías muteo ni aislamiento activo"
                try:
                    await ctx.author.send(f"🔊 **{member.display_name}** en **{g.name}**: {detalle}.")
                except Exception:
                    pass
                break

        if not procesado:
            try:
                await ctx.author.send("❌ No encontré a ese usuario en el servidor.")
            except Exception:
                pass


def setup(bot: commands.Bot):
    registrar_susto(bot)


def registrar_comandos_susto(bot: commands.Bot):
    registrar_susto(bot)
