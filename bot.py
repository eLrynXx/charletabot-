import os
import discord
from discord.ext import commands
import asyncio
from threading import Thread
from flask import Flask

# Mini servidor web para mantener el bot despierto gratis
app = Flask('')

@app.route('/')
def home():
    return "Bot encendido"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# Configuración del bot
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# --- MENÚ DESPLEGABLE ---
class MenuServidores(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        opciones = [
            discord.SelectOption(
                label="Oryzon RP",
                description="Obtener comando connect para Oryzon RP",
                emoji="🌟",
                value="ory"
            ),
            discord.SelectOption(
                label="Check point",
                description="Obtener comando connect para Check point",
                emoji="🚩",
                value="check"
            )
        ]
        super().__init__(
            placeholder="Elige el servidor al que quieres conectar...",
            min_values=1,
            max_values=1,
            options=opciones
        )

    async def callback(self, interaction: discord.Interaction):
        # Evita que otra persona toque el menú que pediste tú
        if interaction.user != self.autor:
            await interaction.response.send_message(
                "❌ Este menú no es para ti. Escribe `ip` para abrir el tuyo.",
                ephemeral=True
            )
            return

        # Elegir el connect según la opción marcada
        if self.values[0] == "ory":
            nombre = "Oryzon RP"
            comando = "`connect https://evo-shield.com`"
        else:
            nombre = "Check point"
            comando = "`connect https://evo-filter.com`"

        # Crear la tarjeta bonita con la IP
        embed_ip = discord.Embed(
            title=f"🎮 Conexión a {nombre}",
            description=f"{self.autor.mention}, copia y pega esto en tu consola **F8**:\n\n{comando}",
            color=discord.Color.green()
        )
        embed_ip.set_footer(text="Este mensaje se borrará automáticamente en 15 segundos.")

        # Editar el mensaje quitando el menú y mostrando la IP
        await interaction.response.edit_message(content=self.autor.mention, embed=embed_ip, view=None)
        
        # Esperar 15 segundos y borrar todo
        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except discord.NotFound:
            pass

class VistaMenu(discord.ui.View):
    def __init__(self, autor):
        super().__init__(timeout=25) # Si en 25s no elige nada, caduca
        self.autor = autor
        self.add_item(MenuServidores(autor))

    async def on_timeout(self):
        # Si pasa el tiempo y no eligió nada, borra el mensaje
        try:
            await self.mensaje.delete()
        except:
            pass

# --- EVENTO DE MENSAJES ---
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.content.lower() == "ip":
        # 1. Borra el mensaje del usuario AL INSTANTE
        try:
            await message.delete()
        except discord.Forbidden:
            print("Falta permiso de Gestionar Mensajes")

        # 2. Crea el mensaje de bienvenida al menú
        embed_inicio = discord.Embed(
            title="🖥️ Selector de Servidor - FiveM",
            description=f"¡Hola {message.author.mention}! ¿A qué servidor quieres conectarte hoy?\nSelecciona una opción en el menú de abajo:",
            color=discord.Color.blurple()
        )

        vista = VistaMenu(message.author)
        bot_msg = await message.channel.send(content=message.author.mention, embed=embed_inicio, view=vista)
        vista.mensaje = bot_msg

keep_alive()
bot.run(os.environ['TOKEN'])
