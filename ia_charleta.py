import os
import re
import time
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import discord
from discord.ext import commands
from google import genai
from google.genai import types

ZONA_ES = ZoneInfo("Europe/Madrid")
CANAL_RANGOS_ID = 1476985011650691172
ADMINS_SOLICITUD_IDS = {1476943581276147743, 933767465580777513}

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖・ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖・ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES_IA = "📩・ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

COLORES_JUEGO_IA = {
    "FiveM": 0x00B0F4,
    "Fortnite": 0x9B59B6,
    "REPO": 0xE67E22,
    "Minecraft": 0x2ECC71,
    "Valorant": 0xFF4655,
    "Phasmofobia": 0x95A5A6,
    "Dead By Daylight": 0x992D22,
    "LoL": 0x1ABC9C,
    "Among Us": 0xE74C3C,
}

def _es_admin_ia(member: discord.Member) -> bool:
    if member.id in ADMINS_SOLICITUD_IDS:
        return True
    return member.guild_permissions.administrator or member.guild_permissions.manage_guild

def _obtener_canal_chat_ia(guild: discord.Guild):
    for ch in guild.text_channels:
        if ch.name == NOMBRE_CANAL_CHAT_IA or "ᴄʜᴀᴛ-ɪᴀ" in ch.name or "chat-ia" in ch.name.lower():
            return ch
    return None

def _obtener_canal_solicitudes_ia(guild: discord.Guild):
    for ch in guild.text_channels:
        if ch.name == NOMBRE_CANAL_SOLICITUDES_IA or "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name or "solicitudes-ia" in ch.name.lower():
            return ch
    return None

def _obtener_o_crear_rol_ia(guild: discord.Guild):
    for r in guild.roles:
        if r.name == NOMBRE_ROL_IA or r.name.lower() in ("ia", "🤖 ia"):
            return r
    return None

class VistaDecisionSolicitudIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_id_solicitante(self, embed: discord.Embed):
        if embed.footer and embed.footer.text:
            m = re.search(r"ID:\s*(\d+)", embed.footer.text)
            if m:
                return int(m.group(1))
        for field in embed.fields:
            m = re.search(r"(\d{17,20})", str(field.value))
            if m:
                return int(m.group(1))
        return None

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅", custom_id="ia_sol_aceptar_v1")
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUD_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("No tienes permiso para gestionar esta solicitud.", ephemeral=True)
            return

        if not interaction.message or not interaction.message.embeds:
            await interaction.response.send_message("No se encontró la solicitud.", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        user_id = self._extraer_id_solicitante(embed)
        guild = interaction.guild
        miembro = guild.get_member(user_id) if (guild and user_id) else None
        rol_ia = _obtener_o_crear_rol_ia(guild) if guild else None

        if miembro and rol_ia:
            try:
                await miembro.add_roles(rol_ia, reason=f"Aprobado por {interaction.user}")
            except Exception as e:
                await interaction.response.send_message(f"Error asignando rol: {e}", ephemeral=True)
                return

        nuevo_embed = embed.copy()
        nuevo_embed.color = 0x2ECC71
        nuevo_embed.add_field(
            name="Estado",
            value=f"✅ **Aprobado por {interaction.user.mention}**",
            inline=False
        )
        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=nuevo_embed, view=self)

        if miembro:
            try:
                canal_ia = _obtener_canal_chat_ia(guild)
                mencion_canal = canal_ia.mention if canal_ia else "el canal de IA"
                await miembro.send(f"✅ Tu solicitud de acceso a **Charleta IA** en **{guild.name}** ha sido aprobada. Ya puedes usar {mencion_canal}.")
            except Exception:
                pass

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌", custom_id="ia_sol_rechazar_v1")
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUD_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("No tienes permiso para gestionar esta solicitud.", ephemeral=True)
            return

        if not interaction.message or not interaction.message.embeds:
            await interaction.response.send_message("No se encontró la solicitud.", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        user_id = self._extraer_id_solicitante(embed)
        guild = interaction.guild
        miembro = guild.get_member(user_id) if (guild and user_id) else None

        nuevo_embed = embed.copy()
        nuevo_embed.color = 0xE74C3C
        nuevo_embed.add_field(
            name="Estado",
            value=f"❌ **Rechazado por {interaction.user.mention}**",
            inline=False
        )
        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=nuevo_embed, view=self)

        if miembro:
            try:
                await miembro.send(f"❌ Tu solicitud de acceso a **Charleta IA** en **{guild.name}** ha sido rechazada.")
            except Exception:
                pass

class VistaSolicitudAccesoIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.pendientes = set()

    @discord.ui.button(label="Solicitar / Quitar acceso IA", style=discord.ButtonStyle.primary, emoji="🤖", custom_id="ia_pedir_rol_v1")
    async def btn_solicitar_ia(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        rol_ia = _obtener_o_crear_rol_ia(guild)
        if not rol_ia:
            try:
                rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color.blurple(), reason="Rol acceso IA")
            except Exception as e:
                await interaction.response.send_message(f"Error con el rol de IA: {e}", ephemeral=True)
                return

        if rol_ia in member.roles:
            try:
                await member.remove_roles(rol_ia, reason="Usuario se quitó rol IA")
                self.pendientes.discard(member.id)
                await interaction.response.send_message("🤖 Te has quitado el rol de acceso a la IA.", ephemeral=True)
            except Exception as e:
                await interaction.response.send_message(f"No se pudo quitar el rol: {e}", ephemeral=True)
            return

        if member.id in self.pendientes:
            await interaction.response.send_message("⏳ Ya tienes una solicitud pendiente de revisión.", ephemeral=True)
            return

        canal_sol = _obtener_canal_solicitudes_ia(guild)
        if not canal_sol:
            await interaction.response.send_message("⚠️ No está configurado el canal de solicitudes. Avisa a un administrador para que ejecute `!rolia`.", ephemeral=True)
            return

        self.pendientes.add(member.id)
        embed = discord.Embed(
            title="📩 Nueva solicitud de acceso a Charleta IA",
            description=f"El usuario {member.mention} (`{member.name}`) solicita acceso a la categoría y chat de Inteligencia Artificial.",
            color=0x5865F2,
            timestamp=datetime.now(ZONA_ES)
        )
        if member.display_avatar:
            embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="Usuario", value=f"{member.mention}", inline=True)
        embed.add_field(name="ID", value=f"`{member.id}`", inline=True)
        embed.set_footer(text=f"ID: {member.id}")

        menciones_admins = " ".join(f"<@{uid}>" for uid in ADMINS_SOLICITUD_IDS)
        await canal_sol.send(content=menciones_admins, embed=embed, view=VistaDecisionSolicitudIA())
        await interaction.response.send_message("📩 Solicitud enviada correctamente. Recibirás aviso cuando sea revisada.", ephemeral=True)

def registrar_ia(bot: commands.Bot, **kwargs):
    juegos_cfg = kwargs.get("juegos", {})
    servidores_cfg = kwargs.get("servidores", {})
    cd_usuario_cfg = kwargs.get("cd_usuario", {})
    cd_juego_cfg = kwargs.get("cd_juego", {})
    avisos_juego_cfg = kwargs.get("avisos_juego", {})
    consultar_fivem_fn = kwargs.get("consultar_fivem", None)

    bot.add_view(VistaSolicitudAccesoIA())
    bot.add_view(VistaDecisionSolicitudIA())

    def _crear_cliente_gemini():
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return None
        return genai.Client(api_key=api_key)

    async def _asegurar_estructura_ia(guild: discord.Guild):
        rol_ia = _obtener_o_crear_rol_ia(guild)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color.blurple(), reason="Rol acceso IA")

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True),
            rol_ia: discord.PermissionOverwrite(view_channel=True),
        }
        for uid in ADMINS_SOLICITUD_IDS:
            m = guild.get_member(uid)
            if m:
                overwrites_cat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        categoria = None
        for cat in guild.categories:
            if cat.name == NOMBRE_CATEGORIA_IA or "INTELIGENCIA ARTIFICIAL" in cat.name.upper():
                categoria = cat
                break

        if not categoria:
            categoria = await guild.create_category(NOMBRE_CATEGORIA_IA, overwrites=overwrites_cat)
        else:
            await categoria.edit(overwrites=overwrites_cat)

        overwrites_guia = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
        }
        for uid in ADMINS_SOLICITUD_IDS:
            m = guild.get_member(uid)
            if m:
                overwrites_guia[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        canal_guia = None
        for ch in categoria.text_channels:
            if ch.name == NOMBRE_CANAL_GUIA_IA or "ɢᴜɪᴀ-ɪᴀ" in ch.name or "guia-ia" in ch.name.lower():
                canal_guia = ch
                break
        if not canal_guia:
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=categoria, overwrites=overwrites_guia)
        else:
            await canal_guia.edit(overwrites=overwrites_guia)

        overwrites_chat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True, manage_messages=True),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        }
        for uid in ADMINS_SOLICITUD_IDS:
            m = guild.get_member(uid)
            if m:
                overwrites_chat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        canal_chat = None
        for ch in categoria.text_channels:
            if ch.name == NOMBRE_CANAL_CHAT_IA or "ᴄʜᴀᴛ-ɪᴀ" in ch.name or "chat-ia" in ch.name.lower():
                canal_chat = ch
                break
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=categoria, overwrites=overwrites_chat)
        else:
            await canal_chat.edit(overwrites=overwrites_chat)

        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True, manage_messages=True),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
        }
        for r in guild.roles:
            if r != guild.default_role and r != rol_ia and not r.managed:
                overwrites_sol[r] = discord.PermissionOverwrite(view_channel=False)
        for uid in ADMINS_SOLICITUD_IDS:
            m = guild.get_member(uid)
            if m:
                overwrites_sol[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = None
        for ch in categoria.text_channels:
            if ch.name == NOMBRE_CANAL_SOLICITUDES_IA or "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name or "solicitudes-ia" in ch.name.lower():
                canal_sol = ch
                break
        if not canal_sol:
            canal_sol = await guild.create_text_channel(NOMBRE_CANAL_SOLICITUDES_IA, category=categoria, overwrites=overwrites_sol)
        else:
            await canal_sol.edit(overwrites=overwrites_sol)

        return categoria, canal_guia, canal_chat, canal_sol, rol_ia

    async def _publicar_guia_ia(canal_guia: discord.TextChannel, canal_chat: discord.TextChannel):
        await canal_guia.purge(limit=10)
        embed = discord.Embed(
            title="🤖 GUÍA DE CHARLETA IA",
            description=(
                f"Usa {canal_chat.mention} para hablar directamente con la IA (no hace falta escribir ningún prefijo dentro de ese canal).\n\n"
                "**📌 Consultas generales (con búsqueda web en directo):**\n"
                "• Pregunta cualquier duda, datos actuales, el tiempo en cualquier ciudad, resúmenes o ayuda técnica.\n\n"
                "**⚡ Órdenes rápidas del servidor:**\n"
                "• *«Dame la IP y estado de Origen LS»*\n"
                "• *«¿Cuándo reinicia Check point?»*\n"
                "• *«Avisa a los de Valorant que buscamos gente»*\n"
                "• *«Resetea los cooldowns»* *(Solo Admins)*"
            ),
            color=0x5865F2
        )
        embed.set_footer(text="CHARLETA ⭐ • Respuestas directas y ejecución de órdenes")
        await canal_guia.send(embed=embed)

    @bot.command(name="canalesia")
    async def cmd_canales_ia(ctx: commands.Context, accion: str = "crear"):
        if not isinstance(ctx.author, discord.Member) or not _es_admin_ia(ctx.author):
            return
        try:
            await ctx.message.delete()
        except Exception:
            pass

        accion = accion.lower().strip()
        if accion == "crear":
            _, canal_guia, canal_chat, _, _ = await _asegurar_estructura_ia(ctx.guild)
            await _publicar_guia_ia(canal_guia, canal_chat)
            await ctx.send(f"✅ Categoría y canales de IA listos en {canal_chat.mention}.", delete_after=8)
        elif accion == "borrar":
            for cat in ctx.guild.categories:
                if cat.name == NOMBRE_CATEGORIA_IA or "INTELIGENCIA ARTIFICIAL" in cat.name.upper():
                    for ch in cat.channels:
                        await ch.delete()
                    await cat.delete()
            await ctx.send("🗑️ Categoría y canales de IA eliminados.", delete_after=8)

    @bot.command(name="rolia")
    async def cmd_rol_ia(ctx: commands.Context):
        if not isinstance(ctx.author, discord.Member) or not _es_admin_ia(ctx.author):
            return
        try:
            await ctx.message.delete()
        except Exception:
            pass

        _, canal_guia, canal_chat, canal_sol, rol_ia = await _asegurar_estructura_ia(ctx.guild)
        await _publicar_guia_ia(canal_guia, canal_chat)

        canal_rangos = ctx.guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos and isinstance(canal_rangos, discord.TextChannel):
            embed = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    "Pulsa el botón de abajo para solicitar acceso a la categoría y chat de **Inteligencia Artificial**.\n"
                    "• Tu solicitud será revisada por los administradores.\n"
                    "• Si ya tienes el rol puesto y pulsas el botón, se te quitará."
                ),
                color=0x5865F2
            )
            embed.set_footer(text="CHARLETA ⭐ • Control de acceso IA")
            await canal_rangos.send(embed=embed, view=VistaSolicitudAccesoIA())

        await ctx.send(
            f"✅ Rol {rol_ia.mention} configurado, canal privado {canal_sol.mention} blindado y botón enviado a <#{CANAL_RANGOS_ID}>.",
            delete_after=10
        )

    def _buscar_servidor(nombre: str):
        n = nombre.lower().strip()
        for k, v in servidores_cfg.items():
            if n in k.lower() or k.lower() in n:
                return k, v
        return None, None

    def _buscar_juego(nombre: str):
        n = nombre.lower().strip()
        aliases = {
            "valo": "Valorant",
            "lol": "LoL",
            "league": "LoL",
            "dbd": "Dead By Daylight",
            "phasmo": "Phasmofobia",
            "among": "Among Us",
            "mc": "Minecraft",
            "fivem": "FiveM",
            "gta": "FiveM",
            "fort": "Fortnite",
            "repo": "REPO",
        }
        if n in aliases and aliases[n] in juegos_cfg:
            return aliases[n], juegos_cfg[aliases[n]]
        for k, v in juegos_cfg.items():
            if n in k.lower() or k.lower() in n:
                return k, v
        return None, None

    async def _ejecutar_herramienta_ia(nombre_fn: str, args: dict, message: discord.Message) -> str:
        guild = message.guild
        member = message.author

        if nombre_fn == "consultar_servidor_fivem":
            srv_req = str(args.get("servidor", ""))
            nombre_srv, info = _buscar_servidor(srv_req)
            if not nombre_srv:
                disponibles = ", ".join(servidores_cfg.keys()) if servidores_cfg else "ninguno"
                return f"Servidor '{srv_req}' no encontrado. Disponibles: {disponibles}."
            codigo = info.get("codigo", "")
            connect_cmd = info.get("connect", f"connect {codigo}")
            estado_txt = "Desconocido"
            jugadores_txt = "No disponible"
            if consultar_fivem_fn and codigo:
                try:
                    res = await consultar_fivem_fn(codigo)
                    if res and res.get("online"):
                        estado_txt = "ONLINE"
                        jug = res.get("jugadores")
                        max_j = res.get("max")
                        jugadores_txt = f"{jug}/{max_j}" if jug is not None else "Protegido"
                    elif res and res.get("protegido"):
                        estado_txt = "ONLINE (Protegido)"
                        jugadores_txt = "Protegido"
                    else:
                        estado_txt = "OFFLINE o reiniciando"
                except Exception:
                    pass
            return (
                f"Servidor: {nombre_srv} | Estado: {estado_txt} | Jugadores: {jugadores_txt} | "
                f"Comando F8: `{connect_cmd}` | Enlace directo: https://cfx.re/join/{codigo}"
            )

        if nombre_fn == "consultar_reinicios_fivem":
            srv_req = str(args.get("servidor", "")).strip()
            ahora = datetime.now(ZONA_ES)
            lineas = []
            objetivos = servidores_cfg.items()
            if srv_req:
                k, v = _buscar_servidor(srv_req)
                if k:
                    objetivos = [(k, v)]
            for nombre_srv, info in objetivos:
                horas = info.get("reinicios", [])
                if not horas:
                    lineas.append(f"{nombre_srv}: sin horarios configurados.")
                    continue
                candidatos = []
                for h_str in horas:
                    try:
                        hh, mm = map(int, h_str.split(":"))
                        dt_obj = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
                        if dt_obj <= ahora:
                            dt_obj = dt_obj + timedelta(days=1)
                        diff = int((dt_obj - ahora).total_seconds())
                        candidatos.append((diff, h_str))
                    except Exception:
                        pass
                if candidatos:
                    candidatos.sort()
                    seg, h_prox = candidatos[0]
                    hrs = seg // 3600
                    mins = (seg % 3600) // 60
                    lineas.append(f"{nombre_srv}: próximo a las {h_prox} (en {hrs}h {mins}m) | Horarios: {', '.join(horas)}")
            return "\n".join(lineas) if lineas else "No hay horarios de reinicio registrados."

        if nombre_fn == "avisar_jugar":
            juego_req = str(args.get("juego", ""))
            nombre_j, info_j = _buscar_juego(juego_req)
            if not nombre_j:
                return f"Juego '{juego_req}' no encontrado. Disponibles: {', '.join(juegos_cfg.keys())}."
            rol_id = info_j.get("rol")
            canal_id = info_j.get("canal")
            emoji_j = info_j.get("emoji", "🎮")
            rol = guild.get_role(rol_id) if guild else None
            if rol and isinstance(member, discord.Member) and rol not in member.roles:
                return f"No tienes el rol {rol.name}. Póntelo primero en <#{CANAL_RANGOS_ID}>."

            ahora_ts = time.time()
            fin_cd_user = cd_usuario_cfg.get(member.id, 0)
            if ahora_ts < fin_cd_user:
                rest = int(fin_cd_user - ahora_ts)
                return f"Tienes cooldown personal activo. Espera {rest} segundos."

            fin_cd_juego = cd_juego_cfg.get(nombre_j, 0)
            if ahora_ts < fin_cd_juego:
                rest = int(fin_cd_juego - ahora_ts)
                return f"El canal de {nombre_j} está bloqueado por cooldown. Quedan {rest // 60}m {rest % 60}s."

            canal_dest = guild.get_channel(canal_id) if guild else None
            if not canal_dest:
                return f"No se encontró el canal de destino para {nombre_j}."

            cd_usuario_cfg[member.id] = ahora_ts + 90
            cuenta = avisos_juego_cfg.get(nombre_j, 0) + 1
            avisos_juego_cfg[nombre_j] = cuenta
            if cuenta >= 2:
                cd_juego_cfg[nombre_j] = ahora_ts + 600
                avisos_juego_cfg[nombre_j] = 0

            embed = discord.Embed(
                title=f"{emoji_j} ¡Se busca gente para {nombre_j}!",
                description=f"{member.mention} está buscando equipo para darle a **{nombre_j}**. ¡Meteos a llamada!",
                color=COLORES_JUEGO_IA.get(nombre_j, 0x5865F2),
                timestamp=datetime.now(ZONA_ES)
            )
            if member.display_avatar:
                embed.set_thumbnail(url=member.display_avatar.url)
            mencion_rol = rol.mention if rol else ""
            await canal_dest.send(content=mencion_rol, embed=embed)
            return f"Aviso enviado correctamente a {canal_dest.mention} para {nombre_j}."

        if nombre_fn == "resetear_cooldowns":
            if not isinstance(member, discord.Member) or not _es_admin_ia(member):
                return "Permiso denegado: solo administradores pueden resetear cooldowns."
            juego_req = str(args.get("juego", "")).strip()
            if juego_req:
                nombre_j, _ = _buscar_juego(juego_req)
                if nombre_j:
                    cd_juego_cfg.pop(nombre_j, None)
                    avisos_juego_cfg.pop(nombre_j, None)
                    return f"Cooldown de {nombre_j} reseteado."
            cd_usuario_cfg.clear()
            cd_juego_cfg.clear()
            avisos_juego_cfg.clear()
            return "Todos los cooldowns de usuarios y juegos han sido reseteados."

        return "Acción no reconocida."

    def _es_peticion_servidor(texto: str) -> bool:
        t = texto.lower()
        claves = [
            "ip ", " ip", "connect", "fivem", "oryzon", "check", "origen",
            "estado", "jugadores", "cola", "reinicio", "reinicia",
            "avisa", "avisar", "jugar", "valorant", "fortnite", "minecraft",
            "phasmo", "among", "repo", "dead by daylight", "dbd", "lol",
            "cooldown", "reset", "resetea"
        ]
        return any(c in t for c in claves)

    async def _procesar_consulta_gemini(prompt_usuario: str, message: discord.Message) -> str:
        client = _crear_cliente_gemini()
        if not client:
            return "⚠️ Falta configurar `GEMINI_API_KEY` en Render."

        instruccion_sistema = (
            "Eres la IA integrada de CharletaBot en Discord. "
            "Responde siempre en español de forma directa, seca, clara y concisa. "
            "Nada de colegueo, saludos largos ni expresiones informales exageradas. Ve directo al dato o acción."
        )

        if _es_peticion_servidor(prompt_usuario):
            declaraciones = [
                types.FunctionDeclaration(
                    name="consultar_servidor_fivem",
                    description="Consulta la IP, comando connect F8, enlace directo, estado y jugadores de un servidor de FiveM (Oryzon RP, Check point, Origen LS, etc.).",
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor de FiveM")
                        },
                        required=["servidor"]
                    )
                ),
                types.FunctionDeclaration(
                    name="consultar_reinicios_fivem",
                    description="Consulta los horarios de reinicio y cuánto tiempo falta para el próximo reinicio de los servidores de FiveM.",
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor (opcional, vacío para todos)")
                        }
                    )
                ),
                types.FunctionDeclaration(
                    name="avisar_jugar",
                    description="Envía un aviso en Discord mencionando al rol de un juego para buscar gente (FiveM, Fortnite, REPO, Minecraft, Valorant, Phasmofobia, Dead By Daylight, LoL, Among Us).",
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "juego": types.Schema(type=types.Type.STRING, description="Nombre del juego")
                        },
                        required=["juego"]
                    )
                ),
                types.FunctionDeclaration(
                    name="resetear_cooldowns",
                    description="Resetea los cooldowns de avisos de juegos o de usuarios (solo administradores).",
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "juego": types.Schema(type=types.Type.STRING, description="Nombre del juego concreto o vacío para resetear todos")
                        }
                    )
                ),
            ]

            config_tools = types.GenerateContentConfig(
                system_instruction=instruccion_sistema,
                tools=[types.Tool(function_declarations=declaraciones)],
                temperature=0.2
            )

            resp = await asyncio.to_thread(
                client.models.generate_content,
                model="gemini-3.5-flash-lite",
                contents=prompt_usuario,
                config=config_tools
            )

            if resp.function_calls:
                resultados = []
                for fc in resp.function_calls:
                    args_dict = dict(fc.args) if fc.args else {}
                    salida = await _ejecutar_herramienta_ia(fc.name, args_dict, message)
                    resultados.append(salida)
                return "\n".join(resultados)

            return (resp.text or "Sin respuesta.").strip()

        config_web = types.GenerateContentConfig(
            system_instruction=instruccion_sistema,
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.4
        )

        resp = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-3.5-flash-lite",
            contents=prompt_usuario,
            config=config_web
        )
        return (resp.text or "Sin respuesta.").strip()

    @bot.listen("on_message")
    async def listener_ia_charleta(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = message.content.strip()
        if not contenido or contenido.startswith("!") or contenido.startswith("/"):
            return

        canal_chat_ia = _obtener_canal_chat_ia(message.guild)
        en_canal_ia = canal_chat_ia is not None and message.channel.id == canal_chat_ia.id

        es_invocacion = False
        prompt = contenido

        if bot.user and bot.user in message.mentions:
            es_invocacion = True
            prompt = re.sub(rf"<@!?{bot.user.id}>", "", contenido).strip()
        elif contenido.lower().startswith("charleta"):
            es_invocacion = True
            prompt = re.sub(r"^charleta[:,]?\s*", "", contenido, flags=re.IGNORECASE).strip()
        elif en_canal_ia:
            es_invocacion = True
            prompt = contenido

        if not es_invocacion:
            return

        if canal_chat_ia and not en_canal_ia:
            try:
                await message.delete()
            except Exception:
                pass
            await message.channel.send(
                f"{message.author.mention} usa {canal_chat_ia.mention} para hablar con la IA.",
                delete_after=6
            )
            return

        if not prompt:
            await message.reply("Indica tu consulta u orden.", mention_author=False)
            return

        async with message.channel.typing():
            try:
                respuesta = await _procesar_consulta_gemini(prompt, message)
            except Exception as e:
                respuesta = f"⚠️ Error de IA ({type(e).__name__}): `{str(e)[:280]}`"

        if len(respuesta) > 1950:
            respuesta = respuesta[:1947] + "..."

        await message.reply(respuesta, mention_author=False)
