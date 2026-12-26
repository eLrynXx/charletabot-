import os
import re
import sys
import json
import asyncio
import datetime
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error
import discord
from discord.ext import commands
from google import genai
from google.genai import types

ZONA_ES = ZoneInfo("Europe/Madrid")
MODELO_IA = "gemini-3.5-flash-lite"

OWNER_ID = 1476943581276147743
SOLICITUDES_IDS = [1476943581276147743, 933767465580777513]

CANAL_RANGOS_ID = 1476985011650691172
CANAL_REINICIOS_ID = 1477019801435242566

NOMBRE_CAT_IA = "[ 🤖 ] INTELIGENCIA ARTIFICIAL [ 🤖 ]"
NOMBRE_CANAL_GUIA = "📖┆ɢᴜɪᴀ-ɪᴀ"
NOMBRE_CANAL_NUEVO = "➕┆ɴᴜᴇᴠᴏ-ᴄʜᴀᴛ-ɪᴀ"
NOMBRE_CANAL_SOLICITUDES = "📩┆ꜱᴏʟɪᴄɪᴛᴜᴅᴇꜱ-ɪᴀ"
NOMBRE_ROL_IA = "🤖 IA"

PREFIJO_CAT_USUARIO = "🤖 CHATS DE "

# Historial limpio por canal privado de chat: {channel_id: [{"role": "user"|"model", "text": "..."}]}
HISTORIAL_CHATS = {}
MAX_HISTORIAL = 16


def _obtener_datos_bot():
    main_mod = sys.modules.get("__main__")
    servidores = getattr(main_mod, "SERVIDORES_FIVEM", None)
    if servidores is None:
        servidores = {}
    juegos = getattr(main_mod, "JUEGOS", {})
    cooldown_usuario = getattr(main_mod, "COOLDOWN_USUARIO", {})
    cooldown_juego = getattr(main_mod, "COOLDOWN_JUEGO", {})
    return servidores, juegos, cooldown_usuario, cooldown_juego


def _normalizar_servidor(nombre, info):
    if not isinstance(info, dict):
        return info
    url_raw = info.get("url") or info.get("url_join") or ""
    cfx_id = info.get("cfx_id") or ""
    if not cfx_id and "cfx.re/join/" in url_raw:
        cfx_id = url_raw.split("cfx.re/join/")[-1].strip().strip("/")
    if not url_raw and cfx_id:
        url_raw = f"https://cfx.re/join/{cfx_id}"
    connect_cmd = info.get("connect") or ""
    if not connect_cmd and cfx_id:
        connect_cmd = f"connect cfx.re/join/{cfx_id}"
    reinicios = info.get("reinicios")
    if reinicios is None:
        reinicios = []
    info["url"] = url_raw
    info["url_join"] = url_raw
    info["cfx_id"] = cfx_id
    info["connect"] = connect_cmd
    info["reinicios"] = reinicios
    if "logo" not in info:
        info["logo"] = None
    if "color" not in info or info["color"] is None:
        info["color"] = 0x2ECC71
    return info


def _normalizar_todos_servidores():
    servidores, _, _, _ = _obtener_datos_bot()
    for nombre, info in list(servidores.items()):
        servidores[nombre] = _normalizar_servidor(nombre, info)
    return servidores


def _consultar_api_fivem(cfx_id):
    if not cfx_id:
        return None
    url = f"https://servers-frontend.fivem.net/api/servers/single/{cfx_id}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="ignore"))
            data = raw.get("Data", {})
            clients = data.get("clients", 0)
            max_clients = data.get("sv_maxclients", 0)
            hostname = re.sub(r"\^[0-9]", "", data.get("hostname", ""))
            vars_dict = data.get("vars", {})
            cola = vars_dict.get("Queue", vars_dict.get("queue", "0"))
            return {
                "online": True,
                "jugadores": clients,
                "max": max_clients,
                "cola": cola,
                "nombre": hostname,
            }
    except Exception:
        return {"online": False}


def _calcular_proximo_reinicio(lista_horas):
    if not lista_horas:
        return None
    ahora = datetime.datetime.now(ZONA_ES)
    candidatos = []
    for h_str in lista_horas:
        try:
            hh, mm = map(int, h_str.strip().split(":"))
            dt = ahora.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt <= ahora:
                dt += datetime.timedelta(days=1)
            candidatos.append((dt, h_str.strip()))
        except Exception:
            continue
    if not candidatos:
        return None
    candidatos.sort(key=lambda x: x[0])
    dt_prox, hora_txt = candidatos[0]
    diff = dt_prox - ahora
    total_min = int(diff.total_seconds() // 60)
    horas = total_min // 60
    mins = total_min % 60
    return f"{hora_txt} (en {horas}h {mins}m)"


async def _actualizar_canal_reinicios(bot):
    servidores = _normalizar_todos_servidores()
    canal = bot.get_channel(CANAL_REINICIOS_ID)
    if canal is None:
        try:
            canal = await bot.fetch_channel(CANAL_REINICIOS_ID)
        except Exception:
            return False

    embed = discord.Embed(
        title="⏰ HORARIOS DE REINICIO - FIVEM",
        description="Horarios oficiales en hora española (`Europe/Madrid`).\nConsulta la cuenta atrás en vivo con `!reinicios`.",
        color=0xF1C40F,
    )
    if not servidores:
        embed.add_field(name="Sin servidores", value="No hay servidores configurados.", inline=False)
    else:
        for nombre, info in servidores.items():
            reins = info.get("reinicios", [])
            if reins:
                prox = _calcular_proximo_reinicio(reins)
                horarios_fmt = " • ".join(f"`{h}`" for h in reins)
                val = f"🕒 **Horas:** {horarios_fmt}\n⏳ **Próximo:** {prox}"
            else:
                val = "🕒 **Horas:** Sin reinicios programados"
            embed.add_field(name=f"🔹 {nombre}", value=val, inline=False)

    embed.set_footer(text="Actualizado automáticamente por CharletaBot IA")

    try:
        async for msg in canal.history(limit=15):
            if msg.author == bot.user and msg.embeds:
                await msg.edit(embed=embed)
                return True
        await canal.send(embed=embed)
        return True
    except Exception:
        return False


def _slug_canal(texto):
    limpio = texto.lower().strip()
    reemplazos = {
        "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u",
        "ñ": "n", "ü": "u",
    }
    for k, v in reemplazos.items():
        limpio = limpio.replace(k, v)
    limpio = re.sub(r"[^a-z0-9\s-]", "", limpio)
    palabras = [p for p in limpio.split() if len(p) > 2][:4]
    if not palabras:
        palabras = [p for p in limpio.split()][:3]
    slug = "-".join(palabras) if palabras else "consulta"
    return slug[:28]


def _construir_embed_guia():
    embed = discord.Embed(
        title="🤖 GUÍA DE CHARLETA IA",
        description=(
            "Asistente inteligente del servidor conectado a las herramientas de **CHARLETA⭐**."
        ),
        color=0x5865F2,
    )
    embed.add_field(
        name="💬 Cómo abrir un chat privado",
        value=(
            f"1. Ve al canal **#{NOMBRE_CANAL_NUEVO}** y escribe tu pregunta o manda una captura.\n"
            "2. El bot borrará tu mensaje ahí para mantener el canal limpio y te creará **tu propia categoría privada** con un canal nuevo para esa conversación.\n"
            "3. Cada chat guarda su propio historial independiente. Puedes borrar cualquier chat pulsando su botón **🗑️ Borrar chat** o escribiendo `!cerrar`."
        ),
        inline=False,
    )
    embed.add_field(
        name="⚡ Qué puedes pedirle",
        value=(
            "• **Consultas generales:** Dudas, resúmenes, ideas, análisis de imágenes/capturas.\n"
            "• **FiveM en vivo:** Estado, jugadores, cola, IP o próximos reinicios de los servidores.\n"
            "• **Administración (Admins):** Añadir o editar servidores, configurar horarios de reinicio y actualizar `#reinicios-fivem` automáticamente."
        ),
        inline=False,
    )
    embed.set_footer(text="CHARLETA⭐ • Sistema de IA Privada")
    return embed


def _construir_embed_lanzador():
    embed = discord.Embed(
        title="➕ INICIAR UN NUEVO CHAT CON LA IA",
        description=(
            "Escribe aquí abajo lo que quieras preguntar (o adjunta una imagen).\n\n"
            "🔒 **Privacidad:** Tu mensaje se borrará al instante de este canal y se abrirá un **chat privado solo para ti** dentro de tu categoría personal."
        ),
        color=0x2ECC71,
    )
    return embed


class CerrarChatView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Borrar este chat",
        emoji="🗑️",
        style=discord.ButtonStyle.danger,
        custom_id="ia_borrar_chat_privado",
    )
    async def borrar_chat(self, interaction: discord.Interaction, button: discord.ui.Button):
        canal = interaction.channel
        if not isinstance(canal, discord.TextChannel) or not canal.category:
            await interaction.response.send_message("Este canal no es un chat de IA.", ephemeral=True)
            return
        if not canal.category.name.startswith(PREFIJO_CAT_USUARIO):
            await interaction.response.send_message("Solo puedes borrar chats dentro de tu categoría de IA.", ephemeral=True)
            return
        perms = canal.overwrites_for(interaction.user)
        es_admin = interaction.user.guild_permissions.administrator
        if not perms.view_channel and not es_admin:
            await interaction.response.send_message("No tienes permiso para borrar este chat.", ephemeral=True)
            return

        await interaction.response.send_message("🗑️ Eliminando este chat...", ephemeral=True)
        HISTORIAL_CHATS.pop(canal.id, None)
        cat = canal.category
        try:
            await canal.delete(reason="Chat de IA cerrado por el usuario")
            if cat and len(cat.channels) == 0:
                await cat.delete(reason="Categoría de chats vacía")
        except Exception:
            pass


class SolicitudAccesoIAView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Solicitar / Quitar acceso IA",
        emoji="🤖",
        style=discord.ButtonStyle.primary,
        custom_id="ia_solicitar_rol_btn",
    )
    async def solicitar_rol(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        member = interaction.user
        if not guild or not isinstance(member, discord.Member):
            return

        rol = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if rol is None:
            try:
                rol = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color.blurple(), reason="Rol acceso IA")
            except Exception:
                await interaction.response.send_message("❌ No tengo permisos para crear el rol de IA.", ephemeral=True)
                return

        if rol in member.roles:
            try:
                await member.remove_roles(rol, reason="Usuario se quitó el rol de IA")
                await interaction.response.send_message(f"✅ Se te ha quitado el rol **{NOMBRE_ROL_IA}**.", ephemeral=True)
            except Exception:
                await interaction.response.send_message("❌ No pude quitarte el rol.", ephemeral=True)
            return

        canal_sol = discord.utils.get(guild.text_channels, name=NOMBRE_CANAL_SOLICITUDES)
        if canal_sol is None:
            await interaction.response.send_message(
                "❌ No encuentro el canal de solicitudes. Pide a un admin que ejecute `!rolia`.",
                ephemeral=True,
            )
            return

        # Evitar solicitudes duplicadas pendientes
        try:
            async for msg in canal_sol.history(limit=30):
                if msg.author == guild.me and msg.embeds and msg.components:
                    emb = msg.embeds[0]
                    if emb.footer and emb.footer.text == f"ID:{member.id}":
                        await interaction.response.send_message(
                            "⏳ Ya tienes una solicitud pendiente de revisión.",
                            ephemeral=True,
                        )
                        return
        except Exception:
            pass

        embed = discord.Embed(
            title="📩 NUEVA SOLICITUD DE ACCESO IA",
            description=(
                f"**Usuario:** {member.mention} (`{member.name}`)\n"
                f"**ID:** `{member.id}`\n"
                f"**Cuenta creada:** <t:{int(member.created_at.timestamp())}:R>"
            ),
            color=0xF39C12,
            timestamp=datetime.datetime.now(datetime.timezone.utc),
        )
        if member.display_avatar:
            embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"ID:{member.id}")

        await canal_sol.send(embed=embed, view=AprobacionSolicitudIAView())
        await interaction.response.send_message(
            "📩 **Solicitud enviada.** Te llegará aviso en cuanto sea revisada.",
            ephemeral=True,
        )


class AprobacionSolicitudIAView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _extraer_solicitante_id(self, interaction: discord.Interaction):
        if interaction.message and interaction.message.embeds:
            emb = interaction.message.embeds[0]
            if emb.footer and emb.footer.text and emb.footer.text.startswith("ID:"):
                try:
                    return int(emb.footer.text.split(":", 1)[1].strip())
                except Exception:
                    return None
        return None

    @discord.ui.button(
        label="Aceptar",
        emoji="✅",
        style=discord.ButtonStyle.success,
        custom_id="ia_aprobar_solicitud_btn",
    )
    async def aceptar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in SOLICITUDES_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return

        guild = interaction.guild
        target_id = self._extraer_solicitante_id(interaction)
        if not guild or not target_id:
            await interaction.response.send_message("❌ No pude identificar al solicitante.", ephemeral=True)
            return

        member = guild.get_member(target_id)
        if member is None:
            try:
                member = await guild.fetch_member(target_id)
            except Exception:
                member = None

        rol = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if rol is None:
            rol = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color.blurple())

        if member:
            try:
                await member.add_roles(rol, reason=f"Aprobado por {interaction.user}")
            except Exception:
                await interaction.response.send_message("❌ Error al asignar el rol (revisa jerarquía del bot).", ephemeral=True)
                return

        emb = interaction.message.embeds[0]
        emb.color = 0x2ECC71
        emb.title = "✅ SOLICITUD DE ACCESO IA — APROBADA"
        emb.add_field(
            name="Resolución",
            value=f"✅ **Aprobado por:** {interaction.user.mention} (`{interaction.user.name}`)",
            inline=False,
        )
        emb.set_footer(text="Resuelta")

        await interaction.response.edit_message(embed=emb, view=None)

        if member:
            try:
                await member.send(f"✅ Tu solicitud para usar **Charleta IA** en **{guild.name}** ha sido aprobada por **{interaction.user.name}**.")
            except Exception:
                pass

    @discord.ui.button(
        label="Rechazar",
        emoji="❌",
        style=discord.ButtonStyle.danger,
        custom_id="ia_rechazar_solicitud_btn",
    )
    async def rechazar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in SOLICITUDES_IDS and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("❌ No tienes permiso para gestionar solicitudes.", ephemeral=True)
            return

        guild = interaction.guild
        target_id = self._extraer_solicitante_id(interaction)
        member = guild.get_member(target_id) if (guild and target_id) else None

        emb = interaction.message.embeds[0]
        emb.color = 0xE74C3C
        emb.title = "❌ SOLICITUD DE ACCESO IA — RECHAZADA"
        emb.add_field(
            name="Resolución",
            value=f"❌ **Rechazado por:** {interaction.user.mention} (`{interaction.user.name}`)",
            inline=False,
        )
        emb.set_footer(text="Resuelta")

        await interaction.response.edit_message(embed=emb, view=None)

        if member:
            try:
                await member.send(f"❌ Tu solicitud para usar **Charleta IA** en **{guild.name}** ha sido rechazada por **{interaction.user.name}**.")
            except Exception:
                pass


def _obtener_herramientas_gemini():
    decl_consultar = types.FunctionDeclaration(
        name="consultar_servidores_fivem",
        description="Consulta la lista de servidores FiveM configurados, sus IPs/enlaces cfx, jugadores conectados en vivo, cola y próximos reinicios.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "nombre_servidor": types.Schema(
                    type=types.Type.STRING,
                    description="Nombre del servidor a consultar (opcional; si se omite devuelve todos).",
                )
            },
        ),
    )

    decl_anadir = types.FunctionDeclaration(
        name="anadir_o_editar_servidor",
        description="Añade un servidor FiveM nuevo o actualiza su enlace cfx/connect y horarios de reinicio. Solo disponible para administradores.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "nombre": types.Schema(type=types.Type.STRING, description="Nombre del servidor (ej. FamilyRP)."),
                "enlace_o_connect": types.Schema(type=types.Type.STRING, description="Enlace https://cfx.re/join/xxxxx, código cfx o comando connect."),
                "reinicios": types.Schema(
                    type=types.Type.ARRAY,
                    items=types.Schema(type=types.Type.STRING),
                    description="Lista opcional de horas de reinicio en formato HH:MM (ej. ['04:00', '12:00', '20:00']).",
                ),
            },
            required=["nombre"],
        ),
    )

    decl_reinicios = types.FunctionDeclaration(
        name="configurar_reinicios_servidor",
        description="Añade, elimina o reemplaza horas de reinicio de un servidor FiveM y actualiza el canal #reinicios-fivem. Solo administradores.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "nombre": types.Schema(type=types.Type.STRING, description="Nombre del servidor."),
                "accion": types.Schema(
                    type=types.Type.STRING,
                    description="Acción a realizar: 'reemplazar', 'anadir' o 'borrar'.",
                ),
                "horas": types.Schema(
                    type=types.Type.ARRAY,
                    items=types.Schema(type=types.Type.STRING),
                    description="Horas en formato HH:MM (ej. ['13:15']).",
                ),
            },
            required=["nombre", "accion", "horas"],
        ),
    )

    decl_eliminar = types.FunctionDeclaration(
        name="eliminar_servidor",
        description="Elimina un servidor FiveM de la lista y actualiza #reinicios-fivem. Solo administradores.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "nombre": types.Schema(type=types.Type.STRING, description="Nombre del servidor a eliminar."),
            },
            required=["nombre"],
        ),
    )

    decl_resetcd = types.FunctionDeclaration(
        name="resetear_cooldowns",
        description="Resetea los tiempos de espera (cooldowns) del comando jugar. Solo administradores.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "juego": types.Schema(type=types.Type.STRING, description="Nombre del juego opcional; si se omite resetea todos."),
            },
        ),
    )

    return [
        types.Tool(
            function_declarations=[
                decl_consultar,
                decl_anadir,
                decl_reinicios,
                decl_eliminar,
                decl_resetcd,
            ]
        )
    ]


def _buscar_clave_servidor(servidores, nombre_buscado):
    if not nombre_buscado:
        return None
    objetivo = nombre_buscado.strip().lower()
    for k in servidores.keys():
        if k.lower() == objetivo:
            return k
    for k in servidores.keys():
        if objetivo in k.lower() or k.lower() in objetivo:
            return k
    return None


async def _ejecutar_funcion_herramienta(bot, member, nombre_fn, args):
    es_admin = member.guild_permissions.administrator or (member.id == OWNER_ID)
    servidores = _normalizar_todos_servidores()
    _, _, cooldown_usuario, cooldown_juego = _obtener_datos_bot()

    if nombre_fn == "consultar_servidores_fivem":
        if not servidores:
            return {"status": "ok", "mensaje": "No hay servidores configurados en este momento."}
        objetivo = args.get("nombre_servidor")
        if objetivo:
            clave = _buscar_clave_servidor(servidores, objetivo)
            if not clave:
                return {"status": "error", "mensaje": f"No encontré el servidor '{objetivo}'. Disponibles: {list(servidores.keys())}"}
            seleccion = {clave: servidores[clave]}
        else:
            seleccion = servidores

        resultado = {}
        for nom, info in seleccion.items():
            api_data = await asyncio.to_thread(_consultar_api_fivem, info.get("cfx_id", ""))
            prox = _calcular_proximo_reinicio(info.get("reinicios", []))
            resultado[nom] = {
                "url": info.get("url", ""),
                "connect": info.get("connect", ""),
                "reinicios": info.get("reinicios", []),
                "proximo_reinicio": prox or "Sin reinicios programados",
                "estado_vivo": api_data,
            }
        return {"status": "ok", "servidores": resultado}

    if nombre_fn == "anadir_o_editar_servidor":
        if not es_admin:
            return {"status": "error", "mensaje": "Solo los administradores pueden añadir o editar servidores."}
        nombre = (args.get("nombre") or "").strip()
        enlace = (args.get("enlace_o_connect") or "").strip()
        reinicios = args.get("reinicios") or []
        if not nombre:
            return {"status": "error", "mensaje": "Falta el nombre del servidor."}

        clave_existente = _buscar_clave_servidor(servidores, nombre)
        clave_final = clave_existente or nombre

        if clave_existente:
            info = dict(servidores[clave_existente])
        else:
            if not enlace:
                return {
                    "status": "necesita_info",
                    "mensaje": f"Para añadir '{nombre}' necesito que me pases su enlace cfx.re/join/xxxxx o su comando connect.",
                }
            info = {"logo": None, "color": 0x2ECC71, "reinicios": []}

        if enlace:
            cfx_id = ""
            url_join = ""
            connect_cmd = ""
            if "cfx.re/join/" in enlace:
                cfx_id = enlace.split("cfx.re/join/")[-1].strip().strip("/")
                url_join = f"https://cfx.re/join/{cfx_id}"
                connect_cmd = f"connect cfx.re/join/{cfx_id}"
            elif enlace.lower().startswith("connect "):
                connect_cmd = enlace
                host = enlace[8:].strip()
                url_join = f"https://{host}" if not host.startswith("http") else host
            elif re.fullmatch(r"[a-zA-Z0-9]{5,10}", enlace):
                cfx_id = enlace
                url_join = f"https://cfx.re/join/{cfx_id}"
                connect_cmd = f"connect cfx.re/join/{cfx_id}"
            else:
                url_join = enlace
                connect_cmd = f"connect {enlace}"
            info["cfx_id"] = cfx_id
            info["url"] = url_join
            info["url_join"] = url_join
            info["connect"] = connect_cmd

        if reinicios:
            limpias = sorted(list({h.strip() for h in reinicios if re.fullmatch(r"\d{1,2}:\d{2}", h.strip())}))
            info["reinicios"] = limpias

        servidores[clave_final] = _normalizar_servidor(clave_final, info)
        canal_act = await _actualizar_canal_reinicios(bot)
        return {
            "status": "ok",
            "servidor": clave_final,
            "datos": servidores[clave_final],
            "canal_reinicios_actualizado": canal_act,
        }

    if nombre_fn == "configurar_reinicios_servidor":
        if not es_admin:
            return {"status": "error", "mensaje": "Solo los administradores pueden modificar horarios de reinicio."}
        nombre = (args.get("nombre") or "").strip()
        accion = (args.get("accion") or "reemplazar").strip().lower()
        horas = args.get("horas") or []
        clave = _buscar_clave_servidor(servidores, nombre)
        if not clave:
            return {"status": "error", "mensaje": f"No encontré el servidor '{nombre}'. Disponibles: {list(servidores.keys())}"}

        actuales = list(servidores[clave].get("reinicios", []))
        horas_norm = []
        for h in horas:
            h_clean = h.strip()
            if re.fullmatch(r"\d{1,2}:\d{2}", h_clean):
                hh, mm = h_clean.split(":")
                horas_norm.append(f"{int(hh):02d}:{mm}")

        if accion == "reemplazar":
            nuevas = sorted(list(set(horas_norm)))
        elif accion in ("anadir", "añadir", "agregar"):
            nuevas = sorted(list(set(actuales + horas_norm)))
        elif accion in ("borrar", "eliminar", "quitar"):
            nuevas = [h for h in actuales if h not in horas_norm]
        else:
            return {"status": "error", "mensaje": "Acción no válida. Usa reemplazar, anadir o borrar."}

        servidores[clave]["reinicios"] = nuevas
        canal_act = await _actualizar_canal_reinicios(bot)
        return {
            "status": "ok",
            "servidor": clave,
            "reinicios_actuales": nuevas,
            "canal_reinicios_actualizado": canal_act,
        }

    if nombre_fn == "eliminar_servidor":
        if not es_admin:
            return {"status": "error", "mensaje": "Solo los administradores pueden eliminar servidores."}
        nombre = (args.get("nombre") or "").strip()
        clave = _buscar_clave_servidor(servidores, nombre)
        if not clave:
            return {"status": "error", "mensaje": f"No encontré '{nombre}'."}
        del servidores[clave]
        canal_act = await _actualizar_canal_reinicios(bot)
        return {"status": "ok", "eliminado": clave, "canal_reinicios_actualizado": canal_act}

    if nombre_fn == "resetear_cooldowns":
        if not es_admin:
            return {"status": "error", "mensaje": "Solo los administradores pueden resetear cooldowns."}
        juego = (args.get("juego") or "").strip().lower()
        if not juego:
            cooldown_usuario.clear()
            cooldown_juego.clear()
            return {"status": "ok", "mensaje": "Todos los cooldowns reseteados."}
        for k in list(cooldown_juego.keys()):
            if juego in k.lower():
                del cooldown_juego[k]
        return {"status": "ok", "mensaje": f"Cooldown reseteado para {juego}."}

    return {"status": "error", "mensaje": "Herramienta desconocida."}


async def _generar_respuesta_ia(bot, member, canal_id, texto_usuario, imagenes_bytes):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "⚠️ Falta configurar `GEMINI_API_KEY` en Render."

    client = genai.Client(api_key=api_key)
    ahora_es = datetime.datetime.now(ZONA_ES).strftime("%d/%m/%Y %H:%M")

    instruccion_sistema = (
        "Eres Charleta IA, el asistente integrado en el servidor de Discord CHARLETA⭐. "
        "Tu tono es directo, natural, cercano y resolutivo (sin sonar robótico ni exageradamente colegueo, ve al grano). "
        f"Fecha y hora actual en España: {ahora_es}. "
        f"Estás hablando con {member.display_name} (ID: {member.id}, Admin: {member.guild_permissions.administrator or member.id == OWNER_ID}).\n"
        "Conoces el funcionamiento del servidor CHARLETA⭐:\n"
        "- Comando `ip`: muestra desplegable y botón directo para conectarse a los servidores FiveM.\n"
        "- Comando `!estado`: muestra jugadores conectados y cola en vivo.\n"
        "- Comando `!reinicios`: muestra cuenta atrás hasta el próximo reinicio en hora española.\n"
        "- Comando `jugar <juego>`: avisa al rol del juego en su canal dedicado (con cooldown de 1m30s por usuario y 10m tras 2 avisos).\n"
        "Si el usuario te pide añadir un servidor FiveM nuevo pero no te da su enlace cfx.re/join o comando connect, pregúntaselo de forma natural antes de llamar a la herramienta. "
        "Si el usuario adjunta imágenes o capturas (por ejemplo de horarios de reinicio o errores), analízalas con precisión y ejecuta lo que pida."
    )

    historial = HISTORIAL_CHATS.setdefault(canal_id, [])
    contents = []
    for turno in historial[-MAX_HISTORIAL:]:
        contents.append(
            types.Content(
                role=turno["role"],
                parts=[types.Part.from_text(text=turno["text"])],
            )
        )

    partes_actuales = []
    if texto_usuario:
        partes_actuales.append(types.Part.from_text(text=texto_usuario))
    for img_bytes, mime in imagenes_bytes:
        partes_actuales.append(types.Part.from_bytes(data=img_bytes, mime_type=mime))
    if not partes_actuales:
        partes_actuales.append(types.Part.from_text(text="Analiza esta imagen."))

    contents.append(types.Content(role="user", parts=partes_actuales))

    herramientas = _obtener_herramientas_gemini()
    config = types.GenerateContentConfig(
        system_instruction=instruccion_sistema,
        tools=herramientas,
        temperature=0.5,
    )

    try:
        resp = await asyncio.to_thread(
            client.models.generate_content,
            model=MODELO_IA,
            contents=contents,
            config=config,
        )

        # Ejecutar hasta 3 rondas de llamadas a herramientas si Gemini lo solicita
        for _ in range(3):
            if not resp.function_calls:
                break
            contents.append(resp.candidates[0].content)
            respuestas_fn = []
            for fc in resp.function_calls:
                res_dict = await _ejecutar_funcion_herramienta(bot, member, fc.name, dict(fc.args or {}))
                respuestas_fn.append(
                    types.Part.from_function_response(
                        name=fc.name,
                        response=res_dict,
                    )
                )
            contents.append(types.Content(role="user", parts=respuestas_fn))
            resp = await asyncio.to_thread(
                client.models.generate_content,
                model=MODELO_IA,
                contents=contents,
                config=config,
            )

        texto_final = (resp.text or "").strip()
        if not texto_final:
            texto_final = "Listo."

        # Guardar SOLO turnos limpios de texto en el historial del canal (evita errores de turnos function_call)
        resumen_user = texto_usuario if texto_usuario else "[Imagen adjunta]"
        if imagenes_bytes and texto_usuario:
            resumen_user = f"{texto_usuario} [Con imagen adjunta]"
        historial.append({"role": "user", "text": resumen_user})
        historial.append({"role": "model", "text": texto_final})
        if len(historial) > MAX_HISTORIAL:
            HISTORIAL_CHATS[canal_id] = historial[-MAX_HISTORIAL:]

        return texto_final
    except Exception as e:
        return f"⚠️ Error al consultar la IA: `{type(e).__name__}: {e}`"


async def _enviar_respuesta_larga(canal, texto, menciones=None):
    if len(texto) <= 1950:
        await canal.send(texto, allowed_mentions=menciones)
        return
    trozos = [texto[i:i + 1900] for i in range(0, len(texto), 1900)]
    for t in trozos:
        await canal.send(t, allowed_mentions=menciones)


async def _obtener_o_crear_categoria_usuario(guild, member):
    nombre_cat = f"{PREFIJO_CAT_USUARIO}{member.display_name.upper()}"[:95]
    for cat in guild.categories:
        if cat.name.startswith(PREFIJO_CAT_USUARIO):
            ow = cat.overwrites_for(member)
            if ow.view_channel is True:
                return cat

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            manage_channels=True,
            manage_messages=True,
            read_message_history=True,
        ),
        member: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            attach_files=True,
            read_message_history=True,
        ),
    }
    return await guild.create_category(name=nombre_cat, overwrites=overwrites, reason="Categoría privada de chats IA")


def registrar_ia(bot, **kwargs):
    _normalizar_todos_servidores()

    @bot.listen("on_ready")
    async def _ia_on_ready():
        bot.add_view(CerrarChatView())
        bot.add_view(SolicitudAccesoIAView())
        bot.add_view(AprobacionSolicitudIAView())

    @bot.command(name="canalesia")
    @commands.has_permissions(administrator=True)
    async def cmd_canalesia(ctx, accion: str = "crear"):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild
        accion = accion.lower().strip()

        if accion == "borrar":
            cat = discord.utils.get(guild.categories, name=NOMBRE_CAT_IA)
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
            aviso = await ctx.send("🗑️ Categoría y canales de IA eliminados.")
            await asyncio.sleep(5)
            try:
                await aviso.delete()
            except Exception:
                pass
            return

        cat = discord.utils.get(guild.categories, name=NOMBRE_CAT_IA)
        if cat is None:
            cat = await guild.create_category(name=NOMBRE_CAT_IA, reason="Categoría principal de IA")

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA)
        if canal_guia is None:
            canal_guia = await guild.create_text_channel(name=NOMBRE_CANAL_GUIA, category=cat)
        await canal_guia.set_permissions(guild.default_role, send_messages=False)
        await canal_guia.purge(limit=10)
        await canal_guia.send(embed=_construir_embed_guia())

        canal_nuevo = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_NUEVO)
        if canal_nuevo is None:
            canal_nuevo = await guild.create_text_channel(name=NOMBRE_CANAL_NUEVO, category=cat)
        await canal_nuevo.purge(limit=10)
        await canal_nuevo.send(embed=_construir_embed_lanzador())

        aviso = await ctx.send(f"✅ Sección de IA creada: {canal_guia.mention} y {canal_nuevo.mention}.")
        await asyncio.sleep(5)
        try:
            await aviso.delete()
        except Exception:
            pass

    @bot.command(name="rolia")
    @commands.has_permissions(administrator=True)
    async def cmd_rolia(ctx):
        try:
            await ctx.message.delete()
        except Exception:
            pass

        guild = ctx.guild
        rol = discord.utils.get(guild.roles, name=NOMBRE_ROL_IA)
        if rol is None:
            rol = await guild.create_role(name=NOMBRE_ROL_IA, color=discord.Color.blurple(), reason="Rol acceso IA")

        cat = discord.utils.get(guild.categories, name=NOMBRE_CAT_IA)
        if cat is None:
            cat = await guild.create_category(name=NOMBRE_CAT_IA, reason="Categoría principal de IA")

        # Permisos base de la categoría principal de IA: oculta a @everyone, visible solo con rol 🤖 IA
        await cat.set_permissions(guild.default_role, view_channel=False)
        await cat.set_permissions(guild.me, view_channel=True, send_messages=True, manage_channels=True, manage_messages=True)
        await cat.set_permissions(rol, view_channel=True, send_messages=True, attach_files=True, read_message_history=True)

        canal_guia = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_GUIA)
        if canal_guia is None:
            canal_guia = await guild.create_text_channel(name=NOMBRE_CANAL_GUIA, category=cat)
        await canal_guia.sync_permissions()
        await canal_guia.set_permissions(rol, view_channel=True, send_messages=False)
        await canal_guia.purge(limit=10)
        await canal_guia.send(embed=_construir_embed_guia())

        canal_nuevo = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_NUEVO)
        if canal_nuevo is None:
            canal_nuevo = await guild.create_text_channel(name=NOMBRE_CANAL_NUEVO, category=cat)
        await canal_nuevo.sync_permissions()
        await canal_nuevo.purge(limit=10)
        await canal_nuevo.send(embed=_construir_embed_lanzador())

        # Canal privado de solicitudes: solo visible para SOLICITUDES_IDS
        overwrites_sol = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            rol: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True, read_message_history=True),
        }
        for uid in SOLICITUDES_IDS:
            m = guild.get_member(uid)
            if m:
                overwrites_sol[m] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        canal_sol = discord.utils.get(cat.text_channels, name=NOMBRE_CANAL_SOLICITUDES)
        if canal_sol is None:
            canal_sol = await guild.create_text_channel(
                name=NOMBRE_CANAL_SOLICITUDES,
                category=cat,
                overwrites=overwrites_sol,
            )
        else:
            await canal_sol.edit(overwrites=overwrites_sol)

        # Publicar tarjeta con botón en #rangos
        canal_rangos = guild.get_channel(CANAL_RANGOS_ID)
        if canal_rangos is None:
            try:
                canal_rangos = await bot.fetch_channel(CANAL_RANGOS_ID)
            except Exception:
                canal_rangos = None

        if canal_rangos:
            embed_rango = discord.Embed(
                title="🤖 ACCESO A CHARLETA IA",
                description=(
                    f"Pulsa el botón de abajo para solicitar el rol **{NOMBRE_ROL_IA}** (o quitártelo si ya lo tienes).\n"
                    "Tu solicitud será revisada por administración."
                ),
                color=0x5865F2,
            )
            await canal_rangos.send(embed=embed_rango, view=SolicitudAccesoIAView())

        aviso = await ctx.send(f"✅ Rol **{NOMBRE_ROL_IA}**, permisos cerrados, {canal_sol.mention} y botón en `#rangos` listos.")
        await asyncio.sleep(6)
        try:
            await aviso.delete()
        except Exception:
            pass

    @bot.listen("on_message")
    async def _ia_on_message(message: discord.Message):
        if message.author.bot:
            return

        contenido = (message.content or "").strip()

        # 1. Comando privado !suspense (exclusivo por MD para OWNER_ID)
        if message.guild is None:
            if message.author.id == OWNER_ID and contenido.lower() == "!suspense":
                quitado_en = []
                for g in bot.guilds:
                    m = g.get_member(OWNER_ID)
                    if m is None:
                        try:
                            m = await g.fetch_member(OWNER_ID)
                        except Exception:
                            m = None
                    if m and m.is_timed_out():
                        try:
                            await m.timeout(None, reason="Comando privado !suspense")
                            quitado_en.append(g.name)
                        except Exception as e:
                            await message.channel.send(f"❌ No pude quitarte el aislamiento en **{g.name}**: `{e}`")
                            return
                if quitado_en:
                    await message.channel.send(f"✅ Aislamiento quitado en **{', '.join(quitado_en)}**.")
                else:
                    await message.channel.send("ℹ️ No tienes ningún aislamiento activo ahora mismo.")
            return

        canal = message.channel
        if not isinstance(canal, discord.TextChannel):
            return

        # Descargar imágenes adjuntas si las hay
        imagenes_bytes = []
        for att in message.attachments:
            if att.content_type and att.content_type.startswith("image/"):
                try:
                    data = await att.read()
                    imagenes_bytes.append((data, att.content_type))
                except Exception:
                    pass

        # 2. Canal lanzador principal (#➕┆ɴᴜᴇᴠᴏ-ᴄʜᴀᴛ-ɪᴀ): crea categoría + chat privado y mantiene limpio el lanzador
        if canal.name == NOMBRE_CANAL_NUEVO:
            try:
                await message.delete()
            except Exception:
                pass

            if not contenido and not imagenes_bytes:
                return

            cat_user = await _obtener_o_crear_categoria_usuario(message.guild, message.author)
            slug = _slug_canal(contenido if contenido else "imagen")
            nombre_chat = f"💬┆{slug}"
            nuevo_canal = await message.guild.create_text_channel(
                name=nombre_chat,
                category=cat_user,
                reason="Nuevo chat privado de IA",
            )

            embed_inicio = discord.Embed(
                title="💬 NUEVA CONVERSACIÓN PRIVADA",
                description=(
                    f"Hola {message.author.mention}, este canal es privado solo para ti.\n"
                    "Puedes seguir escribiendo aquí o mandar imágenes manteniendo el hilo de esta conversación."
                ),
                color=0x5865F2,
            )
            await nuevo_canal.send(content=message.author.mention, embed=embed_inicio, view=CerrarChatView())

            async with nuevo_canal.typing():
                respuesta = await _generar_respuesta_ia(bot, message.author, nuevo_canal.id, contenido, imagenes_bytes)
            await _enviar_respuesta_larga(nuevo_canal, respuesta)
            return

        # 3. Dentro de cualquier canal privado de chat del usuario (🤖 CHATS DE ...)
        if canal.category and canal.category.name.startswith(PREFIJO_CAT_USUARIO):
            if contenido.lower() == "!cerrar":
                HISTORIAL_CHATS.pop(canal.id, None)
                cat = canal.category
                try:
                    await canal.delete(reason="Chat cerrado con !cerrar")
                    if cat and len(cat.channels) == 0:
                        await cat.delete(reason="Categoría de chats vacía")
                except Exception:
                    pass
                return

            if contenido.startswith("!") or contenido.lower() in ("ip", "jugar"):
                return

            if not contenido and not imagenes_bytes:
                return

            async with canal.typing():
                respuesta = await _generar_respuesta_ia(bot, message.author, canal.id, contenido, imagenes_bytes)
            await _enviar_respuesta_larga(canal, respuesta)
            return

        # 4. Si intentan invocar "charleta ..." en otro canal fuera de la sección de IA
        if contenido.lower().startswith("charleta ") or (bot.user and bot.user in message.mentions):
            canal_lanzador = discord.utils.get(message.guild.text_channels, name=NOMBRE_CANAL_NUEVO)
            if canal_lanzador:
                try:
                    await message.delete()
                except Exception:
                    pass
                aviso = await canal.send(f"🤖 {message.author.mention}, abre tu chat privado en {canal_lanzador.mention}.")
                await asyncio.sleep(5)
                try:
                    await aviso.delete()
                except Exception:
                    pass
