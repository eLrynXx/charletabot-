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
COLOR_OK = 0x2ECC71
COLOR_ERR = 0xE74C3C

historial_chat = {}
solicitudes_pendientes = set()


def _obtener_servidores():
    main_mod = sys.modules.get("__main__")
    if main_mod and hasattr(main_mod, "SERVIDORES_FIVEM"):
        servs = getattr(main_mod, "SERVIDORES_FIVEM")
        for nombre, datos in servs.items():
            if isinstance(datos, dict):
                url_val = datos.get("url") or datos.get("url_join") or ""
                if url_val:
                    datos["url"] = url_val
                    datos["url_join"] = url_val
                if "color" not in datos:
                    datos["color"] = 0x2ECC71
                if "logo" not in datos:
                    datos["logo"] = None
                if "reinicios" not in datos:
                    datos["reinicios"] = []
        return servs
    return {}


def _normalizar_datos_servidor(nombre: str, enlace_o_ip: str, reinicios_lista: list[str] | None = None) -> dict:
    raw = (enlace_o_ip or "").strip()
    cfx_id = ""
    url_final = ""
    connect_final = ""

    m_url = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", raw, re.IGNORECASE)
    if m_url:
        cfx_id = m_url.group(1).lower()
        url_final = f"https://cfx.re/join/{cfx_id}"
        connect_final = f"connect cfx.re/join/{cfx_id}"
    elif re.fullmatch(r"[a-zA-Z0-9]{5,10}", raw):
        cfx_id = raw.lower()
        url_final = f"https://cfx.re/join/{cfx_id}"
        connect_final = f"connect cfx.re/join/{cfx_id}"
    else:
        limpio = raw.removeprefix("connect ").strip()
        connect_final = f"connect {limpio}" if limpio else ""
        url_final = limpio if limpio.startswith("http") else f"https://{limpio}" if limpio else "https://servers.fivem.net"

    horas_limpias = []
    if reinicios_lista:
        for h in reinicios_lista:
            m_h = re.search(r"(\d{1,2}:\d{2})", str(h))
            if m_h:
                partes = m_h.group(1).split(":")
                horas_limpias.append(f"{int(partes[0]):02d}:{int(partes[1]):02d}")

    return {
        "cfx_id": cfx_id,
        "url": url_final,
        "url_join": url_final,
        "connect": connect_final,
        "reinicios": horas_limpias,
        "color": 0x2ECC71,
        "logo": None,
    }


def _construir_embed_reinicios(servidores: dict) -> discord.Embed:
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO - SERVIDORES FIVEM",
        description="Horarios oficiales en **hora española (`Europe/Madrid`)**.\nUsa `!reinicios` en cualquier chat para ver la cuenta atrás exacta en vivo.",
        color=0x3498DB,
    )
    if not servidores:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
        return embed

    for nombre, info in servidores.items():
        horas = info.get("reinicios") or []
        connect_txt = info.get("connect") or "No configurado"
        if horas:
            horas_fmt = " • ".join(f"`{h}`" for h in horas)
        else:
            horas_fmt = "`Sin horarios fijos`"
        embed.add_field(
            name=f"🏙️ {nombre}",
            value=f"**Reinicios:** {horas_fmt}\n**F8:** `{connect_txt}`",
            inline=False,
        )
    embed.set_footer(text="CHARLETA⭐ • Actualizado automáticamente")
    return embed


async def _actualizar_canal_reinicios(bot: commands.Bot, guild: discord.Guild):
    canal = guild.get_channel(CANAL_REINICIOS_ID)
    if not canal:
        return
    servidores = _obtener_servidores()
    embed = _construir_embed_reinicios(servidores)
    try:
        async for msg in canal.history(limit=15):
            if msg.author.id == bot.user.id and msg.embeds:
                await msg.edit(embed=embed)
                return
        await canal.send(embed=embed)
    except Exception as e:
        print(f"⚠️ No se pudo actualizar #reinicios-fivem: {e}")


def _es_canal_ia(channel: discord.abc.GuildChannel) -> bool:
    if not channel or not getattr(channel, "name", None):
        return False
    nombre_low = channel.name.lower()
    if "ᴄʜᴀᴛ-ɪᴀ" in nombre_low or "chat-ia" in nombre_low:
        return True
    cat = getattr(channel, "category", None)
    if cat and "inteligencia artificial" in cat.name.lower():
        if "ɢᴜɪᴀ" not in nombre_low and "guia" not in nombre_low and "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ" not in nombre_low and "solicitudes" not in nombre_low:
            return True
    return False


# ==============================================================================
# VISTAS PERMANENTES DE SOLICITUD Y APROBACION DE ROL IA
# ==============================================================================

class VistaDecisionSolicitudIA(discord.ui.View):
    def __init__(self, user_id: int = 0):
        super().__init__(timeout=None)
        self.user_id = user_id

    def _extraer_user_id(self, interaction: discord.Interaction) -> int:
        if self.user_id:
            return self.user_id
        if interaction.message and interaction.message.embeds:
            footer = interaction.message.embeds[0].footer.text or ""
            m = re.search(r"ID:\s*(\d+)", footer)
            if m:
                return int(m.group(1))
        return 0

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅", custom_id="ia_sol_aceptar")
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("No tienes permiso para aprobar solicitudes.", ephemeral=True)
            return

        uid = self._extraer_user_id(interaction)
        solicitudes_pendientes.discard(uid)
        guild = interaction.guild
        miembro = guild.get_member(uid) if guild and uid else None
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA) if guild else None

        if miembro and rol_ia:
            try:
                await miembro.add_roles(rol_ia, reason=f"Acceso IA aprobado por {interaction.user}")
            except Exception as e:
                await interaction.response.send_message(f"Error asignando el rol: {e}", ephemeral=True)
                return

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        embed.color = COLOR_OK
        embed.add_field(name="Estado", value=f"✅ **Aprobado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=embed, view=self)

        if miembro:
            try:
                await miembro.send(f"✅ Tu solicitud de acceso a **{NOMBRE_ROL_IA}** en **{guild.name}** ha sido aprobada por **{interaction.user.display_name}**.")
            except Exception:
                pass

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌", custom_id="ia_sol_rechazar")
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("No tienes permiso para rechazar solicitudes.", ephemeral=True)
            return

        uid = self._extraer_user_id(interaction)
        solicitudes_pendientes.discard(uid)

        embed = interaction.message.embeds[0] if interaction.message.embeds else discord.Embed(title="Solicitud IA")
        embed.color = COLOR_ERR
        embed.add_field(name="Estado", value=f"❌ **Rechazado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=embed, view=self)


class VistaSolicitarRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Solicitar / Quitar acceso IA", style=discord.ButtonStyle.primary, emoji="🤖", custom_id="ia_pedir_rol_btn")
    async def btn_solicitar(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        miembro = interaction.user
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        if not rol_ia:
            await interaction.response.send_message("El rol de IA aún no está configurado. Un admin debe ejecutar `!rolia`.", ephemeral=True)
            return

        if rol_ia in miembro.roles:
            try:
                await miembro.remove_roles(rol_ia, reason="Usuario se quitó el rol IA")
                await interaction.response.send_message(f"Te has quitado el rol **{NOMBRE_ROL_IA}**.", ephemeral=True)
            except Exception as e:
                await interaction.response.send_message(f"No se pudo quitar el rol: {e}", ephemeral=True)
            return

        if miembro.id in solicitudes_pendientes:
            await interaction.response.send_message("⏳ Ya tienes una solicitud pendiente de revisión.", ephemeral=True)
            return

        canal_sol = discord.utils.get(guild.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_sol:
            await interaction.response.send_message("No se encuentra el canal de solicitudes. Avisa a un administrador.", ephemeral=True)
            return

        solicitudes_pendientes.add(miembro.id)
        embed = discord.Embed(
            title="📩 Nueva solicitud de acceso a IA",
            description=f"El usuario {miembro.mention} (`{miembro.name}`) solicita acceso al rol **{NOMBRE_ROL_IA}**.",
            color=COLOR_IA,
            timestamp=datetime.datetime.now(ZONA_HORARIA),
        )
        if miembro.display_avatar:
            embed.set_thumbnail(url=miembro.display_avatar.url)
        embed.set_footer(text=f"ID: {miembro.id}")

        await canal_sol.send(
            content=f"<@{ADMINS_SOLICITUDES_IA[0]}> <@{ADMINS_SOLICITUDES_IA[1]}>",
            embed=embed,
            view=VistaDecisionSolicitudIA(user_id=miembro.id),
        )
        await interaction.response.send_message("📩 **Solicitud enviada.** Te avisaremos cuando sea revisada.", ephemeral=True)


# ==============================================================================
# HERRAMIENTAS DE FUNCION PARA GEMINI
# ==============================================================================

def _obtener_herramientas_gemini():
    fn_consultar_servidor = types.FunctionDeclaration(
        name="consultar_servidor_fivem",
        description="Consulta la IP, comando connect, enlace cfx.re y horarios de reinicio de uno o todos los servidores de FiveM configurados.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "nombre_servidor": types.Schema(
                    type=types.Type.STRING,
                    description="Nombre del servidor a consultar (ej: Origen LS, Check point, Oryzon RP, FamilyRP) o 'todos'.",
                )
            },
            required=["nombre_servidor"],
        ),
    )

    fn_gestionar_servidor = types.FunctionDeclaration(
        name="añadir_o_editar_servidor_fivem",
        description="SOLO ADMINS. Añade un servidor nuevo a la lista del comando ip/estado/reinicios o actualiza sus horas de reinicio y actualiza el canal #reinicios-fivem.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre exacto del servidor (ej: FamilyRP)."),
                "enlace_o_connect": types.Schema(type=types.Type.STRING, description="Enlace cfx.re/join/xxxxx, código cfx o IP connect."),
                "horarios_reinicio": types.Schema(
                    type=types.Type.ARRAY,
                    items=types.Schema(type=types.Type.STRING),
                    description="Lista de horas de reinicio en formato HH:MM hora española (ej: ['04:00', '12:00', '20:00']).",
                ),
            },
            required=["nombre_servidor"],
        ),
    )

    fn_eliminar_servidor = types.FunctionDeclaration(
        name="eliminar_servidor_fivem",
        description="SOLO ADMINS. Elimina un servidor de FiveM de la lista activa y actualiza #reinicios-fivem.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor a eliminar.")
            },
            required=["nombre_servidor"],
        ),
    )

    fn_consultar_reinicios = types.FunctionDeclaration(
        name="calcular_proximos_reinicios",
        description="Calcula la hora española actual y cuánto falta exactamente para el próximo reinicio de cada servidor de FiveM.",
        parameters=types.Schema(type=types.Type.OBJECT, properties={}),
    )

    return [types.Tool(function_declarations=[
        fn_consultar_servidor,
        fn_gestionar_servidor,
        fn_eliminar_servidor,
        fn_consultar_reinicios,
    ])]


async def _ejecutar_herramienta(bot: commands.Bot, message: discord.Message, nombre_fn: str, args: dict) -> str:
    es_admin = message.author.guild_permissions.administrator or (message.author.id in ADMINS_SOLICITUDES_IA)
    servidores = _obtener_servidores()

    if nombre_fn == "consultar_servidor_fivem":
        buscado = (args.get("nombre_servidor") or "todos").strip().lower()
        if not servidores:
            return "No hay servidores configurados ahora mismo."
        if buscado in ("todos", "all", ""):
            res = []
            for k, v in servidores.items():
                res.append(f"- {k}: connect=`{v.get('connect')}` | url={v.get('url')} | reinicios={v.get('reinicios')}")
            return "\n".join(res)
        for k, v in servidores.items():
            if buscado in k.lower() or k.lower() in buscado:
                return f"Servidor {k}: connect=`{v.get('connect')}`, url={v.get('url')}, cfx_id={v.get('cfx_id')}, reinicios={v.get('reinicios')}"
        return f"No encontré ningún servidor llamado '{args.get('nombre_servidor')}'. Disponibles: {', '.join(servidores.keys())}"

    if nombre_fn == "añadir_o_editar_servidor_fivem":
        if not es_admin:
            return "Permiso denegado: solo los administradores pueden añadir o editar servidores."
        nombre = (args.get("nombre_servidor") or "").strip()
        enlace = (args.get("enlace_o_connect") or "").strip()
        horarios = args.get("horarios_reinicio")

        if not nombre:
            return "Falta el nombre del servidor."

        existente = None
        for k in list(servidores.keys()):
            if k.lower() == nombre.lower():
                existente = k
                break

        if existente:
            info = servidores[existente]
            if enlace:
                nuevo = _normalizar_datos_servidor(existente, enlace, horarios if horarios is not None else info.get("reinicios"))
                info.update(nuevo)
            elif horarios is not None:
                nuevo = _normalizar_datos_servidor(existente, info.get("url") or info.get("connect") or "", horarios)
                info["reinicios"] = nuevo["reinicios"]
            info["color"] = 0x2ECC71
            await _actualizar_canal_reinicios(bot, message.guild)
            return f"Servidor '{existente}' actualizado correctamente: connect=`{info.get('connect')}`, reinicios={info.get('reinicios')}. Canal #reinicios-fivem actualizado."
        else:
            if not enlace:
                return f"Falta el enlace cfx.re/join/xxxxx o IP connect para crear '{nombre}'. Pídeselo al usuario."
            datos = _normalizar_datos_servidor(nombre, enlace, horarios or [])
            servidores[nombre] = datos
            await _actualizar_canal_reinicios(bot, message.guild)
            return f"Servidor '{nombre}' añadido a la lista del comando ip/estado/reinicios: connect=`{datos['connect']}`, url={datos['url']}, reinicios={datos['reinicios']}. Canal #reinicios-fivem actualizado."

    if nombre_fn == "eliminar_servidor_fivem":
        if not es_admin:
            return "Permiso denegado: solo los administradores pueden eliminar servidores."
        buscado = (args.get("nombre_servidor") or "").strip().lower()
        for k in list(servidores.keys()):
            if k.lower() == buscado or buscado in k.lower():
                del servidores[k]
                await _actualizar_canal_reinicios(bot, message.guild)
                return f"Servidor '{k}' eliminado y #reinicios-fivem actualizado."
        return f"No se encontró el servidor '{args.get('nombre_servidor')}'."

    if nombre_fn == "calcular_proximos_reinicios":
        ahora = datetime.datetime.now(ZONA_HORARIA)
        lineas = [f"Hora española actual: {ahora.strftime('%H:%M:%S')}"]
        for k, v in servidores.items():
            horas = v.get("reinicios") or []
            if not horas:
                lineas.append(f"- {k}: Sin reinicios programados.")
                continue
            deltas = []
            for h_str in horas:
                hh, mm = map(int, h_str.split(":"))
                objetivo = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
                if objetivo <= ahora:
                    objetivo += datetime.timedelta(days=1)
                diff = int((objetivo - ahora).total_seconds() // 60)
                deltas.append((diff, h_str))
            deltas.sort()
            mins, prox = deltas[0]
            lineas.append(f"- {k}: Próximo a las {prox} (en {mins // 60}h {mins % 60}m). Todos: {', '.join(horas)}")
        return "\n".join(lineas)

    return "Función desconocida."


# ==============================================================================
# REGISTRO PRINCIPAL DEL MODULO EN BOT.PY
# ==============================================================================

def registrar_ia(bot: commands.Bot, **kwargs):

    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx: commands.Context, accion: str = "crear"):
        guild = ctx.guild
        accion = accion.lower().strip()

        if accion == "borrar":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if cat:
                for ch in list(cat.channels):
                    await ch.delete(reason="Borrado de categoría IA")
                await cat.delete(reason="Borrado de categoría IA")
            await ctx.send("🗑️ Categoría y canales de IA eliminados.", delete_after=6)
            try:
                await ctx.message.delete()
            except Exception:
                pass
            return

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            overwrites_guia = {
                guild.default_role: discord.PermissionOverwrite(send_messages=False, view_channel=True),
                guild.me: discord.PermissionOverwrite(send_messages=True, view_channel=True),
            }
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=overwrites_guia)
            embed_guia = discord.Embed(
                title="🤖 GUÍA DE CHARLETA IA",
                description=(
                    f"Habla directamente en {canal_guia.mention.replace(NOMBRE_CANAL_GUIA_IA, NOMBRE_CANAL_CHAT_IA)} sin necesidad de poner comandos ni prefijos.\n\n"
                    "**¿Qué puedes hacer?**\n"
                    "• Preguntar cualquier duda general, pedir textos, resúmenes o ideas.\n"
                    "• Adjuntar **capturas o imágenes** para que las analice (ej. horarios de reinicio o errores).\n"
                    "• Consultar IPs, estado y reinicios de FiveM (*\"dame la ip de Origen LS\"*, *\"cuándo reinicia Check point\"*).\n"
                    "• **Admins:** Añadir o editar servidores y actualizar `#reinicios-fivem` hablándole normal."
                ),
                color=COLOR_IA,
            )
            await canal_guia.send(embed=embed_guia)

        canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)

        await ctx.send(f"✅ Canales de IA listos en **{NOMBRE_CATEGORIA_IA}** ({canal_chat.mention}).", delete_after=8)
        try:
            await ctx.message.delete()
        except Exception:
            pass

    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        guild = ctx.guild

        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA), reason="Rol acceso IA")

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
        if canal_guia:
            ow_guia = dict(overwrites_cat)
            ow_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
            await canal_guia.edit(overwrites=ow_guia)

        canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
        if canal_chat:
            await canal_chat.edit(overwrites=overwrites_cat)

        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        }
        for admin_id in ADMINS_SOLICITUDES_IA:
            miembro_adm = guild.get_member(admin_id)
            if miembro_adm:
                overwrites_sol[miembro_adm] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(NOMBRE_CANAL_SOLICITUDES_IA, category=cat, overwrites=overwrites_sol)
        else:
            await canal_sol.edit(overwrites=overwrites_sol)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos:
            embed_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    f"Pulsa el botón de abajo para solicitar acceso al rol **{NOMBRE_ROL_IA}** y desbloquear la categoría de Inteligencia Artificial.\n"
                    "*(Tu solicitud será revisada por administración).*"
                ),
                color=COLOR_IA,
            )
            await canal_rangos.send(embed=embed_rango, view=VistaSolicitarRolIA())

        await ctx.send(f"✅ Rol **{NOMBRE_ROL_IA}**, canal privado {canal_sol.mention} y botón en <#1476985011650691172> configurados.", delete_after=8)
        try:
            await ctx.message.delete()
        except Exception:
            pass

    @bot.listen("on_ready")
    async def _on_ready_ia():
        bot.add_view(VistaSolicitarRolIA())
        bot.add_view(VistaDecisionSolicitudIA())
        print("✅ Vistas permanentes de IA registradas.")

    @bot.listen("on_message")
    async def _on_message_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = (message.content or "").strip()
        if contenido.startswith("!"):
            return

        en_canal_ia = _es_canal_ia(message.channel)
        mencionado = bot.user in message.mentions
        prefijo_charleta = contenido.lower().startswith("charleta ") or contenido.lower() == "charleta"

        if not en_canal_ia:
            if mencionado or prefijo_charleta:
                canal_dest = None
                for ch in message.guild.text_channels:
                    if _es_canal_ia(ch):
                        canal_dest = ch
                        break
                if canal_dest:
                    try:
                        await message.delete()
                    except Exception:
                        pass
                    await message.channel.send(
                        f"{message.author.mention} usa {canal_dest.mention} para hablar con la IA.",
                        delete_after=6,
                    )
            return

        texto_usuario = contenido
        if mencionado:
            texto_usuario = texto_usuario.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()
        if texto_usuario.lower().startswith("charleta "):
            texto_usuario = texto_usuario[9:].strip()
        elif texto_usuario.lower() == "charleta":
            texto_usuario = ""

        imagenes_adjuntas = [
            att for att in message.attachments
            if (att.content_type and att.content_type.startswith("image/"))
            or att.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
        ]

        if not texto_usuario and not imagenes_adjuntas:
            return

        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")
            return

        servidores_actuales = _obtener_servidores()
        lista_servs_txt = ", ".join(servidores_actuales.keys()) if servidores_actuales else "Ninguno"
        es_admin = message.author.guild_permissions.administrator or (message.author.id in ADMINS_SOLICITUDES_IA)

        instrucciones_sistema = (
            "Eres Charleta IA, el asistente de inteligencia artificial del servidor de Discord CHARLETA⭐. "
            "Tu tono es natural, directo y cercano, sin exagerar ni sonar robótico ni demasiado colegueo. Vas al grano. "
            "Respondes a cualquier pregunta general (dudas, texto, análisis de imágenes, etc.) y también gestionas funciones del servidor.\n\n"
            "CONOCIMIENTO DEL SERVIDOR CHARLETA⭐:\n"
            f"- Servidores FiveM activos ahora mismo: {lista_servs_txt}.\n"
            "- Comando `ip`: Abre un desplegable con los servidores destacados de FiveM; al elegir uno muestra su `connect` para F8, jugadores en vivo y botón directo.\n"
            "- Comando `!estado`: Muestra estado y cola en vivo de los servidores.\n"
            "- Comando `!reinicios`: Muestra cuánto falta en hora española para el próximo reinicio de cada servidor.\n"
            "- Comando `jugar [juego]`: Lanza aviso con botón de unirse en el canal de ese juego (requiere tener el rol del juego; tiene cooldown de 1m30s por usuario y 10m tras 2 avisos).\n"
            "- Cuevas de voz: Al entrar en el canal creador de voz se crea una cueva privada con botones para cambiar nombre, límite, cerrar/abrir y expulsar.\n\n"
            "REGLAS DE GESTIÓN DE SERVIDORES:\n"
            f"- El usuario actual {'SÍ es administrador' if es_admin else 'NO es administrador'}.\n"
            "- Si un administrador pide añadir un servidor nuevo y NO te ha dado el enlace `cfx.re/join/xxxxx` (o código cfx / IP connect), pregúntaselo de forma natural antes de llamar a la herramienta. Si tampoco te dio horas de reinicio, puedes añadirlo sin reinicios o preguntarle si quiere ponerle alguno.\n"
            "- Si el usuario sube una imagen (por ejemplo una captura con horarios de reinicio o datos de un servidor), extrae la información de la imagen y actúa en consecuencia."
        )

        async with message.channel.typing():
            try:
                client = genai.Client(api_key=api_key)
                partes_mensaje = []

                if texto_usuario:
                    partes_mensaje.append(texto_usuario)
                else:
                    partes_mensaje.append("Analiza esta imagen y dime qué ves o ejecuta lo que corresponda.")

                for img in imagenes_adjuntas[:3]:
                    img_bytes = await img.read()
                    mime = img.content_type or "image/png"
                    partes_mensaje.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))

                uid = message.author.id
                hist = historial_chat.setdefault(uid, [])
                hist.append(types.Content(role="user", parts=[
                    types.Part.from_text(text=p) if isinstance(p, str) else p for p in partes_mensaje
                ]))
                if len(hist) > 12:
                    hist[:] = hist[-12:]

                config = types.GenerateContentConfig(
                    system_instruction=instrucciones_sistema,
                    tools=_obtener_herramientas_gemini(),
                    temperature=0.6,
                )

                response = await asyncio.to_thread(
                    client.models.generate_content,
                    model=MODELO_IA,
                    contents=hist,
                    config=config,
                )

                vueltas = 0
                while response.function_calls and vueltas < 4:
                    vueltas += 1
                    hist.append(response.candidates[0].content)
                    respuestas_fn = []

                    for fc in response.function_calls:
                        resultado_str = await _ejecutar_herramienta(bot, message, fc.name, dict(fc.args or {}))
                        respuestas_fn.append(
                            types.Part.from_function_response(
                                name=fc.name,
                                response={"result": resultado_str},
                            )
                        )

                    hist.append(types.Content(role="user", parts=respuestas_fn))
                    response = await asyncio.to_thread(
                        client.models.generate_content,
                        model=MODELO_IA,
                        contents=hist,
                        config=config,
                    )

                texto_final = (response.text or "").strip()
                if not texto_final:
                    texto_final = "Hecho."

                hist.append(types.Content(role="model", parts=[types.Part.from_text(text=texto_final)]))

                if len(texto_final) <= 1950:
                    await message.reply(texto_final, mention_author=False)
                else:
                    for i in range(0, len(texto_final), 1950):
                        await message.channel.send(texto_final[i:i + 1950])

            except Exception as e:
                await message.reply(f"⚠️ Error al procesar con la IA: `{type(e).__name__}: {e}`", mention_author=False)

    print("✅ Módulo ia_charleta cargado correctamente.")
