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
ZONA_HORARIA = ZoneInfo("Europe/Madrid")

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566
ADMINS_SOLICITUD_IDS = [1476943581276147743, 933767465580777513]

NOMBRE_CATEGORIA_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA_IA = "📖┆ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_CHAT_IA = "🤖┆ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES = "📩┆ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

COLOR_IA = 0x5865F2
COLOR_VERDE = 0x2ECC71
COLOR_ROJO = 0xE74C3C
COLOR_AMARILLO = 0xF1C40F

historial_chat = {}


def obtener_servidores():
    main_mod = sys.modules.get("__main__")
    servs = getattr(main_mod, "SERVIDORES_FIVEM", {})
    for nombre, info in list(servs.items()):
        if isinstance(info, dict):
            url_val = info.get("url") or info.get("url_join") or ""
            cfx_id = info.get("cfx_id") or ""
            if not cfx_id and "cfx.re/join/" in url_val:
                cfx_id = url_val.split("cfx.re/join/")[-1].strip("/")
            if not url_val and cfx_id:
                url_val = f"https://cfx.re/join/{cfx_id}"
            info["url"] = url_val
            info["url_join"] = url_val
            info["cfx_id"] = cfx_id
            if not info.get("connect"):
                info["connect"] = f"connect cfx.re/join/{cfx_id}" if cfx_id else ""
            if "reinicios" not in info or not isinstance(info["reinicios"], list):
                info["reinicios"] = []
            if "logo" not in info:
                info["logo"] = None
            if "color" not in info:
                info["color"] = COLOR_VERDE
    return servs


def buscar_servidor(nombre_buscado: str):
    servs = obtener_servidores()
    objetivo = nombre_buscado.strip().lower()
    for nombre, info in servs.items():
        if nombre.lower() == objetivo:
            return nombre, info
    for nombre, info in servs.items():
        if objetivo in nombre.lower() or nombre.lower() in objetivo:
            return nombre, info
    return None, None


def calcular_siguiente_reinicio(horas_lista):
    if not horas_lista:
        return None, None
    ahora = datetime.now(ZONA_HORARIA)
    candidatos = []
    for h_str in horas_lista:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += timedelta(days=1)
            candidatos.append((dt, h_str))
        except Exception:
            continue
    if not candidatos:
        return None, None
    candidatos.sort(key=lambda x: x[0])
    prox_dt, prox_str = candidatos[0]
    diff = prox_dt - ahora
    total_mins = int(diff.total_seconds() // 60)
    horas_rest = total_mins // 60
    mins_rest = total_mins % 60
    return prox_str, f"{horas_rest}h {mins_rest}m"


async def actualizar_mensaje_reinicios(guild: discord.Guild):
    canal = guild.get_channel(CANAL_REINICIOS_ID)
    if not canal:
        return
    servs = obtener_servidores()
    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO - FIVEM",
        description="Horarios oficiales en hora española (`Europe/Madrid`). Usa `!reinicios` para ver la cuenta atrás en vivo.",
        color=COLOR_IA,
        timestamp=datetime.now(ZONA_HORARIA),
    )
    if not servs:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados todavía.", inline=False)
    else:
        for nombre, info in servs.items():
            horas = info.get("reinicios", [])
            horas_txt = ", ".join(f"`{h}`" for h in horas) if horas else "Sin horarios configurados"
            prox, falta = calcular_siguiente_reinicio(horas)
            extra = f"\n⏳ Próximo: `{prox}` (en **{falta}**)" if prox else ""
            embed.add_field(name=f"🎮 {nombre}", value=f"🕒 Reinicios: {horas_txt}{extra}", inline=False)
    embed.set_footer(text="CharletaBot • Actualizado automáticamente")
    try:
        async for msg in canal.history(limit=15):
            if msg.author.id == guild.me.id and msg.embeds:
                await msg.edit(embed=embed)
                return
        await canal.send(embed=embed)
    except Exception as e:
        print(f"Error actualizando canal reinicios: {e}")


class VistaAprobacionIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_usuario_id(self, interaction: discord.Interaction):
        if not interaction.message or not interaction.message.embeds:
            return None
        emb = interaction.message.embeds[0]
        for campo in emb.fields:
            if "ID" in campo.name:
                nums = re.findall(r"\d{15,22}", campo.value)
                if nums:
                    return int(nums[0])
        if emb.footer and emb.footer.text:
            nums = re.findall(r"\d{15,22}", emb.footer.text)
            if nums:
                return int(nums[0])
        return None

    @discord.ui.button(label="Aceptar", style=discord.ButtonStyle.success, emoji="✅", custom_id="ia_sol_aceptar_v1")
    async def btn_aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUD_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return
        uid = self._extraer_usuario_id(interaction)
        guild = interaction.guild
        miembro = guild.get_member(uid) if (guild and uid) else None
        rol = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA) if guild else None

        if miembro and rol:
            try:
                await miembro.add_roles(rol, reason=f"Aprobado por {interaction.user}")
            except Exception as e:
                await interaction.response.send_message(f"Error asignando el rol: {e}", ephemeral=True)
                return

        emb = interaction.message.embeds[0]
        emb.color = COLOR_VERDE
        emb.add_field(name="Estado", value=f"✅ Aprobado por {interaction.user.mention}", inline=False)
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=emb, view=self)

        if miembro:
            try:
                await miembro.send(f"✅ Tu solicitud para acceder a **{NOMBRE_ROL_IA}** en **{guild.name}** ha sido aprobada por **{interaction.user.display_name}**.")
            except Exception:
                pass

    @discord.ui.button(label="Rechazar", style=discord.ButtonStyle.danger, emoji="❌", custom_id="ia_sol_rechazar_v1")
    async def btn_rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in ADMINS_SOLICITUD_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return
        uid = self._extraer_usuario_id(interaction)
        guild = interaction.guild
        miembro = guild.get_member(uid) if (guild and uid) else None

        emb = interaction.message.embeds[0]
        emb.color = COLOR_ROJO
        emb.add_field(name="Estado", value=f"❌ Rechazado por {interaction.user.mention}", inline=False)
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(embed=emb, view=self)

        if miembro:
            try:
                await miembro.send(f"❌ Tu solicitud para acceder a **{NOMBRE_ROL_IA}** en **{guild.name}** ha sido rechazada por **{interaction.user.display_name}**.")
            except Exception:
                pass


class VistaSolicitarRolIA(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Solicitar / Quitar acceso IA", style=discord.ButtonStyle.primary, emoji="🤖", custom_id="ia_pedir_rol_v1")
    async def btn_solicitar(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        if not guild:
            return
        rol = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol:
            await interaction.response.send_message("El rol de IA aún no está creado. Pide a un admin que use `!rolia`.", ephemeral=True)
            return

        if rol in interaction.user.roles:
            try:
                await interaction.user.remove_roles(rol, reason="Usuario se quitó acceso IA")
                await interaction.response.send_message(f"Te has quitado el rol **{NOMBRE_ROL_IA}**.", ephemeral=True)
            except Exception as e:
                await interaction.response.send_message(f"No se pudo quitar el rol: {e}", ephemeral=True)
            return

        canal_sol = discord.utils.get(guild.text_channels, name=NOMBRE_CANAL_SOLICITUDES)
        if not canal_sol:
            await interaction.response.send_message("No encuentro el canal de solicitudes. Avisa a un administrador.", ephemeral=True)
            return

        async for msg in canal_sol.history(limit=30):
            if msg.author.id == guild.me.id and msg.embeds:
                e = msg.embeds[0]
                ya_resuelta = any("Estado" in f.name for f in e.fields)
                if not ya_resuelta and e.footer and str(interaction.user.id) in e.footer.text:
                    await interaction.response.send_message("Ya tienes una solicitud pendiente de revisión.", ephemeral=True)
                    return

        emb = discord.Embed(
            title="📩 Nueva solicitud de acceso a IA",
            description=f"{interaction.user.mention} solicita acceso a la categoría de **Inteligencia Artificial**.",
            color=COLOR_AMARILLO,
            timestamp=datetime.now(ZONA_HORARIA),
        )
        emb.set_thumbnail(url=interaction.user.display_avatar.url)
        emb.add_field(name="Usuario", value=f"{interaction.user} (`{interaction.user.display_name}`)", inline=True)
        emb.add_field(name="ID", value=f"`{interaction.user.id}`", inline=True)
        emb.set_footer(text=f"UID:{interaction.user.id}")

        await canal_sol.send(embed=emb, view=VistaAprobacionIA())
        await interaction.response.send_message("📩 Solicitud enviada. Cuando la revisen recibirás acceso.", ephemeral=True)


def obtener_herramientas_gemini():
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="consultar_servidor_fivem",
                description="Consulta los datos, connect, enlace cfx y horarios de reinicio de un servidor de FiveM configurado en el bot, o lista todos si no se especifica.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del servidor a consultar (ej. Oryzon RP, Check point, Origen LS, FamilyRP). Dejar vacío para listar todos.",
                        )
                    },
                ),
            ),
            types.FunctionDeclaration(
                name="anadir_o_editar_servidor",
                description="Añade un servidor nuevo de FiveM o actualiza su enlace cfx/connect y horarios de reinicio en la lista del bot y en el canal de reinicios. Solo admins.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre exacto del servidor (ej. FamilyRP).",
                        ),
                        "enlace_o_connect": types.Schema(
                            type=types.Type.STRING,
                            description="Enlace https://cfx.re/join/XXXXXX, código XXXXXX o comando connect.",
                        ),
                        "horarios_reinicio": types.Schema(
                            type=types.Type.ARRAY,
                            items=types.Schema(type=types.Type.STRING),
                            description="Lista opcional de horas de reinicio en formato HH:MM (ej. ['04:00', '12:00', '20:00']).",
                        ),
                    },
                    required=["nombre_servidor"],
                ),
            ),
            types.FunctionDeclaration(
                name="configurar_reinicios_servidor",
                description="Establece o modifica las horas de reinicio de un servidor existente y actualiza el canal de reinicios. Solo admins.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del servidor.",
                        ),
                        "horarios_reinicio": types.Schema(
                            type=types.Type.ARRAY,
                            items=types.Schema(type=types.Type.STRING),
                            description="Lista de horas en formato HH:MM (ej. ['06:00', '18:00']).",
                        ),
                    },
                    required=["nombre_servidor", "horarios_reinicio"],
                ),
            ),
            types.FunctionDeclaration(
                name="eliminar_servidor",
                description="Elimina un servidor de la lista de FiveM del bot. Solo admins.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "nombre_servidor": types.Schema(
                            type=types.Type.STRING,
                            description="Nombre del servidor a eliminar.",
                        )
                    },
                    required=["nombre_servidor"],
                ),
            ),
            types.FunctionDeclaration(
                name="resetear_cooldowns",
                description="Resetea todos los cooldowns activos del comando jugar. Solo admins.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={},
                ),
            ),
        ]
    )


async def ejecutar_herramienta(nombre_fn: str, args: dict, message: discord.Message):
    es_admin = message.author.guild_permissions.administrator or (message.author.id in ADMINS_SOLICITUD_IDS)
    servs = obtener_servidores()

    if nombre_fn == "consultar_servidor_fivem":
        buscado = (args.get("nombre_servidor") or "").strip()
        if not buscado:
            if not servs:
                return {"ok": False, "detalle": "No hay servidores configurados ahora mismo."}
            resumen = []
            for nom, inf in servs.items():
                prox, falta = calcular_siguiente_reinicio(inf.get("reinicios", []))
                resumen.append({
                    "nombre": nom,
                    "connect": inf.get("connect", ""),
                    "url": inf.get("url", ""),
                    "reinicios": inf.get("reinicios", []),
                    "proximo_reinicio": f"{prox} (en {falta})" if prox else "Sin definir",
                })
            return {"ok": True, "servidores": resumen}

        nom, inf = buscar_servidor(buscado)
        if not inf:
            return {"ok": False, "detalle": f"No encontré ningún servidor llamado '{buscado}'. Disponibles: {', '.join(servs.keys())}"}
        prox, falta = calcular_siguiente_reinicio(inf.get("reinicios", []))
        return {
            "ok": True,
            "servidor": nom,
            "connect": inf.get("connect", ""),
            "url": inf.get("url", ""),
            "cfx_id": inf.get("cfx_id", ""),
            "reinicios": inf.get("reinicios", []),
            "proximo_reinicio": f"{prox} (en {falta})" if prox else "Sin definir",
        }

    if nombre_fn == "anadir_o_editar_servidor":
        if not es_admin:
            return {"ok": False, "detalle": "No tienes permisos de administrador para añadir o editar servidores."}
        nombre_srv = (args.get("nombre_servidor") or "").strip()
        enlace_raw = (args.get("enlace_o_connect") or "").strip()
        horarios = args.get("horarios_reinicio")

        existente_nom, existente_info = buscar_servidor(nombre_srv)
        clave_final = existente_nom if existente_nom else nombre_srv
        info_actual = dict(existente_info) if existente_info else {}

        if enlace_raw:
            cfx_id = ""
            m = re.search(r"cfx\.re/join/([a-zA-Z0-9]+)", enlace_raw)
            if m:
                cfx_id = m.group(1)
            elif re.fullmatch(r"[a-zA-Z0-9]{5,10}", enlace_raw):
                cfx_id = enlace_raw

            if cfx_id:
                url_limpia = f"https://cfx.re/join/{cfx_id}"
                connect_cmd = f"connect cfx.re/join/{cfx_id}"
            else:
                url_limpia = enlace_raw if enlace_raw.startswith("http") else f"https://{enlace_raw}"
                connect_cmd = enlace_raw if enlace_raw.lower().startswith("connect ") else f"connect {enlace_raw}"

            info_actual["cfx_id"] = cfx_id
            info_actual["url"] = url_limpia
            info_actual["url_join"] = url_limpia
            info_actual["connect"] = connect_cmd

        if not info_actual.get("url"):
            return {
                "ok": False,
                "necesita_datos": True,
                "detalle": f"Falta el enlace cfx.re/join/XXXXXX o la IP connect para poder registrar '{clave_final}'. Pídeselo al usuario.",
            }

        if horarios is not None:
            limpias = []
            for h in horarios:
                m_h = re.search(r"(\d{1,2}):(\d{2})", str(h))
                if m_h:
                    limpias.append(f"{int(m_h.group(1)):02d}:{int(m_h.group(2)):02d}")
            info_actual["reinicios"] = limpias
        elif "reinicios" not in info_actual:
            info_actual["reinicios"] = []

        info_actual.setdefault("logo", None)
        info_actual.setdefault("color", COLOR_VERDE)
        servs[clave_final] = info_actual

        if message.guild:
            await actualizar_mensaje_reinicios(message.guild)

        return {
            "ok": True,
            "mensaje": f"Servidor '{clave_final}' guardado correctamente y canal de reinicios actualizado.",
            "datos": {
                "nombre": clave_final,
                "url": info_actual["url"],
                "connect": info_actual["connect"],
                "reinicios": info_actual["reinicios"],
            },
        }

    if nombre_fn == "configurar_reinicios_servidor":
        if not es_admin:
            return {"ok": False, "detalle": "No tienes permisos de administrador para cambiar reinicios."}
        nombre_srv = (args.get("nombre_servidor") or "").strip()
        horarios = args.get("horarios_reinicio") or []
        nom, inf = buscar_servidor(nombre_srv)
        if not inf:
            return {"ok": False, "detalle": f"No existe el servidor '{nombre_srv}' en la lista."}
        limpias = []
        for h in horarios:
            m_h = re.search(r"(\d{1,2}):(\d{2})", str(h))
            if m_h:
                limpias.append(f"{int(m_h.group(1)):02d}:{int(m_h.group(2)):02d}")
        inf["reinicios"] = limpias
        servs[nom] = inf
        if message.guild:
            await actualizar_mensaje_reinicios(message.guild)
        return {"ok": True, "servidor": nom, "reinicios": limpias}

    if nombre_fn == "eliminar_servidor":
        if not es_admin:
            return {"ok": False, "detalle": "No tienes permisos de administrador para eliminar servidores."}
        nombre_srv = (args.get("nombre_servidor") or "").strip()
        nom, inf = buscar_servidor(nombre_srv)
        if not inf:
            return {"ok": False, "detalle": f"No encontré el servidor '{nombre_srv}'."}
        del servs[nom]
        if message.guild:
            await actualizar_mensaje_reinicios(message.guild)
        return {"ok": True, "mensaje": f"Servidor '{nom}' eliminado de la lista y actualizado en reinicios."}

    if nombre_fn == "resetear_cooldowns":
        if not es_admin:
            return {"ok": False, "detalle": "No tienes permisos de administrador."}
        main_mod = sys.modules.get("__main__")
        for attr in ("cooldown_usuarios", "cooldown_juegos", "contador_avisos_juego"):
            d = getattr(main_mod, attr, None)
            if isinstance(d, dict):
                d.clear()
        return {"ok": True, "mensaje": "Todos los cooldowns de jugar han sido reseteados."}

    return {"ok": False, "detalle": "Herramienta no reconocida."}


def construir_instrucciones_sistema():
    return (
        "Eres CharletaBot, la IA integrada del servidor de Discord CHARLETA. "
        "Personalidad: directo, natural, resolutivo y con un punto cercano pero sin pasarte de colegueo ni sonar a robot/NPC. "
        "Respuestas claras, útiles y al grano.\n\n"
        "Conocimiento del servidor CHARLETA:\n"
        "- Comando `ip`: abre un desplegable con los servidores destacados de FiveM (Oryzon RP, Check point, Origen LS y los que se añadan) para ver su `connect`, estado en vivo y entrar directo.\n"
        "- Comando `!estado`: muestra jugadores conectados y cola de los servidores de FiveM.\n"
        "- Comando `!reinicios`: muestra la cuenta atrás hasta el próximo reinicio en hora española (`Europe/Madrid`).\n"
        "- Comando `jugar <juego>`: avisa en el canal del juego mencionando al rol correspondiente (requiere tener el rol del juego; cooldown de 1m30s por usuario y 10m tras 2 avisos seguidos).\n"
        "- Salas de voz (Cuevas): al entrar en 'Crear Cueva' se crea una sala privada temporal con panel para cerrarla, renombrarla o expulsar.\n\n"
        "Reglas de acción:\n"
        "- Puedes responder a cualquier pregunta general de cualquier tema y también analizar imágenes o capturas que te adjunten (por ejemplo horarios de reinicio o errores).\n"
        "- Si un administrador te pide añadir un servidor nuevo pero no te da el enlace `cfx.re/join/...` o la IP `connect`, pregúntaselo de forma natural antes de intentar crearlo.\n"
        "- No inventes enlaces `cfx.re` ni IPs que no te hayan pasado o que no estén en los datos del bot."
    )


def registrar_ia(bot: commands.Bot, **kwargs):
    obtener_servidores()

    @bot.listen("on_ready")
    async def _on_ready_ia():
        try:
            bot.add_view(VistaSolicitarRolIA())
            bot.add_view(VistaAprobacionIA())
        except Exception as e:
            print(f"Aviso registrando vistas IA: {e}")

    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx: commands.Context, accion: str = "crear"):
        accion = accion.lower().strip()
        guild = ctx.guild
        if not guild:
            return

        if accion == "borrar":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
            if not cat:
                await ctx.send("No existe la categoría de Inteligencia Artificial.", delete_after=6)
                return
            for ch in list(cat.channels):
                await ch.delete(reason="Borrado por !canalesia borrar")
            await cat.delete(reason="Borrado por !canalesia borrar")
            await ctx.send("Categoría y canales de IA eliminados.", delete_after=6)
            return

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
            emb_guia = discord.Embed(
                title="🤖 GUÍA DE CHARLETA IA",
                description=(
                    f"Usa el canal {canal_guia.mention} o ve directo a **`#{NOMBRE_CANAL_CHAT_IA}`** para hablar con la IA.\n\n"
                    "**Qué puedes pedirle:**\n"
                    "• Cualquier duda general, resúmenes o consultas.\n"
                    "• Subir capturas de pantalla (horarios, errores, info) para que las lea.\n"
                    "• Consultar IPs, `connect` y reinicios de FiveM.\n"
                    "• *(Admins)* Añadir/editar servidores de FiveM y actualizar `#reinicios-fivem`."
                ),
                color=COLOR_IA,
            )
            await canal_guia.send(embed=emb_guia)

        canal_chat = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_CHAT_IA)
        if not canal_chat:
            canal_chat = await guild.create_text_channel(NOMBRE_CANAL_CHAT_IA, category=cat)

        try:
            await ctx.message.delete()
        except Exception:
            pass
        await ctx.send(f"✅ Sección de IA lista en {canal_chat.mention}.", delete_after=6)

    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx: commands.Context):
        guild = ctx.guild
        if not guild:
            return

        rol_ia = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if not rol_ia:
            rol_ia = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color(COLOR_IA), reason="Rol acceso IA")

        cat = discord.utils.get(guild.categories, name=NOMBRE_CATEGORIA_IA)
        if not cat:
            cat = await guild.create_category(NOMBRE_CATEGORIA_IA)

        overwrites_cat = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True),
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

        ow_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol_ia: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        }
        for admin_id in ADMINS_SOLICITUD_IDS:
            miembro = guild.get_member(admin_id)
            if miembro:
                ow_sol[miembro] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_SOLICITUDES)
        if not canal_sol:
            canal_sol = await guild.create_text_channel(NOMBRE_CANAL_SOLICITUDES, category=cat, overwrites=ow_sol)
        else:
            await canal_sol.edit(overwrites=ow_sol)

        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos:
            emb_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    f"Pulsa el botón de abajo para solicitar acceso al rol **{NOMBRE_ROL_IA}** "
                    "y desbloquear el chat de Inteligencia Artificial.\n\n"
                    "*(Si ya tienes el rol y vuelves a pulsar el botón, se te quitará)*."
                ),
                color=COLOR_IA,
            )
            await canal_rangos.send(embed=emb_rango, view=VistaSolicitarRolIA())

        try:
            await ctx.message.delete()
        except Exception:
            pass
        await ctx.send(f"✅ Rol **{NOMBRE_ROL_IA}**, canal privado {canal_sol.mention} y botón en <#1476985011650691172> configurados.", delete_after=8)

    @bot.listen("on_message")
    async def _on_message_ia(message: discord.Message):
        if message.author.bot or not message.guild:
            return

        contenido = (message.content or "").strip()
        if contenido.startswith("!"):
            return

        nombre_canal = message.channel.name.lower()
        es_canal_ia = ("ᴄʜᴀᴛ-ɪᴀ" in nombre_canal) or ("chat-ia" in nombre_canal)
        invocado_fuera = (bot.user in message.mentions) or contenido.lower().startswith("charleta")

        if not es_canal_ia:
            if invocado_fuera:
                canal_destino = discord.utils.get(message.guild.text_channels, name=NOMBRE_CANAL_CHAT_IA)
                mencion_c = canal_destino.mention if canal_destino else f"`#{NOMBRE_CANAL_CHAT_IA}`"
                try:
                    await message.delete()
                except Exception:
                    pass
                await message.channel.send(f"{message.author.mention} usa {mencion_c} para hablar con la IA.", delete_after=5)
            return

        imagenes_adjuntas = [
            att for att in message.attachments
            if (att.content_type and att.content_type.startswith("image/"))
            or att.filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
        ]

        if not contenido and not imagenes_adjuntas:
            return

        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            await message.reply("⚠️ Falta configurar `GEMINI_API_KEY` en Render.")
            return

        client = genai.Client(api_key=api_key)
        user_parts = []
        if contenido:
            user_parts.append(types.Part.from_text(text=contenido))
        else:
            user_parts.append(types.Part.from_text(text="Analiza esta imagen."))

        for att in imagenes_adjuntas[:3]:
            try:
                img_bytes = await att.read()
                mime = att.content_type or "image/png"
                user_parts.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))
            except Exception as e:
                print(f"Error leyendo imagen adjunta: {e}")

        cid = message.channel.id
        hist = historial_chat.setdefault(cid, [])
        hist.append(types.Content(role="user", parts=user_parts))
        if len(hist) > 12:
            hist[:] = hist[-12:]

        config = types.GenerateContentConfig(
            system_instruction=construir_instrucciones_sistema(),
            tools=[obtener_herramientas_gemini()],
            temperature=0.6,
        )

        async with message.channel.typing():
            try:
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=MODELO_IA,
                    contents=hist,
                    config=config,
                )

                for _ in range(4):
                    fn_calls = getattr(resp, "function_calls", None)
                    if not fn_calls:
                        break

                    if resp.candidates and resp.candidates[0].content:
                        hist.append(resp.candidates[0].content)

                    fn_responses = []
                    for fc in fn_calls:
                        resultado_fn = await ejecutar_herramienta(fc.name, dict(fc.args or {}), message)
                        fn_responses.append(
                            types.Part.from_function_response(
                                name=fc.name,
                                response={"result": resultado_fn},
                            )
                        )

                    hist.append(types.Content(role="user", parts=fn_responses))
                    resp = await asyncio.to_thread(
                        client.models.generate_content,
                        model=MODELO_IA,
                        contents=hist,
                        config=config,
                    )

                texto_final = (getattr(resp, "text", None) or "").strip()
                if not texto_final:
                    texto_final = "Hecho."

                hist.append(types.Content(role="model", parts=[types.Part.from_text(text=texto_final)]))
                if len(hist) > 14:
                    hist[:] = hist[-14:]

                if len(texto_final) <= 1950:
                    await message.reply(texto_final, mention_author=False)
                else:
                    for i in range(0, len(texto_final), 1950):
                        await message.channel.send(texto_final[i:i + 1950])

            except Exception as e:
                if hist and hist[-1].role == "user":
                    hist.pop()
                await message.reply(f"⚠️ Error al procesar con la IA: `{type(e).__name__}: {e}`", mention_author=False)
