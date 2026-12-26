import asyncio
import discord
from discord.ext import commands

AUTORIZADOS_SUSTO = [1476943581276147743, 933767465580777513, 722233828671881267]


def registrar_susto(bot):
    @bot.command(name="susto")
    async def cmd_susto(ctx, objetivo: str = None):
        if ctx.author.id != OWNER_ID:
            return

        try:
            await ctx.message.delete()
        except Exception:
            pass

        if not ctx.guild or not objetivo:
            return

        member = None
        if ctx.message.mentions:
            member = ctx.message.mentions[0]
        else:
            limpio = objetivo.strip().strip("<@!>")
            if limpio.isdigit():
                uid = int(limpio)
                member = ctx.guild.get_member(uid)
                if member is None:
                    try:
                        member = await ctx.guild.fetch_member(uid)
                    except Exception:
                        member = None

        if member is None or not member.voice or not member.voice.channel:
            try:
                await ctx.author.send("ℹ️ El usuario no está conectado a ningún canal de voz ahora mismo.")
            except Exception:
                pass
            return

        canal_original = member.voice.channel
        guild = ctx.guild
        salas_creadas = []

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False, connect=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, move_members=True, manage_channels=True),
            member: discord.PermissionOverwrite(view_channel=True, connect=True),
        }

        try:
            for _ in range(4):
                canal_tmp = await guild.create_voice_channel(
                    name=".",
                    overwrites=overwrites,
                    reason="Susto temporal",
                )
                salas_creadas.append(canal_tmp)

            for i in range(8):
                if not member.voice or not member.voice.channel:
                    break
                destino = salas_creadas[i % len(salas_creadas)]
                await member.move_to(destino)
                await asyncio.sleep(0.25)

            if member.voice and member.voice.channel:
                await member.move_to(canal_original)
        except Exception:
            pass
        finally:
            for c in salas_creadas:
                try:
                    await c.delete(reason="Limpieza susto temporal")
                except Exception:
                    pass
