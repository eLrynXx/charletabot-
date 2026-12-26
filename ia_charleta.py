import os
import re
import sys
import json
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands
from google import genai
from google.genai import types

MODELO_IA = "gemini-3.5-flash-lite"
ZONA_ES = ZoneInfo("Europe/Madrid")

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
ADMINS_SOLICITUDES_IDS = [1476943581276147743, 933767465580777513]

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖┆ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_NUEVO_CHAT = "➕┆ɴᴜᴇᴠᴏ-ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES = "📩┆ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

COLOR_IA = 0x5865F2
COLOR_OK = 0x2ECC71
COLOR_ERR = 0xE74C3C
COLOR_WARN = 0xF39C12

historial_chats = {}
solicitudes_pendientes = set()


def _obtener_servidores():
    main_mod = sys.modules.get("__main__")
    if main_mod and hasattr(main_mod, "SERVIDORES_FIVEM"):
        servs = getattr(main_mod, "SERVIDORES_FIVEM")
        if isinstance(servs, dict):
            _normalizar_servidores(servs)
            return servs
    return {}


def _normalizar_servidores(servs: dict):
    for nombre, info in servs.items():
        if not isinstance(info, dict):
            continue
        url_val = info.get("url") or info.get("url_join") or ""
        cfx_id = info.get("cfx_id") or ""
        if not cfx_id and "cfx.re/join/" in url_val:
            cfx_id = url_val.split("cfx.re/join/")[-1].strip("/")
        if not url_val and cfx_id:
            url_val = f"https://cfx.re/join/{cfx_id}"
        connect_val = info.get("connect") or (f"connect cfx.re/join/{cfx_id}" if cfx_id else "")
        info["url"] = url_val
        info["url_join"] = url_val
        info["cfx_id"] = cfx_id
        info["connect"] = connect_val
        info.setdefault("reinicios", [])
        info.setdefault("logo", None)
        info.setdefault("color", 0x2ECC71)


def _calcular_proximo_reinicio(horas_lista):
    if not horas_lista:
        return None
    ahora = datetime.now(ZONA_ES)
    candidatos = []
    for h_str in horas_lista:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += timedelta(days=1)
            candidatos.append((dt, h_str.strip()))
        except Exception:
            continue
    if not candidatos:
        return None
    candidatos.sort(key=lambda x: x[0])
    prox_dt, prox_str = candidatos[0]
    diff = prox_dt - ahora
    total_min = int(diff.total_seconds() // 60)
    horas_rest = total_min // 60
    min_rest = total_min % 60
    return prox_str, horas_rest, min_rest


async def _actualizar_canal_reinicios(guild: discord.Guild):
    if not guild:
        return False
    canal = guild.get_channel(CANAL_REINICIOS_ID)
    if not canal:
        return False
    servs = _obtener_servidores()
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO - FIVEM",
        description="Horarios oficiales de reinicio en hora española (`Europe/Madrid`). Usa `!reinicios` para ver la cuenta atrás en vivo:",
        color=COLOR_IA,
        timestamp=datetime.now(ZONA_ES),
    )
    if not servs:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados actualmente.", inline=False)
    else:
        for nombre, info in servs.items():
            reinicios = info.get("reinicios", [])
            if reinicios:
                horas_txt = " • ".join(f"`{h}`" for h in reinicios)
                prox = _calcular_proximo_reinicio(reinicios)
                extra = f"\n⏳ Próximo: **{prox[0]}** (en {prox[1]}h {prox[2]}m)" if prox else ""
                embed.add_field(name=f"🎮 {nombre}", value=f"Horarios: {horas_txt}{extra}", inline=False)
            else:
                embed.add_field(name=f"🎮 {nombre}", value="Sin horarios de reinicio configurados.", inline=False)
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


def _es_canal_nuevo_chat(channel: discord.abc.GuildChannel) -> bool:
    if not isinstance(channel, discord.TextChannel):
        return False
    nombre = channel.name.lower()
    return ("nuevo-chat-ia" in nombre) or ("ɴᴜᴇᴠᴏ-ᴄʜᴀᴛ-ɪᴀ" in nombre)


def _es_chat_privado_usuario(channel: discord.abc.GuildChannel, user: discord.Member) -> bool:
    if not isinstance(channel, discord.TextChannel) or not channel.category:
        return False
    cat_name = channel.category.name.lower()
    if "chats de " not in cat_name:
        return False
    perms = channel.overwrites_for(user)
    return bool(perms.view_channel and perms.send_messages)


def _limpiar_slug_canal(texto: str) -> str:
    limpio = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ\s-]", "", texto or "").strip().lower()
    palabras = limpio.split()[:4]
    if not palabras:
        return "consulta-ia"
    slug = "-".join(palabras)
    return slug[:35] if slug else "consulta-ia"


class VistaCerrarChat(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Borrar este chat",
        style=discord.ButtonStyle.danger,
        emoji="🗑️",
        custom_id="ia_cerrar_chat_privado_v1",
    )
    async def btn_cerrar_chat(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel) or not channel.category:
            return await interaction.response.send_message("Este botón solo funciona dentro de un chat privado de IA.", ephemeral=True)

        perms = channel.overwrites_for(interaction.user)
        es_admin = interaction.user.guild_permissions.administrator or interaction.user.id in ADMINS_SOLICITUDES_IDS
        if not (perms.send_messages or es_admin):
            return await interaction.response.send_message("No tienes permiso para borrar este chat.", ephemeral=True)

        await interaction.response.send_message("🗑️ Borrando este chat en 2 segundos...", ephemeral=True)
        historial_chats.pop(channel.id, None)
        await asyncio.sleep(2)
        try:
            await channel.delete(reason=f"Chat de IA cerrado por {interaction.user}")
        except Exception:
            pass


class VistaSolicitudIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Aceptar",
        style=discord.ButtonStyle.success,
        emoji="✅",
        custom_id="ia_solicitud_aceptar_v1",
    )
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IDS and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("No tienes permiso para gestionar solicitudes de IA.", ephemeral=True)

        if not interaction.message.embeds:
            return await interaction.response.send_message("No se encontró la tarjeta de solicitud.", ephemeral=True)

        embed = interaction.message.embeds[0]
        user_id = None
        if embed.footer and embed.footer.text and "ID:" in embed.footer.text:
            try:
                user_id = int(embed.footer.text.split("ID:")[-1].strip())
            except Exception:
                pass

        if not user_id:
            return await interaction.response.send_message("No se pudo leer la ID del solicitante.", ephemeral=True)

        guild = interaction.guild
        miembro = guild.get_member(user_id)
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        if miembro and rol_ia:
            try:
                await miembro.add_roles(rol_ia, reason=f"Acceso IA aprobado por {interaction.user}")
            except Exception as e:
                return await interaction.response.send_message(f"Error al asignar rol: {e}", ephemeral=True)

        solicitudes_pendientes.discard(user_id)
        embed.color = COLOR_OK
        embed.add_field(name="Estado", value=f"✅ **Aprobado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=embed, view=self)

        if miembro:
            try:
                await miembro.send(f"✅ Tu solicitud de acceso a **Charleta IA** en **{guild.name}** ha sido aprobada por **{interaction.user.display_name}**.")
            except Exception:
                pass

    @discord.ui.button(
        label="Rechazar",
        style=discord.ButtonStyle.danger,
        emoji="❌",
        custom_id="ia_solicitud_rechazar_v1",
    )
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUDES_IDS and not interaction.user.guild_permissions.administrator:
            return await interaction.response.send_message("No tienes permiso para gestionar solicitudes de IA.", ephemeral=True)

        if not interaction.message.embeds:
            return await interaction.response.send_message("No se encontró la tarjeta de solicitud.", ephemeral=True)

        embed = interaction.message.embeds[0]
        user_id = None
        if embed.footer and embed.footer.text and "ID:" in embed.footer.text:
            try:
                user_id = int(embed.footer.text.split("ID:")[-1].strip())
            except Exception:
                pass

        if user_id:
            solicitudes_pendientes.discard(user_id)

        embed.color = COLOR_ERR
        embed.add_field(name="Estado", value=f"❌ **Rechazado por {interaction.user.mention}**", inline=False)

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=embed, view=self)


class VistaBotonRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Solicitar / Quitar acceso IA",
        style=discord.ButtonStyle.primary,
        emoji="🤖",
        custom_id="ia_pedir_acceso_rol_v1",
    )
    async def btn_pedir_ia(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        miembro = interaction.user
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        if not rol_ia:
            return await interaction.response.send_message("El rol de IA aún no está configurado. Un admin debe ejecutar `!rolia`.", ephemeral=True)

        if rol_ia in miembro.roles:
            try:
                await miembro.remove_roles(rol_ia, reason="Usuario se quitó el rol IA")
                return await interaction.response.send_message("🔓 Se te ha quitado el rol **🤖 IA**.", ephemeral=True)
            except Exception as e:
                return await interaction.response.send_message(f"Error al quitar rol: {e}", ephemeral=True)

        if miembro.id in solicitudes_pendientes:
            return await interaction.response.send_message("⏳ Ya tienes una solicitud pendiente de revisión.", ephemeral=True)

        canal_sol = discord.utils.get(guild.text_channels, name=NOMBRE_CANAL_SOLICITUDES)
        if not canal_sol:
            for ch in guild.text_channels:
                if "solicitudes-ia" in ch.name.lower() or "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" in ch.name.lower():
                    canal_sol = ch
                    break

        if not canal_sol:
            return await interaction.response.send_message("No se encontró el canal de solicitudes. Avisa a un administrador.", ephemeral=True)

        solicitudes_pendientes.add(miembro.id)
        embed_sol = discord.Embed(
            title="📩 Nueva solicitud de acceso a IA",
            description=f"El usuario {miembro.mention} (`{miembro.name}`) solicita acceso a la Inteligencia Artificial.",
            color=COLOR_WARN,
            timestamp=datetime.now(ZONA_ES),
        )
        if miembro.display_avatar:
            embed_sol.set_thumbnail(url=miembro.display_avatar.url)
        embed_sol.set_footer(text=f"ID: {miembro.id}")

        await canal_sol.send(embed=embed_sol, view=VistaSolicitudIA())
        await interaction.response.send_message("📩 Solicitud enviada. Te avisaremos en cuanto sea revisada.", ephemeral=True)


def _construir_herramientas_gemini(es_admin: bool):
    declaraciones = [
        types.FunctionDeclaration(
            name="consultar_servidores_fivem",
            description="Consulta la lista actual de servidores FiveM configurados en el bot, sus enlaces cfx.re, comandos connect y horarios de reinicio.",
            parameters=types.Schema(type=types.Type.OBJECT, properties={}),
        ),
        types.FunctionDeclaration(
            name="consultar_proximo_reinicio",
            description="Calcula cuánto tiempo falta para el próximo reinicio de uno o todos los servidores FiveM en hora española.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "servidor": types.Schema(type=types.Type.STRING, description="Nombre del servidor (opcional). Si se omite, devuelve todos."),
                },
            ),
        ),
    ]

    if es_admin:
        declaraciones.extend([
            types.FunctionDeclaration(
                name="anadir_o_editar_servidor",
                description="Añade un servidor nuevo de FiveM o actualiza el enlace/connect y reinicios de uno existente en el comando ip y en el canal #reinicios-fivem.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre": types.Schema(type=types.Type.STRING, description="Nombre exacto del servidor (ej. FamilyRP, Origen LS)"),
                        "enlace_o_connect": types.Schema(type=types.Type.STRING, description="Enlace https://cfx.re/join/xxxxx o comando connect"),
                        "reinicios": types.Schema(
                            type=types.Type.ARRAY,
                            items=types.Schema(type=types.Type.STRING),
                            description="Lista de horas en formato HH:MM 24h (ej. ['04:00', '12:00', '20:00'])",
                        ),
                    },
                    required=["nombre"],
                ),
            ),
            types.FunctionDeclaration(
                name="configurar_reinicios_servidor",
                description="Establece, añade o borra horas de reinicio de un servidor FiveM existente y actualiza el canal #reinicios-fivem.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre": types.Schema(type=types.Type.STRING, description="Nombre del servidor"),
                        "reinicios": types.Schema(
                            type=types.Type.ARRAY,
                            items=types.Schema(type=types.Type.STRING),
                            description="Lista completa final de horas HH:MM que debe tener el servidor",
                        ),
                    },
                    required=["nombre", "reinicios"],
                ),
            ),
            types.FunctionDeclaration(
                name="eliminar_servidor",
                description="Elimina un servidor de FiveM de la lista del bot y actualiza #reinicios-fivem.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre": types.Schema(type=types.Type.STRING, description="Nombre del servidor a eliminar"),
                    },
                    required=["nombre"],
                ),
            ),
        ])

    return [types.Tool(function_declarations=declaraciones)]


async def _ejecutar_funcion_local(nombre_fn: str, args: dict, guild: discord.Guild) -> str:
    servs = _obtener_servidores()

    if nombre_fn == "consultar_servidores_fivem":
        if not servs:
            return "No hay servidores FiveM configurados actualmente."
        res = []
        for k, v in servs.items():
            res.append({
                "servidor": k,
                "connect": v.get("connect", ""),
                "url": v.get("url", ""),
                "cfx_id": v.get("cfx_id", ""),
                "reinicios": v.get("reinicios", []),
            })
        return json.dumps(res, ensure_ascii=False)

    if nombre_fn == "consultar_proximo_reinicio":
        objetivo = (args.get("servidor") or "").strip().lower()
        if not servs:
            return "No hay servidores configurados."
        salida = []
        for k, v in servs.items():
            if objetivo and objetivo not in k.lower():
                continue
            horas = v.get("reinicios", [])
            prox = _calcular_proximo_reinicio(horas)
            if prox:
                salida.append(f"{k}: próximo reinicio a las {prox[0]} (en {prox[1]}h {prox[2]}m). Horarios totales: {', '.join(horas)}")
            else:
                salida.append(f"{k}: sin reinicios configurados.")
        return "\n".join(salida) if salida else f"No encontré ningún servidor parecido a '{objetivo}'."

    if nombre_fn == "anadir_o_editar_servidor":
        nombre = (args.get("nombre") or "").strip()
        enlace_raw = (args.get("enlace_o_connect") or "").strip()
        reinicios = args.get("reinicios") or []

        existente_key = None
        for k in list(servs.keys()):
            if k.lower() == nombre.lower():
                existente_key = k
                break

        target_key = existente_key or nombre
        actual = dict(servs.get(target_key, {}))

        cfx_id = actual.get("cfx_id", "")
        url_final = actual.get("url", "")
        connect_final = actual.get("connect", "")

        if enlace_raw:
            if "cfx.re/join/" in enlace_raw:
                cfx_id = enlace_raw.split("cfx.re/join/")[-1].split()[0].strip("/")
                url_final = f"https://cfx.re/join/{cfx_id}"
                connect_final = f"connect cfx.re/join/{cfx_id}"
            elif enlace_raw.startswith("connect "):
                connect_final = enlace_raw
                dominio = enlace_raw.replace("connect ", "").strip()
                if not url_final:
                    url_final = f"https://{dominio}"
            else:
                cfx_id = enlace_raw.strip("/")
                url_final = f"https://cfx.re/join/{cfx_id}"
                connect_final = f"connect cfx.re/join/{cfx_id}"

        horas_limpias = [h.strip() for h in reinicios if ":" in str(h)] if reinicios else actual.get("reinicios", [])

        servs[target_key] = {
            "url": url_final,
            "url_join": url_final,
            "cfx_id": cfx_id,
            "connect": connect_final,
            "reinicios": horas_limpias,
            "logo": actual.get("logo", None),
            "color": actual.get("color", 0x2ECC71),
        }
        _normalizar_servidores(servs)
        await _actualizar_canal_reinicios(guild)
        return f"Servidor '{target_key}' guardado correctamente. Connect: {servs[target_key]['connect']}, URL: {servs[target_key]['url']}, Reinicios: {horas_limpias}. Canal #reinicios-fivem actualizado."

    if nombre_fn == "configurar_reinicios_servidor":
        nombre = (args.get("nombre") or "").strip()
        reinicios = [h.strip() for h in (args.get("reinicios") or []) if ":" in str(h)]
        target_key = None
        for k in servs.keys():
            if nombre.lower() in k.lower() or k.lower() in nombre.lower():
                target_key = k
                break
        if not target_key:
            return f"No existe el servidor '{nombre}' en la lista."
        servs[target_key]["reinicios"] = reinicios
        await _actualizar_canal_reinicios(guild)
        return f"Horarios de reinicio de '{target_key}' actualizados a: {reinicios}. Canal #reinicios-fivem actualizado."

    if nombre_fn == "eliminar_servidor":
        nombre = (args.get("nombre") or "").strip()
        target_key = None
        for k in list(servs.keys()):
            if nombre.lower() in k.lower() or k.lower() in nombre.lower():
                target_key = k
                break
        if not target_key:
            return f"No encontré el servidor '{nombre}'."
        del servs[target_key]
        await _actualizar_canal_reinicios(guild)
        return f"Servidor '{target_key}' eliminado y canal #reinicios-fivem actualizado."

    return "Función no reconocida."


async def _procesar_respuesta_ia(channel: discord.TextChannel, author: discord.Member, texto_usuario: str, imagenes_parts: list):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return await channel.send("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")

    client = genai.Client(api_key=api_key)
    es_admin = author.guild_permissions.administrator or author.id in ADMINS_SOLICITUDES_IDS
    ahora_es = datetime.now(ZONA_ES).strftime("%d/%m/%Y %H:%M")

    instruccion_sistema = (
        "Eres CharletaBot IA, el asistente integrado del servidor de Discord CHARLETA. "
        "Tu tono es directo, natural, cercano y resolutivo, sin sonar robótico ni exagerar con colegueo forzado. "
        "Respondes cualquier pregunta general (dudas, datos, resúmenes, lectura de imágenes) y además gestionas el servidor.\n"
        f"Fecha y hora actual en España: {ahora_es}.\n"
        "Comandos del servidor que debes conocer para orientar si preguntan:\n"
        "- `ip`: despliega los servidores FiveM destacados (Oryzon RP, Check point, Origen LS y los añadidos) con su connect y botón directo.\n"
        "- `!estado`: muestra jugadores conectados y cola en vivo de FiveM.\n"
        "- `!reinicios`: muestra la cuenta atrás hasta el próximo reinicio de cada servidor.\n"
        "- `jugar`: avisa al canal de un juego mencionando su rol (cooldown 1m30s por usuario, máximo 2 avisos cada 10m).\n"
        "- Cuevas de voz: al entrar en 'Crear Cueva' crea sala propia con botones de cerrar/abrir, límite y expulsar.\n"
        "Reglas de gestión de servidores:\n"
        "- Si un admin pide añadir un servidor pero no te da el enlace cfx.re/connect ni las horas de reinicio, pregúntale de forma natural qué enlace y horarios quiere poner antes de ejecutar.\n"
        "- Si ya tienes los datos (en texto o en una imagen adjunta), ejecuta la herramienta directamente y confirma en pocas líneas."
    )

    previos = historial_chats.get(channel.id, [])[-12:]
    contents = []
    for turno in previos:
        contents.append(types.Content(role=turno["role"], parts=[types.Part.from_text(text=turno["text"])]))

    user_parts = list(imagenes_parts)
    if texto_usuario:
        user_parts.append(types.Part.from_text(text=texto_usuario))
    contents.append(types.Content(role="user", parts=user_parts))

    tools = _construir_herramientas_gemini(es_admin=es_admin)
    config = types.GenerateContentConfig(
        system_instruction=instruccion_sistema,
        tools=tools,
        temperature=0.5,
    )

    try:
        async with channel.typing():
            resp = await asyncio.to_thread(
                client.models.generate_content,
                model=MODELO_IA,
                contents=contents,
                config=config,
            )

            llamadas_iter = 0
            while resp.function_calls and llamadas_iter < 4:
                llamadas_iter += 1
                contents.append(resp.candidates[0].content)
                respuestas_fn = []
                for fc in resp.function_calls:
                    args_dict = dict(fc.args) if fc.args else {}
                    resultado_txt = await _ejecutar_funcion_local(fc.name, args_dict, channel.guild)
                    respuestas_fn.append(
                        types.Part.from_function_response(
                            name=fc.name,
                            response={"result": resultado_txt},
                        )
                    )
                contents.append(types.Content(role="user", parts=respuestas_fn))
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=MODELO_IA,
                    contents=contents,
                    config=config,
                )

            texto_final = (resp.text or "").strip() or "✅ Hecho."

            hist = historial_chats.setdefault(channel.id, [])
            hist.append({"role": "user", "text": texto_usuario or "[Imagen adjunta]"})
            hist.append({"role": "model", "text": texto_final})
            if len(hist) > 20:
                historial_chats[channel.id] = hist[-20:]

            for i in range(0, len(texto_final), 1950):
                await channel.send(texto_final[i:i + 1950])

    except Exception as e:
        await channel.send(f"⚠️ Error al procesar con la IA: `{type(e).__name__}: {e}`")


def registrar_ia(bot: commands.Bot, **kwargs):
    @bot.listen("on_ready")
    async def _ia_on_ready():
        bot.add_view(VistaCerrarChat())
        bot.add_view(VistaSolicitudIA())
        bot.add_view(VistaBotonRolIA())
        _obtener_servidores()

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
            if cat:
                for ch in list(cat.channels):
                    try:
                        await ch.delete()
                    except Exception:
                        pass
                try:
                    await cat.delete()
                except Exception:
                    pass
            aviso = await ctx.send("🗑️ Categoría y canales principales de IA eliminados.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)

        if not cat:
            overwrites_cat = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False if rol_ia else True),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
            }
            if rol_ia:
                overwrites_cat[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA, overwrites=overwrites_cat)

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA_IA)
        if not canal_guia:
            ow_guia = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False if rol_ia else True, send_messages=False),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            }
            if rol_ia:
                ow_guia[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=False)
            canal_guia = await guild.create_text_channel(NOMBRE_CANAL_GUIA_IA, category=cat, overwrites=ow_guia)

        canal_nuevo = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_NUEVO_CHAT)
        if not canal_nuevo:
            ow_nuevo = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False if rol_ia else True, send_messages=True),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True),
            }
            if rol_ia:
                ow_nuevo[rol_ia] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            canal_nuevo = await guild.create_text_channel(NOMBRE_CANAL_NUEVO_CHAT, category=cat, overwrites=ow_nuevo)

        await canal_guia.purge(limit=10)
        embed_guia = discord.Embed(
            title="📖 GUÍA DE CHARLETA IA",
            description=(
                "Bienvenido al sistema de Inteligencia Artificial privado de **CHARLETA⭐**.\n\n"
                "**1️⃣ Cómo abrir un chat nuevo:**\n"
                f"• Escribe tu primera pregunta o sube una imagen en {canal_nuevo.mention}.\n"
                "• Tu mensaje se borrará automáticamente de ahí para mantenerlo limpio y se creará **tu propia categoría privada** con un canal exclusivo para esa conversación.\n\n"
                "**2️⃣ Qué puedes pedirle:**\n"
                "• Cualquier duda general, resúmenes o análisis de capturas/imágenes.\n"
                "• Consultar próximos reinicios (`¿cuándo reinicia Check point?`) o servidores FiveM.\n"
                "• *(Solo Admins)* Añadir o editar servidores FiveM y actualizar automáticamente `#reinicios-fivem`.\n\n"
                "**3️⃣ Cerrar conversaciones:**\n"
                "• Dentro de cada chat privado tienes el botón **🗑️ Borrar este chat** (o escribe `!cerrar`)."
            ),
            color=COLOR_IA,
        )
        await canal_guia.send(embed=embed_guia)

        await canal_nuevo.purge(limit=15)
        embed_lanzador = discord.Embed(
            title="➕ INICIAR NUEVA CONVERSACIÓN CON LA IA",
            description=(
                "✍️ **Escribe aquí tu mensaje o adjunta una imagen para empezar un chat nuevo.**\n"
                "Se creará automáticamente un canal privado solo para ti en tu categoría personal con su propio historial."
            ),
            color=COLOR_IA,
        )
        await canal_nuevo.send(embed=embed_lanzador)

        aviso = await ctx.send(f"✅ Sistema de IA creado: {canal_guia.mention} y {canal_nuevo.mention}.")
        await asyncio.sleep(5)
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
        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA), reason="Rol de acceso a Charleta IA")

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        await cat.set_permissions(guild.default_role, view_channel=False)
        await cat.set_permissions(rol_ia, view_channel=True, send_messages=True)
        await cat.set_permissions(guild.me, view_channel=True, send_messages=True, manage_channels=True)

        for ch in cat.text_channels:
            if "ɢᴜɪᴀ-ɪᴀ" in ch.name.lower() or "guia-ia" in ch.name.lower():
                await ch.set_permissions(guild.default_role, view_channel=False, send_messages=False)
                await ch.set_permissions(rol_ia, view_channel=True, send_messages=False)
            elif "ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ" not in ch.name.lower() and "solicitudes-ia" not in ch.name.lower():
                await ch.set_permissions(guild.default_role, view_channel=False, send_messages=True)
                await ch.set_permissions(rol_ia, view_channel=True, send_messages=True)

        canal_sol = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_SOLICITUDES)
        if not canal_sol:
            ow_sol = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                rol_ia: discord.PermissionOverwrite(view_channel=False),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            }
            for admin_id in ADMINS_SOLICITUDES_IDS:
                m_admin = guild.get_member(admin_id)
                if m_admin:
                    ow_sol[m_admin] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            canal_sol = await guild.create_text_channel(NOMBRE_CANAL_SOLICITUDES, category=cat, overwrites=ow_sol)
        else:
            await canal_sol.set_permissions(guild.default_role, view_channel=False)
            await canal_sol.set_permissions(rol_ia, view_channel=False)
            for admin_id in ADMINS_SOLICITUDES_IDS:
                m_admin = guild.get_member(admin_id)
                if m_admin:
                    await canal_sol.set_permissions(m_admin, view_channel=True, send_messages=True)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos:
            embed_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    "Pulsa el botón de abajo para solicitar acceso a la categoría y chats privados de **Inteligencia Artificial** "
                    "(o para quitarte el rol si ya lo tienes)."
                ),
                color=COLOR_IA,
            )
            await canal_rangos.send(embed=embed_rango, view=VistaBotonRolIA())

        aviso = await ctx.send(f"✅ Rol **{NOMBRE_ROL_IA}** configurado, canal privado {canal_sol.mention} blindado y botón publicado en <#{CANAL_RANGOS_ID}>.")
        await asyncio.sleep(6)
        try:
            await aviso.delete()
        except Exception:
            pass

    @bot.command(name="cerrar")
    async def cmd_cerrar_chat(ctx: commands.Context):
        if _es_chat_privado_usuario(ctx.channel, ctx.author):
            historial_chats.pop(ctx.channel.id, None)
            await ctx.send("🗑️ Cerrando este chat...")
            await asyncio.sleep(1.5)
            try:
                await ctx.channel.delete(reason=f"Chat cerrado por {ctx.author}")
            except Exception:
                pass

    @bot.listen("on_message")
    async def _ia_on_message(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        if message.content.startswith("!"):
            return

        guild = message.guild
        author = message.author
        channel = message.channel

        imagenes_parts = []
        for att in message.attachments:
            if att.content_type and att.content_type.startswith("image/"):
                try:
                    data = await att.read()
                    imagenes_parts.append(types.Part.from_bytes(data=data, mime_type=att.content_type))
                except Exception:
                    pass

        texto = (message.content or "").strip()

        if _es_canal_nuevo_chat(channel):
            if not texto and not imagenes_parts:
                return

            try:
                await message.delete()
            except Exception:
                pass

            nombre_cat_user = f"🤖 CHATS DE {author.display_name.upper()}"[:95]
            cat_user = None
            for c in guild.categories:
                if c.name.lower().startswith("🤖 chats de "):
                    ow = c.overwrites_for(author)
                    if ow.view_channel and ow.send_messages:
                        cat_user = c
                        break

            if not cat_user:
                ow_cat = {
                    guild.default_role: discord.PermissionOverwrite(view_channel=False),
                    author: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
                    guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True),
                }
                cat_user = await guild.create_category(nombre_cat_user, overwrites=ow_cat)

            slug = _limpiar_slug_canal(texto if texto else "imagen-ia")
            nuevo_canal = await guild.create_text_channel(f"💬┆{slug}", category=cat_user)

            embed_inicio = discord.Embed(
                title="💬 Nuevo chat privado iniciado",
                description=f"Conversación privada de {author.mention}. Todo lo que escribas aquí mantiene su propio historial independiente.",
                color=COLOR_IA,
            )
            await nuevo_canal.send(content=author.mention, embed=embed_inicio, view=VistaCerrarChat())
            if texto:
                await nuevo_canal.send(f"**{author.display_name}:** {texto}")

            await _procesar_respuesta_ia(nuevo_canal, author, texto, imagenes_parts)
            return

        if _es_chat_privado_usuario(channel, author):
            if not texto and not imagenes_parts:
                return
            await _procesar_respuesta_ia(channel, author, texto, imagenes_parts)
            return

        if texto.lower().startswith("charleta ") or bot.user in message.mentions:
            canal_nuevo = None
            for ch in guild.text_channels:
                if _es_canal_nuevo_chat(ch):
                    canal_nuevo = ch
                    break
            if canal_nuevo:
                try:
                    await message.delete()
                except Exception:
                    pass
                aviso = await channel.send(f"🤖 {author.mention}, inicia tus chats con la IA en {canal_nuevo.mention}.")
                await asyncio.sleep(5)
                try:
                    await aviso.delete()
                except Exception:
                    pass
