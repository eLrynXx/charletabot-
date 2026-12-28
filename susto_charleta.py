import asyncio
import re
import discord
from discord.ext import commands

ID_DUENO = 1476943581276147743
USUARIOS_AUTORIZADOS_SUSTO = {1476943581276147743, 933767465580777513, 722233828671881267}


def _es_autorizado_susto(user_id: int) -> bool:
    return user_id in USUARIOS_AUTORIZADOS_SUSTO


def _es_dueno(user_id: int) -> bool:
    return user_id == ID_DUENO


def _es_rol_separador(nombre: str) -> bool:
    limpio = nombre.strip()
    if not limpio:
        return True
    # Detecta separadores como "--------------", "-------Bots-------", "═══", etc.
    sin_simbolos = re.sub(r"[\s\-_=•·~─━═]+", "", limpio)
    if not sin_simbolos:
        return True
    if limpio.startswith("---") and limpio.endswith("---"):
        return True
    return False


def _obtener_roles_asignables(guild: discord.Guild) -> list[discord.Role]:
    bot_member = guild.me
    if not bot_member:
        return []
    top_pos = bot_member.top_role.position
    roles_validos = []
    # Ordenados de arriba a abajo en la jerarquia del servidor
    for role in reversed(guild.roles):
        if role.is_default():
            continue
        if role.managed:
            continue
        if role.position >= top_pos:
            continue
        if _es_rol_separador(role.name):
            continue
        roles_validos.append(role)
    # Discord permite hasta 4 filas de Select (4 * 25 = 100 roles) dejando 1 fila para los botones
    return roles_validos[:100]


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


class SelectorRolesSolicitud(discord.ui.Select):
    def __init__(self, roles_grupo: list[discord.Role], bloque_idx: int, total_bloques: int):
        self.bloque_idx = bloque_idx
        opciones = []
        for role in roles_grupo[:25]:
            etiqueta = role.name[:100] if role.name else f"Rol {role.id}"
            opciones.append(
                discord.SelectOption(
                    label=etiqueta,
                    value=str(role.id),
                    description=f"ID: {role.id}",
                )
            )
        rango_txt = f" (Bloque {bloque_idx + 1}/{total_bloques})" if total_bloques > 1 else ""
        super().__init__(
            placeholder=f"🎭 Selecciona roles para asignar{rango_txt}...",
            min_values=0,
            max_values=len(opciones),
            options=opciones,
            row=bloque_idx,
        )

    async def callback(self, interaction: discord.Interaction):
        if not _es_dueno(interaction.user.id):
            await interaction.response.send_message("❌ No tienes permiso para usar este panel.", ephemeral=True)
            return

        vista: VistaSolicitudEntrada = self.view
        vista.seleccion_por_bloque[self.bloque_idx] = [int(v) for v in self.values]

        todos_ids = vista.obtener_todos_roles_seleccionados()
        if todos_ids:
            nombres = []
            for rid in todos_ids:
                r = vista.guild.get_role(rid)
                if r:
                    nombres.append(f"`{r.name}`")
            resumen = ", ".join(nombres) if nombres else f"{len(todos_ids)} rol(es)"
            await interaction.response.send_message(
                f"✅ Roles marcados para asignar al aceptar: {resumen}",
                ephemeral=True,
            )
        else:
            await interaction.response.send_message(
                "ℹ️ Has desmarcado todos los roles de este desplegable.",
                ephemeral=True,
            )


class VistaSolicitudEntrada(discord.ui.View):
    def __init__(self, bot: commands.Bot, guild: discord.Guild, user_id: int, user_tag: str):
        super().__init__(timeout=None)
        self.bot = bot
        self.guild = guild
        self.user_id = user_id
        self.user_tag = user_tag
        self.seleccion_por_bloque: dict[int, list[int]] = {}

        roles_disponibles = _obtener_roles_asignables(guild)
        bloques = [roles_disponibles[i:i + 25] for i in range(0, len(roles_disponibles), 25)]
        bloques = bloques[:4]  # Máximo 4 filas de Select (100 roles) + 1 fila para botones = 5 filas

        for idx, bloque in enumerate(bloques):
            if bloque:
                self.add_item(SelectorRolesSolicitud(bloque, idx, len(bloques)))

        fila_botones = len(bloques)
        btn_aceptar = discord.ui.Button(
            label="Aceptar solicitud",
            style=discord.ButtonStyle.success,
            emoji="✅",
            row=fila_botones,
        )
        btn_denegar = discord.ui.Button(
            label="Denegar solicitud",
            style=discord.ButtonStyle.danger,
            emoji="❌",
            row=fila_botones,
        )
        btn_aceptar.callback = self._on_aceptar
        btn_denegar.callback = self._on_denegar
        self.add_item(btn_aceptar)
        self.add_item(btn_denegar)

    def obtener_todos_roles_seleccionados(self) -> list[int]:
        resultado = []
        for idx in sorted(self.seleccion_por_bloque.keys()):
            for rid in self.seleccion_por_bloque[idx]:
                if rid not in resultado:
                    resultado.append(rid)
        return resultado

    def _desactivar_todo(self):
        for item in self.children:
            item.disabled = True

    async def _asignar_roles_tras_entrar(self, role_ids: list[int]) -> tuple[list[str], list[str]]:
        if not role_ids:
            return [], []

        roles_obj = [self.guild.get_role(rid) for rid in role_ids]
        roles_obj = [r for r in roles_obj if r is not None]
        if not roles_obj:
            return [], []

        # Esperar brevemente hasta que Discord sincronice al miembro tras aprobar la solicitud
        member = None
        for _ in range(8):
            member = self.guild.get_member(self.user_id)
            if member is None:
                try:
                    member = await self.guild.fetch_member(self.user_id)
                except Exception:
                    member = None
            if member is not None:
                break
            await asyncio.sleep(1.0)

        if member is None:
            return [], [r.name for r in roles_obj]

        asignados = []
        fallidos = []
        for rol in roles_obj:
            try:
                await member.add_roles(rol, reason="Roles asignados al aprobar solicitud de entrada")
                asignados.append(rol.name)
            except Exception:
                fallidos.append(rol.name)

        return asignados, fallidos

    async def _on_aceptar(self, interaction: discord.Interaction):
        if not _es_dueno(interaction.user.id):
            await interaction.response.send_message("❌ No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return

        await interaction.response.defer()
        roles_seleccionados = self.obtener_todos_roles_seleccionados()

        try:
            await self.bot.http.request(
                discord.http.Route(
                    "PATCH",
                    "/guilds/{guild_id}/requests/@me/{user_id}",
                    guild_id=self.guild.id,
                    user_id=self.user_id,
                ),
                json={"action": "APPROVED"},
            )
        except Exception:
            try:
                await self.bot.http.request(
                    discord.http.Route(
                        "PATCH",
                        "/guilds/{guild_id}/member-verification-requests/{user_id}",
                        guild_id=self.guild.id,
                        user_id=self.user_id,
                    ),
                    json={"action": "APPROVED"},
                )
            except Exception as e:
                await interaction.followup.send(
                    f"⚠️ No se pudo aprobar en Discord (quizá ya fue gestionada o expiró): `{type(e).__name__}: {e}`",
                    ephemeral=True,
                )
                return

        asignados, fallidos = await self._asignar_roles_tras_entrar(roles_seleccionados)

        self._desactivar_todo()
        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud de entrada")
        embed.color = discord.Color.green()
        embed.add_field(name="Estado", value=f"✅ **ACEPTADA** por <@{interaction.user.id}>", inline=False)

        if asignados:
            embed.add_field(
                name="🎭 Roles asignados",
                value=", ".join(f"`{n}`" for n in asignados),
                inline=False,
            )
        if fallidos:
            embed.add_field(
                name="⚠️ Roles no asignados",
                value=", ".join(f"`{n}`" for n in fallidos),
                inline=False,
            )

        await interaction.message.edit(embed=embed, view=self)

    async def _on_denegar(self, interaction: discord.Interaction):
        if not _es_dueno(interaction.user.id):
            await interaction.response.send_message("❌ No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            await self.bot.http.request(
                discord.http.Route(
                    "PATCH",
                    "/guilds/{guild_id}/requests/@me/{user_id}",
                    guild_id=self.guild.id,
                    user_id=self.user_id,
                ),
                json={"action": "REJECTED"},
            )
        except Exception:
            try:
                await self.bot.http.request(
                    discord.http.Route(
                        "PATCH",
                        "/guilds/{guild_id}/member-verification-requests/{user_id}",
                        guild_id=self.guild.id,
                        user_id=self.user_id,
                    ),
                    json={"action": "REJECTED"},
                )
            except Exception as e:
                await interaction.followup.send(
                    f"⚠️ No se pudo rechazar en Discord (quizá ya fue gestionada o expiró): `{type(e).__name__}: {e}`",
                    ephemeral=True,
                )
                return

        self._desactivar_todo()
        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud de entrada")
        embed.color = discord.Color.red()
        embed.add_field(name="Estado", value=f"❌ **DENEGADA** por <@{interaction.user.id}>", inline=False)
        await interaction.message.edit(embed=embed, view=self)


def _limpiar_id(texto: str) -> str:
    return texto.strip().replace("<@", "").replace("!", "").replace(">", "")


def registrar_susto(bot: commands.Bot):
    if getattr(bot, "_susto_charleta_registrado", False):
        return
    bot._susto_charleta_registrado = True

    @bot.command(name="susto")
    async def cmd_susto(ctx: commands.Context, objetivo: str = ""):
        if not _es_autorizado_susto(ctx.author.id):
            return

        if ctx.guild is not None:
            try:
                await ctx.message.delete()
            except Exception:
                pass

        limpio = _limpiar_id(objetivo)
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

        try:
            invitacion = await canal.create_invite(
                max_age=max(0, minutos) * 60,
                max_uses=max(0, usos),
                unique=True,
                reason="Invitación privada solicitada por el dueño",
            )
            duracion_txt = f"{minutos} min" if minutos > 0 else "Permanente"
            usos_txt = str(usos) if usos > 0 else "Ilimitados"
            await ctx.author.send(
                f"🔗 **Enlace de invitación para {guild.name}:**\n{invitacion.url}\n"
                f"*(Usos: `{usos_txt}` | Duración: `{duracion_txt}`)*"
            )
        except Exception as e:
            await ctx.author.send(f"❌ No pude crear la invitación: `{type(e).__name__}: {e}`")

    @bot.command(name="desmutear", aliases=["unmute"])
    async def cmd_desmutear(ctx: commands.Context, objetivo: str = ""):
        if not _es_dueno(ctx.author.id):
            return

        if ctx.guild is not None:
            try:
                await ctx.message.delete()
            except Exception:
                pass

        limpio = _limpiar_id(objetivo)
        target_id = int(limpio) if limpio.isdigit() else ctx.author.id

        servidores = [ctx.guild] if ctx.guild is not None else list(bot.guilds)
        procesado = False

        for g in servidores:
            member = g.get_member(target_id)
            if member is None:
                try:
                    member = await g.fetch_member(target_id)
                except Exception:
                    member = None
            if member is None:
                continue

            cambios = []
            try:
                if member.voice and (member.voice.mute or member.voice.deaf):
                    await member.edit(mute=False, deaf=False, reason="Desmuteo privado")
                    cambios.append("silencio/ensordecimiento de voz quitado")
            except Exception:
                pass

            try:
                if member.is_timed_out():
                    await member.timeout(None, reason="Desaislado privado")
                    cambios.append("aislamiento temporal quitado")
            except Exception:
                pass

            if cambios:
                procesado = True
                if ctx.guild is None:
                    await ctx.author.send(
                        f"🔊 Listo en **{g.name}** para **{member.display_name}**: {', '.join(cambios)}."
                    )

        if not procesado and ctx.guild is None:
            await ctx.author.send("ℹ️ No tenías ningún muteo de servidor ni aislamiento activo ahora mismo.")

    async def _enviar_solicitud_a_dueno(guild: discord.Guild, user: discord.abc.User, respuestas: list):
        dueno = bot.get_user(ID_DUENO)
        if dueno is None:
            try:
                dueno = await bot.fetch_user(ID_DUENO)
            except Exception:
                return

        creada_ts = int(user.created_at.timestamp()) if getattr(user, "created_at", None) else None
        antiguedad = f"<t:{creada_ts}:R> (<t:{creada_ts}:D>)" if creada_ts else "Desconocida"

        embed = discord.Embed(
            title="📩 Nueva solicitud de entrada al servidor",
            description=f"**Servidor:** {guild.name}",
            color=discord.Color.blurple(),
        )
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(name="👤 Usuario", value=f"{user.mention} (`{user}`)", inline=True)
        embed.add_field(name="🆔 ID", value=f"`{user.id}`", inline=True)
        embed.add_field(name="📅 Cuenta creada", value=antiguedad, inline=False)

        if respuestas:
            for idx, item in enumerate(respuestas, start=1):
                pregunta = getattr(item, "label", None) or getattr(item, "question", None) or f"Pregunta {idx}"
                resp = getattr(item, "response", None) or getattr(item, "value", None) or str(item)
                if isinstance(resp, list):
                    resp = ", ".join(str(x) for x in resp) if resp else "*(Sin respuesta)*"
                embed.add_field(
                    name=f"❓ {str(pregunta)[:250]}",
                    value=str(resp)[:1000] if resp else "*(Sin respuesta)*",
                    inline=False,
                )
        else:
            embed.add_field(name="📝 Formulario", value="*(Sin preguntas o sin respuestas adjuntas)*", inline=False)

        roles_count = len(_obtener_roles_asignables(guild))
        embed.set_footer(text=f"Roles asignables cargados en desplegables: {roles_count} (máx. 100)")

        vista = VistaSolicitudEntrada(bot, guild, user.id, str(user))
        try:
            await dueno.send(embed=embed, view=vista)
        except Exception:
            pass

    @bot.listen("on_member_join_request")
    async def listener_join_request(request):
        try:
            status = str(getattr(request, "status", "")).lower()
            if status and "submitted" not in status and "pending" not in status:
                return
            guild = getattr(request, "guild", None)
            user = getattr(request, "user", None)
            if not guild or not user:
                return
            respuestas = getattr(request, "form_responses", None) or getattr(request, "responses", None) or []
            await _enviar_solicitud_a_dueno(guild, user, list(respuestas))
        except Exception:
            pass


def registrar_comandos_susto(bot: commands.Bot):
    registrar_susto(bot)


def setup(bot: commands.Bot):
    registrar_susto(bot)
