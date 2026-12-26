import os
import re
import sys
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import aiohttp
import discord
from discord.ext import commands
from google import genai
from google.genai import types

# ==========================================================
# CONFIGURACIÓN DEL MÓDULO DE IA (CHARLETABOT)
# ==========================================================
ZONA_HORARIA_ES = ZoneInfo("Europe/Madrid")
MODELO_IA = "gemini-3.5-flash-lite"

ID_CANAL_RANGOS = 1476985011650691172
ID_CANAL_REINICIOS = 1477019801435242566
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

historial_chat_ia: dict[int, list] = {}


def obtener_cliente_gemini():
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def obtener_servidores_principales(servidores_fallback: dict) -> dict:
    main_mod = sys.modules.get("__main__")
    if main_mod and hasattr(main_mod, "SERVIDORES_FIVEM"):
        svs = getattr(main_mod, "SERVIDORES_FIVEM")
        if isinstance(svs, dict):
            for nombre, datos in list(svs.items()):
                if isinstance(datos, dict):
                    url_val = datos.get("url") or datos.get("url_join") or ""
                    if url_val:
                        datos["url"] = url_val
                        datos["url_join"] = url_val
                    if "cfx_id" not in datos and "cfx.re/join/" in url_val:
                        datos["cfx_id"] = url_val.split("cfx.re/join/")[-1].strip("/ ")
            return svs
    return servidores_fallback


def obtener_juegos_principales(juegos_fallback: dict) -> dict:
    main_mod = sys.modules.get("__main__")
    if main_mod and hasattr(main_mod, "JUEGOS_CONFIG"):
        jg = getattr(main_mod, "JUEGOS_CONFIG")
        if isinstance(jg, dict):
            return jg
    return juegos_fallback


def es_canal_ia(channel: discord.abc.GuildChannel) -> bool:
    if not channel or not hasattr(channel, "name"):
        return False
    nombre = channel.name.lower()
    if "ᴄʜᴀᴛ-ɪᴀ" in nombre or "chat-ia" in nombre:
        return True
    cat = getattr(channel, "category", None)
    if cat and "inteligencia artificial" in cat.name.lower():
        if "ɢᴜɪᴀ" not in nombre and "guia" not in nombre and "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ" not in nombre and "solicitudes" not in nombre:
            return True
    return False


def buscar_canal_chat_ia(guild: discord.Guild):
    if not guild:
        return None
    for ch in guild.text_channels:
        if es_canal_ia(ch):
            return ch
    return None


def extraer_datos_conexion(entrada: str) -> tuple[str, str, str]:
    limpio = entrada.strip().strip("`").strip()
    m_join = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", limpio, re.IGNORECASE)
    if m_join:
        cid = m_join.group(1)
        url = f"https://cfx.re/join/{cid}"
        return cid, url, f"connect cfx.re/join/{cid}"

    if re.fullmatch(r"[a-zA-Z0-9]{5,10}", limpio):
        url = f"https://cfx.re/join/{limpio}"
        return limpio, url, f"connect cfx.re/join/{limpio}"

    if limpio.lower().startswith("connect "):
        host = limpio[8:].strip()
        url = f"https://{host}" if not host.startswith("http") else host
        return "", url, f"connect {host}"

    if limpio.startswith("http://") or limpio.startswith("https://"):
        host = re.sub(r"^https?://", "", limpio).strip("/")
        return "", limpio, f"connect {host}"

    return "", f"https://{limpio}", f"connect {limpio}"


async def consultar_api_fivem(cfx_id: str) -> dict:
    if not cfx_id:
        return {"online": False, "error": "Sin ID de Cfx.re"}
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status != 200:
                    return {"online": False, "error": f"HTTP {resp.status}"}
                data = await resp.json()
                info = data.get("Data", {})
                clientes = info.get("clients", 0)
                max_clientes = info.get("sv_maxclients", 0)
                hostname = re.sub(r"\^[0-9]", "", info.get("hostname", "Servidor FiveM"))
                cola = info.get("vars", {}).get("Queue", "") or info.get("vars", {}).get("queue", "")
                return {
                    "online": True,
                    "hostname": hostname[:80],
                    "jugadores": clientes,
                    "max_jugadores": max_clientes,
                    "cola": cola
                }
    except Exception as e:
        return {"online": False, "error": str(e)}


async def actualizar_mensaje_canal_reinicios(guild: discord.Guild, servidores: dict):
    if not guild:
        return False
    canal = guild.get_channel(ID_CANAL_REINICIOS)
    if not canal:
        return False

    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO DE FIVEM",
        description="Horarios oficiales en **hora española (Europe/Madrid)**. Usa `!reinicios` en comandos para ver la cuenta atrás exacta.",
        color=0x3498DB,
        timestamp=datetime.datetime.now(ZONA_HORARIA_ES)
    )

    if not servidores:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
    else:
        for nombre, datos in servidores.items():
            horas = datos.get("reinicios", [])
            connect_txt = datos.get("connect", "No configurado")
            horas_str = " • ".join(f"`{h}`" for h in horas) if horas else "`Sin horarios definidos`"
            embed.add_field(
                name=f"🎮 {nombre}",
                value=f"**Reinicios:** {horas_str}\n**F8:** `{connect_txt}`",
                inline=False
            )

    embed.set_footer(text="CHARLETA⭐ • Actualizado automáticamente")

    try:
        async for msg in canal.history(limit=15):
            if msg.author.id == guild.me.id and msg.embeds:
                await msg.edit(embed=embed)
                return True
        await canal.send(embed=embed)
        return True
    except Exception:
        return False


def calcular_cuenta_atras_reinicio(horas: list[str]) -> str:
    if not horas:
        return "No tiene horarios de reinicio configurados."
    ahora = datetime.datetime.now(ZONA_HORARIA_ES)
    candidatos = []
    for h_str in horas:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += datetime.timedelta(days=1)
            candidatos.append((dt, h_str.strip()))
        except Exception:
            continue
    if not candidatos:
        return "Formato de horas no válido."
    candidatos.sort(key=lambda x: x[0])
    prox_dt, prox_str = candidatos[0]
    diff = prox_dt - ahora
    total_mins = int(diff.total_seconds() // 60)
    h_rest = total_mins // 60
    m_rest = total_mins % 60
    return f"Próximo reinicio a las **{prox_str}** (faltan **{h_rest}h {m_rest}m**)."


class VistaAprobacionIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_user_id(self, embed: discord.Embed) -> int | None:
        if not embed or not embed.footer or not embed.footer.text:
            return None
        m = re.search(r"ID:\s*(\d+)", embed.footer.text)
        return int(m.group(1)) if m else None

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅", custom_id="ia_sol_aceptar")
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("No tienes permiso para gestionar solicitudes.", ephemeral=True)

        embed = interaction.message.embeds[0] if interaction.message.embeds else None
        uid = self._extraer_user_id(embed)
        if not uid:
            return await interaction.response.send_message("No se pudo identificar al usuario de esta solicitud.", ephemeral=True)

        rol = discord.utils.get(interaction.guild.roles, name=NOMBRE_ROL_IA)
        if not rol:
            rol = await interaction.guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA))

        miembro = interaction.guild.get_member(uid)
        if miembro:
            try:
                await miembro.add_roles(rol, reason=f"Aprobado por {interaction.user}")
            except Exception as e:
                return await interaction.response.send_message(f"Error asignando el rol: {e}", ephemeral=True)
            try:
                await miembro.send(f"✅ Tu solicitud para acceder a **{NOMBRE_ROL_IA}** en **{interaction.guild.name}** ha sido aprobada.")
            except Exception:
                pass

        nuevo_embed = embed.copy()
        nuevo_embed.color = COLOR_OK
        nuevo_embed.add_field(name="Estado", value=f"✅ Aprobado por {interaction.user.mention}", inline=False)
        await interaction.response.edit_message(embed=nuevo_embed, view=None)

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌", custom_id="ia_sol_rechazar")
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IA and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("No tienes permiso para gestionar solicitudes.", ephemeral=True)

        embed = interaction.message.embeds[0] if interaction.message.embeds else None
        uid = self._extraer_user_id(embed)

        if uid:
            miembro = interaction.guild.get_member(uid)
            if miembro:
                try:
                    await miembro.send(f"❌ Tu solicitud para acceder a **{NOMBRE_ROL_IA}** en **{interaction.guild.name}** ha sido rechazada.")
                except Exception:
                    pass

        nuevo_embed = embed.copy() if embed else discord.Embed(title="Solicitud IA")
        nuevo_embed.color = COLOR_ERR
        nuevo_embed.add_field(name="Estado", value=f"❌ Rechazado por {interaction.user.mention}", inline=False)
        await interaction.response.edit_message(embed=nuevo_embed, view=None)


class VistaSolicitarRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Solicitar / Quitar acceso IA", style=discord.ButtonStyle.primary, emoji="🤖", custom_id="ia_pedir_rol_btn")
    async def btn_pedir_rol(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        miembro = interaction.user
        rol = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        if rol and rol in miembro.roles:
            try:
                await miembro.remove_roles(rol, reason="Usuario se quitó acceso IA")
                return await interaction.response.send_message(f"Se te ha quitado el rol **{NOMBRE_ROL_IA}**.", ephemeral=True)
            except Exception as e:
                return await interaction.response.send_message(f"No se pudo quitar el rol: {e}", ephemeral=True)

        canal_sol = discord.utils.get(guild.text_channels, name=NOMBRE_CANAL_SOLICITUDES_IA)
        if not canal_sol:
            for ch in guild.text_channels:
                if "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name.lower() or "solicitudes-ia" in ch.name.lower():
                    canal_sol = ch
                    break

        if not canal_sol:
            return await interaction.response.send_message("El canal de solicitudes no está configurado aún. Avisa a un administrador.", ephemeral=True)

        async for msg in canal_sol.history(limit=30):
            if msg.author.id == guild.me.id and msg.embeds and msg.components:
                emb = msg.embeds[0]
                if emb.footer and emb.footer.text and f"ID: {miembro.id}" in emb.footer.text:
                    return await interaction.response.send_message("⏳ Ya tienes una solicitud pendiente de revisión.", ephemeral=True)

        embed_sol = discord.Embed(
            title="📩 Nueva solicitud de acceso a IA",
            description=f"El usuario {miembro.mention} (`{miembro.name}`) solicita el rol **{NOMBRE_ROL_IA}**.",
            color=COLOR_WARN,
            timestamp=datetime.datetime.now(ZONA_HORARIA_ES)
        )
        if miembro.display_avatar:
            embed_sol.set_thumbnail(url=miembro.display_avatar.url)
        embed_sol.set_footer(text=f"ID: {miembro.id}")

        menciones = " ".join(f"<@{uid}>" for uid in ADMINS_SOLICITUDES_IA)
        await canal_sol.send(content=menciones, embed=embed_sol, view=VistaAprobacionIA())
        await interaction.response.send_message("📩 Solicitud enviada. Te llegará aviso cuando sea aprobada o rechazada.", ephemeral=True)


def registrar_ia(bot: commands.Bot, **kwargs):
    servidores_fallback = kwargs.get("servidores") or kwargs.get("SERVIDORES_FIVEM") or {}
    juegos_fallback = kwargs.get("juegos") or kwargs.get("JUEGOS_CONFIG") or {}

    @bot.listen("on_ready")
    async def _on_ready_ia():
        bot.add_view(VistaSolicitarRolIA())
        bot.add_view(VistaAprobacionIA())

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
                for c in guild.categories:
                    if "inteligencia artificial" in c.name.lower():
                        cat = c
                        break
            if not cat:
                return await ctx.send("No existe ninguna categoría de IA para borrar.", delete_after=6)
            for ch in list(cat.channels):
                try:
                    await ch.delete()
                except Exception:
                    pass
            try:
                await cat.delete()
            except Exception:
                pass
            return await ctx.send("Categoría y canales de IA eliminados.", delete_after=6)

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
            embed_guia = discord.Embed(
                title="🤖 GUÍA DE USO — CHARLETA IA",
                description=(
                    f"Este espacio está dedicado al asistente inteligente del servidor. Habla directamente en {canal_guia.mention} o en el chat de IA sin necesidad de usar comandos.\n\n"
                    "**¿Qué puedes pedirle?**\n"
                    "• **Consultas generales y análisis de imágenes:** Pregunta cualquier duda, pide resúmenes o adjunta capturas para que las lea.\n"
                    "• **Servidores FiveM:** Pide la IP/connect de cualquier servidor destacado, mira cuántos jugadores hay en vivo o pregunta cuánto falta para el reinicio.\n"
                    "• **Administración (Solo Admins):** Añade nuevos servidores a `ip` pasándole el enlace `cfx.re` o `connect`, configura sus horas de reinicio y actualiza automáticamente `#reinicios-fivem`."
                ),
                color=COLOR_IA
            )
            await canal_guia.send(embed=embed_guia)

        canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)

        await ctx.send(f"Canales de IA creados: {canal_guia.mention} y {canal_chat.mention}.", delete_after=8)

    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild

        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA), reason="Rol acceso IA")

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            for c in guild.categories:
                if "inteligencia artificial" in c.name.lower():
                    cat = c
                    break
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }
        for uid in ADMINS_SOLICITUDES_IA:
            m = guild.get_member(uid)
            if m:
                overwrites_cat[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, read_message_history=True)

        await cat.edit(overwrites=overwrites_cat)

        for ch in cat.text_channels:
            n = ch.name.lower()
            if "ɢᴜɪᴀ" in n or "guia" in n:
                ow_g = dict(overwrites_cat)
                ow_g[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)
                await ch.edit(overwrites=ow_g)
            elif "ᴄʜᴀᴛ-ɪᴀ" in n or "chat-ia" in n:
                await ch.edit(overwrites=overwrites_cat)

        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True, read_message_history=True)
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

        canal_rangos = guild.get_channel(ID_CANAL_RANGOS)
        if canal_rangos:
            embed_btn = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    f"Pulsa el botón de abajo para solicitar el rol **{NOMBRE_ROL_IA}** y desbloquear la categoría de Inteligencia Artificial.\n"
                    "*(Si ya tienes el rol y vuelves a pulsar el botón, se te quitará)*."
                ),
                color=COLOR_IA
            )
            await canal_rangos.send(embed=embed_btn, view=VistaSolicitarRolIA())

        await ctx.send(f"Sistema de rol IA configurado. Solicitudes privadas en {canal_sol.mention}.", delete_after=8)

    async def ejecutar_herramienta(nombre_fn: str, args: dict, message: discord.Message) -> str:
        servidores = obtener_servidores_principales(servidores_fallback)
        juegos = obtener_juegos_principales(juegos_fallback)
        es_admin = message.author.guild_permissions.administrator or (message.author.id in ADMINS_SOLICITUDES_IA)

        if nombre_fn == "listar_servidores_fivem":
            if not servidores:
                return "No hay servidores configurados ahora mismo."
            lineas = []
            for nom, info in servidores.items():
                conn = info.get("connect", "Sin connect")
                reins = ", ".join(info.get("reinicios", [])) or "Sin reinicios"
                lineas.append(f"- {nom}: F8 `{conn}` | Reinicios: {reins}")
            return "Servidores configurados:\n" + "\n".join(lineas)

        if nombre_fn == "consultar_servidor_fivem":
            buscado = (args.get("nombre_servidor") or "").strip().lower()
            if not servidores:
                return "No hay servidores configurados."
            encontrado = None
            for nom, info in servidores.items():
                if buscado in nom.lower() or nom.lower() in buscado:
                    encontrado = (nom, info)
                    break
            if not encontrado:
                disponibles = ", ".join(servidores.keys())
                return f"No encontré '{args.get('nombre_servidor')}'. Los disponibles son: {disponibles}."

            nom, info = encontrado
            cid = info.get("cfx_id", "")
            conn = info.get("connect", "No disponible")
            url_j = info.get("url") or info.get("url_join") or ""
            reins = ", ".join(info.get("reinicios", [])) or "Sin horarios configurados"
            estado = await consultar_api_fivem(cid)

            embed = discord.Embed(title=f"🎮 {nom}", color=COLOR_IA)
            embed.add_field(name="💻 Comando F8", value=f"```{conn}```", inline=False)
            if estado.get("online"):
                jug_txt = f"**{estado['jugadores']} / {estado['max_jugadores']}** jugadores"
                if estado.get("cola"):
                    jug_txt += f" (Cola: {estado['cola']})"
                embed.add_field(name="🟢 Estado en vivo", value=jug_txt, inline=True)
            else:
                embed.add_field(name="🟡 Estado", value="Sin datos en vivo o privado", inline=True)
            embed.add_field(name="⏰ Reinicios (ES)", value=reins, inline=True)

            view = None
            if url_j.startswith("https://cfx.re/join/"):
                view = discord.ui.View()
                view.add_item(discord.ui.Button(label=f"Entrar a {nom}", url=url_j, style=discord.ButtonStyle.link))

            await message.channel.send(embed=embed, view=view)
            return f"Ficha enviada para {nom} ({conn})."

        if nombre_fn == "consultar_reinicios_fivem":
            buscado = (args.get("nombre_servidor") or "").strip().lower()
            if not servidores:
                return "No hay servidores configurados."
            if not buscado or buscado in ("todos", "all"):
                res = []
                for nom, info in servidores.items():
                    cuenta = calcular_cuenta_atras_reinicio(info.get("reinicios", []))
                    res.append(f"**{nom}**: {cuenta}")
                return "\n".join(res)

            for nom, info in servidores.items():
                if buscado in nom.lower() or nom.lower() in buscado:
                    cuenta = calcular_cuenta_atras_reinicio(info.get("reinicios", []))
                    return f"**{nom}**: {cuenta}"
            return f"No encontré el servidor '{args.get('nombre_servidor')}'."

        if nombre_fn == "configurar_servidor_fivem":
            if not es_admin:
                return "Permiso denegado: solo los administradores pueden añadir o editar servidores y reinicios."

            nombre_sv = (args.get("nombre_servidor") or "").strip()
            if not nombre_sv:
                return "Falta el nombre del servidor."

            clave_real = nombre_sv
            for k in servidores.keys():
                if k.lower() == nombre_sv.lower():
                    clave_real = k
                    break

            existente = dict(servidores.get(clave_real, {}))
            enlace = (args.get("enlace_o_connect") or "").strip()
            horas_raw = args.get("horas_reinicio") or []

            if enlace:
                cid, url_j, conn = extraer_datos_conexion(enlace)
                existente["cfx_id"] = cid
                existente["url"] = url_j
                existente["url_join"] = url_j
                existente["connect"] = conn

            if horas_raw:
                horas_limpias = []
                for h in horas_raw:
                    m_h = re.search(r"(\d{1,2}):(\d{2})", str(h))
                    if m_h:
                        hh = int(m_h.group(1))
                        mm = int(m_h.group(2))
                        if 0 <= hh <= 23 and 0 <= mm <= 59:
                            horas_limpias.append(f"{hh:02d}:{mm:02d}")
                if horas_limpias:
                    existente["reinicios"] = sorted(list(set(horas_limpias)))

            existente.setdefault("cfx_id", "")
            existente.setdefault("url", "")
            existente.setdefault("url_join", existente["url"])
            existente.setdefault("connect", "No configurado")
            existente.setdefault("reinicios", [])
            existente.setdefault("logo", None)

            servidores[clave_real] = existente
            actualizado_canal = await actualizar_mensaje_canal_reinicios(message.guild, servidores)

            return (
                f"Servidor '{clave_real}' guardado correctamente. "
                f"F8: {existente['connect']} | Reinicios: {', '.join(existente['reinicios']) or 'ninguno'}. "
                f"Canal #reinicios-fivem actualizado: {'Sí' if actualizado_canal else 'No'}."
            )

        if nombre_fn == "avisar_jugar":
            juego_req = (args.get("juego") or "").strip().lower()
            nota = (args.get("nota") or "").strip()
            if not juegos:
                return "No hay juegos configurados en el bot."
            for nom_j, cfg in juegos.items():
                if juego_req in nom_j.lower() or nom_j.lower() in juego_req:
                    rol_id = cfg.get("rol_id")
                    canal_id = cfg.get("canal_id")
                    rol = message.guild.get_role(rol_id) if rol_id else None
                    canal_dest = message.guild.get_channel(canal_id) if canal_id else message.channel
                    if rol and rol not in message.author.roles and not es_admin:
                        return f"Necesitas tener el rol {rol.name} (puedes ponértelo en #rangos) para avisar de {nom_j}."
                    emb = discord.Embed(
                        title=f"🎮 BÚSQUEDA DE GRUPO — {nom_j.upper()}",
                        description=f"{message.author.mention} está buscando gente para jugar a **{nom_j}**." + (f"\n\n📝 *{nota}*" if nota else ""),
                        color=COLOR_OK
                    )
                    mencion = rol.mention if rol else ""
                    await canal_dest.send(content=mencion, embed=emb)
                    return f"Aviso enviado en {canal_dest.mention} para {nom_j}."
            return f"No encontré el juego '{args.get('juego')}'. Disponibles: {', '.join(juegos.keys())}."

        return "Herramienta no reconocida."

    declaraciones_tools = types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="listar_servidores_fivem",
                description="Lista todos los servidores de FiveM configurados actualmente en el bot con su comando F8 y horarios de reinicio.",
                parameters=types.Schema(type=types.Type.OBJECT, properties={})
            ),
            types.FunctionDeclaration(
                name="consultar_servidor_fivem",
                description="Consulta la IP/connect, jugadores en vivo y botón directo de un servidor de FiveM concreto (ej: Oryzon RP, Check point, Origen LS, FamilyRP).",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor de FiveM a consultar.")
                    },
                    required=["nombre_servidor"]
                )
            ),
            types.FunctionDeclaration(
                name="consultar_reinicios_fivem",
                description="Calcula cuánto falta para el próximo reinicio de uno o todos los servidores de FiveM en hora española.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor o 'todos'.")
                    }
                )
            ),
            types.FunctionDeclaration(
                name="configurar_servidor_fivem",
                description="SOLO ADMINS: Añade un servidor nuevo a ip/!estado/!reinicios o modifica el enlace cfx.re/connect y horas de reinicio de uno existente, actualizando también el canal #reinicios-fivem.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor."),
                        "enlace_o_connect": types.Schema(type=types.Type.STRING, description="Enlace cfx.re/join/xxxxx, código o comando connect."),
                        "horas_reinicio": types.Schema(
                            type=types.Type.ARRAY,
                            items=types.Schema(type=types.Type.STRING),
                            description="Lista de horas de reinicio en formato HH:MM (ej: ['04:00', '12:00', '20:00'])."
                        )
                    },
                    required=["nombre_servidor"]
                )
            ),
            types.FunctionDeclaration(
                name="avisar_jugar",
                description="Manda un aviso mencionando al rol de un juego (Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us) para buscar gente.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "juego": types.Schema(type=types.Type.STRING, description="Nombre del juego."),
                        "nota": types.Schema(type=types.Type.STRING, description="Mensaje opcional adicional.")
                    },
                    required=["juego"]
                )
            ),
        ]
    )

    @bot.listen("on_message")
    async def _on_message_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = (message.content or "").strip()
        if contenido.startswith("!"):
            return

        en_chat_ia = es_canal_ia(message.channel)
        mencionado = bot.user in message.mentions
        prefijo_charleta = contenido.lower().startswith("charleta")

        if not en_chat_ia and (mencionado or prefijo_charleta):
            canal_dedicado = buscar_canal_chat_ia(message.guild)
            if canal_dedicado:
                try:
                    await message.delete()
                except Exception:
                    pass
                return await message.channel.send(
                    f"{message.author.mention} usa {canal_dedicado.mention} para hablar con la IA.",
                    delete_after=6
                )
            return

        if not en_chat_ia:
            return

        adjuntos_img = [
            att for att in message.attachments
            if (att.content_type and att.content_type.startswith("image/"))
            or att.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
        ]
        if not contenido and not adjuntos_img:
            return

        client = obtener_cliente_gemini()
        if not client:
            return await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")

        servidores = obtener_servidores_principales(servidores_fallback)
        lista_svs = ", ".join(servidores.keys()) if servidores else "ninguno"

        instrucciones_sistema = (
            "Eres el asistente IA de este servidor de Discord (CHARLETA⭐). "
            "Tu tono es directo, natural y resolutivo, con un toque cercano pero sin exagerar ni sonar a NPC. "
            "Respondes a cualquier consulta general, analizas imágenes adjuntas si el usuario envía capturas, y ejecutas acciones del servidor usando tus herramientas.\n"
            f"Servidores FiveM configurados actualmente: {lista_svs}.\n"
            "Comandos del bot en el servidor por si alguien pregunta cómo funcionan:\n"
            "- `ip`: despliega el menú interactivo de servidores de FiveM para copiar el `connect` F8, ver jugadores en vivo y entrar directo.\n"
            "- `!estado [servidor]`: muestra jugadores actuales y cola de un servidor de FiveM.\n"
            "- `!reinicios`: calcula cuánto falta para el próximo reinicio en hora española.\n"
            "- `jugar [juego]`: avisa al rol del juego correspondiente (Valorant, LoL, FiveM, Fortnite, REPO, Minecraft, Phasmophobia, Dead By Daylight, Among Us) para buscar grupo.\n"
            "- Cuevas de voz: al entrar en 'Crear cueva' se crea una sala privada temporal con controles.\n"
            "Regla clave al añadir servidores nuevos: si un administrador te pide añadir un servidor sin darte su enlace `cfx.re/join/...` (o `connect`) o sus horas de reinicio, pregúntale de forma natural por los datos que falten antes de llamar a `configurar_servidor_fivem`, o guarda lo que ya te haya dado y dile qué falta."
        )

        partes_usuario = []
        if contenido:
            partes_usuario.append(types.Part.from_text(text=contenido))
        else:
            partes_usuario.append(types.Part.from_text(text="Analiza esta imagen y dime qué ves o qué datos relevantes contiene."))

        for att in adjuntos_img[:3]:
            try:
                img_bytes = await att.read()
                mime = att.content_type or "image/png"
                partes_usuario.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))
            except Exception:
                pass

        uid = message.author.id
        hist = historial_chat_ia.setdefault(uid, [])
        hist.append(types.Content(role="user", parts=partes_usuario))
        if len(hist) > 12:
            hist = hist[-12:]
            historial_chat_ia[uid] = hist

        async with message.channel.typing():
            try:
                config = types.GenerateContentConfig(
                    system_instruction=instrucciones_sistema,
                    tools=[declaraciones_tools],
                    temperature=0.6
                )
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=MODELO_IA,
                    contents=hist,
                    config=config
                )

                if resp.function_calls:
                    partes_resp_fn = []
                    for fc in resp.function_calls:
                        resultado_str = await ejecutar_herramienta(fc.name, dict(fc.args or {}), message)
                        partes_resp_fn.append(
                            types.Part.from_function_response(
                                name=fc.name,
                                response={"result": resultado_str}
                            )
                        )
                    hist.append(resp.candidates[0].content)
                    hist.append(types.Content(role="user", parts=partes_resp_fn))

                    resp = await asyncio.to_thread(
                        client.models.generate_content,
                        model=MODELO_IA,
                        contents=hist,
                        config=config
                    )

                texto_final = (resp.text or "").strip()
                if texto_final:
                    hist.append(types.Content(role="model", parts=[types.Part.from_text(text=texto_final)]))
                    if len(texto_final) > 1950:
                        for i in range(0, len(texto_final), 1950):
                            await message.reply(texto_final[i:i+1950])
                    else:
                        await message.reply(texto_final)

            except Exception as e:
                if hist and hist[-1].role == "user":
                    hist.pop()
                await message.reply(f"⚠️ Error de IA ({type(e).__name__}): `{str(e)[:300]}`")
