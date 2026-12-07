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

# ESCRIBE AQUÍ TUS MENSAJES Y RESPUESTAS
respuestas = {
    "check": "`connect https://evo-filter.com`",
    "ory": "`connect https://evo-shield.com`",
}

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    texto = message.content.lower()
    if texto in respuestas:
        # 1. Borra tu mensaje AL INSTANTE
        try:
            await message.delete()
        except discord.Forbidden:
            print("Falta permiso de Gestionar Mensajes")

        # 2. Envía la respuesta y espera 5 segundos para borrarla
        bot_msg = await message.channel.send(respuestas[texto])
        await asyncio.sleep(5)
        await bot_msg.delete()

keep_alive()
bot.run(os.environ['TOKEN'])
