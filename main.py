import discord
import os
from dotenv import load_dotenv

# Загружаем переменные из .env файла
load_dotenv()

# Включаем доступ к тексту сообщений
intents = discord.Intents.default()
intents.message_content = True

client = discord.Client(intents=intents)

@client.event
async def on_ready():
    print(f'Бот {client.user} готов к работе!')

@client.event
async def on_message(message):
    if message.author == client.user:
        return

    if message.content.startswith('!привет'):
        await message.channel.send('Привет! Я на Python.')

# Берем токен из переменной окружения
TOKEN = os.getenv('DISCORD_TOKEN')
client.run(TOKEN)
