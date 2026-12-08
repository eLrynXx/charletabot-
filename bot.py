import os
import discord
from discord.ext import commands
import asyncio
import random
from threading import Thread
from flask import Flask

# --- MINI SERVIDOR WEB (NO TOCAR) ---
app = Flask('')

@app.route('/')
def home():
    return "CharletaBot activo"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# --- CONFIGURACIÓN DEL BOT ---
intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
intents.guilds = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# --- DICCIONARIO EXACTO DE JUEGOS Y SUS IDS ---
JUEGOS = {
    "fivem": {"nombre": "FiveM", "emoji": "🚓", "id": 1476985696345653329},
    "fortnite": {"nombre": "Fortnite", "emoji": "🔫", "id": 1476985762120466494},
    "repo": {"nombre": "REPO", "emoji": "📦", "id": 1476985945147441234},
    "minecraft": {"nombre": "Minecraft", "emoji": "🧱", "id": 1476985951866847273},
    "valorant": {"nombre": "Valorant", "emoji": "🎯", "id": 1476985509787078799},
    "phasmofobia": {"nombre": "Phasmofobia", "emoji": "👻", "id": 1476985886032920707},
    "dbd": {"nombre": "Dead By Daylight", "emoji": "🔪", "id": 1476985598425170073},
    "lol": {"nombre": "LoL", "emoji": "⚔️", "id": 1476986107706085376},
    "amongus": {"nombre": "Among Us", "emoji": "🚀", "id": 1573324656167878708},
}

# --- 1. BOTONES PERMANENTES DE ROLES (#RANGOS) ---
class BotonRol(discord.ui.Button):
    def __init__(self, clave, datos):
        super().__init__(
            label=datos["nombre"],
            emoji=datos["emoji"],
            style=discord.ButtonStyle.secondary,
            custom_id=f"rol_{clave}" # ID fijo para que no caduque nunca
        )
        self.rol_id = datos["id"]
        self.nombre_juego = datos["nombre"]

    async def callback(self, interaction: discord.Interaction):
        rol = interaction.guild.get_role(self.rol_id)
        if not rol:
            await interaction.response.send_message("❌ No encuentro el rol en el servidor.", ephemeral=True)
            return

        if rol in interaction.user.roles:
            await interaction.user.remove_roles(rol)
            await interaction.response.send_message(f"❌ Te has quitado el rol de **{self.nombre_juego}**.", ephemeral=True)
        else:
            await interaction.user.add_roles(rol)
            await interaction.response.send_message(f"✅ Te has puesto el rol de **{self.nombre_juego}**.", ephemeral=True)

class VistaRolesPermanente(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None) # timeout=None hace que nunca caduque
        for clave, datos in JUEGOS.items():
            self.add_item(BotonRol(clave, datos))

@bot.event
async def on_ready():
    # Registra los botones permanentes cada vez que el bot se enciende
    bot.add_view(VistaRolesPermanente())
    print(f"Conectado como {bot.user}")

# --- 2. MENÚ DE IPS FIVEM ---
class MenuServidores(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        opciones = [
            discord.SelectOption(label="Oryzon RP", description="Sacar connect de Oryzon RP", emoji="🌟", value="ory"),
            discord.SelectOption(label="Check point", description="Sacar connect de Check point", emoji="🚩", value="check")
        ]
        super().__init__(placeholder="¿A cuál le damos hoy?", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Este menú no es tuyo, pon `ip` en el chat para sacar el tuyo.", ephemeral=True)
            return

        if self.values[0] == "ory":
            nombre = "Oryzon RP"
            comando = "`connect https://evo-shield.com`"
        else:
            nombre = "Check point"
            comando = "`connect https://evo-filter.com`"

        embed_ip = discord.Embed(
            title=f"🎮 {nombre}",
            description=f"Toma {self.autor.mention}, pégalo en el **F8**:\n\n{comando}",
            color=discord.Color.green()
        )
        embed_ip.set_footer(text="Se borra en 15s para no ensuciar.")
        await interaction.response.edit_message(content=self.autor.mention, embed=embed_ip, view=None)
        
        await asyncio.sleep(15)
        try:
            await interaction.message.delete()
        except:
            pass

class VistaIP(discord.ui.View):
    def __init__(self, autor):
        super().__init__(timeout=25)
        self.add_item(MenuServidores(autor))

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except:
            pass

# --- 3. MENÚ PARA AVISAR A ROLES DE JUEGOS ---
class MenuJuegos(discord.ui.Select):
    def __init__(self, autor):
        self.autor = autor
        opciones = [
            discord.SelectOption(label=datos["nombre"], emoji=datos["emoji"], value=clave)
            for clave, datos in JUEGOS.items()
        ]
        super().__init__(placeholder="¿A qué jugamos?", options=opciones)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.autor:
            await interaction.response.send_message("Pon `jugar` tú si quieres avisar a la peña.", ephemeral=True)
            return

        clave = self.values[0]
        rol_id = JUEGOS[clave]["id"]
        mencion_rol = f"<@&{rol_id}>"

        frases = [
            f"Illo {mencion_rol}, {self.autor.mention} está buscando peña para darle caña. Meteos a la cueva.",
            f"Eeeh {mencion_rol}, dice {self.autor.mention} que si os hacéis unas partidas o qué.",
            f"Atentos {mencion_rol}, {self.autor.mention} ya está listo. Id entrando a llamada que empezamos.",
            f"Venga {mencion_rol}, {self.autor.mention} está esperando gente. No os hagáis los locos."
        ]

        await interaction.message.delete()
        await interaction.channel.send(random.choice(frases))

class VistaJuegos(discord.ui.View):
    def __init__(self, autor):
        super().__init__(timeout=25)
        self.add_item(MenuJuegos(autor))

    async def on_timeout(self):
        try:
            await self.mensaje.delete()
        except:
            pass

# --- 4. CREADOR DE CUEVAS AUTOMÁTICO ---
canales_temporales = []

@bot.event
async def on_voice_state_update(member, before, after):
    if after.channel and after.channel.name == "➕ Crear Cueva Temporal":
        categoria = after.channel.category
        nuevo_canal = await member.guild.create_voice_channel(
            name=f"🔊 Cueva de {member.display_name}",
            category=categoria
        )
        canales_temporales.append(nuevo_canal.id)
        await member.move_to(nuevo_canal)

    if before.channel and before.channel.id in canales_temporales:
        if len(before.channel.members) == 0:
            canales_temporales.remove(before.channel.id)
            await before.channel.delete()

# --- EVENTO PRINCIPAL DE MENSAJES ---
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    texto = message.content.lower().strip()

    # COMANDO ADMIN: !panelroles (Pone el mensaje de botones en #rangos)
    if texto == "!panelroles" and message.author.guild_permissions.administrator:
        try:
            await message.delete()
        except:
            pass
        embed_roles = discord.Embed(
            title="🎮 ROLES DE JUEGOS",
            description="Pulsa los botones de abajo para ponerte o quitarte los roles de los juegos a los que sueles darle.\n\n*Así te enterarás cuando la peña busque gente para jugar.*",
            color=discord.Color.purple()
        )
        await message.channel.send(embed=embed_roles, view=VistaRolesPermanente())

    # COMANDO: ip
    elif texto == "ip":
        try:
            await message.delete()
        except:
            pass
        embed = discord.Embed(description=f"Dime {message.author.mention}, ¿a qué servidor vas a entrar?", color=discord.Color.blurple())
        vista = VistaIP(message.author)
        msg = await message.channel.send(content=message.author.mention, embed=embed, view=vista)
        vista.mensaje = msg

    # COMANDO: jugar
    elif texto == "jugar":
        try:
            await message.delete()
        except:
            pass
        embed = discord.Embed(description=f"{message.author.mention}, elige el juego para pegar el toque a la gente:", color=discord.Color.orange())
        vista = VistaJuegos(message.author)
        msg = await message.channel.send(content=message.author.mention, embed=embed, view=vista)
        vista.mensaje = msg

keep_alive()
bot.run(os.environ['TOKEN'])
