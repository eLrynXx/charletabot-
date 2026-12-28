import asyncio
import discord
from discord.ext import commands

USUARIOS_AUTORIZADOS_SUSTO = {1476943581276147743, 933767465580777513, 722233828671881267}


def _es_autorizado(user_id: int) -> bool:
    return user_id in USUARIOS_AUTORIZADOS_SUSTO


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
    if bot.get_command("susto"):
        return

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


def registrar_comandos_susto(bot: commands.Bot):
    registrar_susto(bot)


def setup(bot: commands.Bot):
    registrar_susto(bot)
