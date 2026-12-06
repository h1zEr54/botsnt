import discord
from discord.ext import commands
import os
import asyncio
from dotenv import load_dotenv

# Загружаем переменные из .env (если запускаешь локально)
load_dotenv()

# --- НАСТРОЙКИ ---
# Вставь сюда ID канала, куда бот будет присылать логи
LOG_CHANNEL_ID = 123456789012345678  # <--- ОБЯЗАТЕЛЬНО ЗАМЕНИ

# Настройка интентов (доступов)
intents = discord.Intents.default()
intents.message_content = True  # Чтобы читать текст сообщений
intents.members = True          # Чтобы видеть участников
intents.voice_states = True     # Чтобы видеть голосовые каналы

bot = commands.Bot(command_prefix="!", intents=intents)

# Временное хранилище для удаленных сообщений
deleted_messages_cache = {}

# --- СОБЫТИЯ ---

@bot.event
async def on_ready():
    print(f'Бот {bot.user} готов к работе!')
    print(f'Логи будут отправляться в канал с ID: {LOG_CHANNEL_ID}')
    
    # Устанавливаем статус "В сети"
    try:
        await bot.change_presence(
            status=discord.Status.online, 
            activity=discord.Game(name="слежу за порядком")
        )
        print("Статус 'В сети' успешно установлен.")
    except Exception as e:
        print(f"Не удалось установить статус: {e}")

    # Проверяем, видит ли бот канал для логов
    channel = bot.get_channel(LOG_CHANNEL_ID)
    if not channel:
        print("⚠️ ВНИМАНИЕ: Бот не видит канал для логов! Проверь ID или права доступа.")

# 1. ЛОГИ ГОЛОСОВЫХ КАНАЛОВ
@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return

    log_channel = bot.get_channel(LOG_CHANNEL_ID)
    if not log_channel:
        return

    # Вход в канал
    if before.channel is None and after.channel is not None:
        await log_channel.send(f"🔊 {member.mention} зашёл в {after.channel.mention}")

    # Выход из канала
    elif before.channel is not None and after.channel is None:
        await log_channel.send(f"🔇 {member.mention} вышел из {before.channel.mention}")

    # Переход между каналами
    elif before.channel != after.channel and before.channel and after.channel:
        await log_channel.send(f"🔄 {member.mention} перешёл из {before.channel.mention} в {after.channel.mention}")

    # Микрофон (пользователь сам выключает/включает)
    if before.self_mute != after.self_mute:
        state = "выключил" if after.self_mute else "включил"
        await log_channel.send(f"🎤 {member.mention} {state} микрофон.")

    # Микрофон (модератор выключает/включает)
    if before.mute != after.mute:
        state = "заглушен сервером" if after.mute else "разглушен сервером"
        await log_channel.send(f"🔇 {member.mention} {state}.")

    # Наушники (пользователь сам выключает/включает)
    if before.self_deaf != after.self_deaf:
        state = "выключил" if after.self_deaf else "включил"
        await log_channel.send(f"🎧 {member.mention} {state} наушники.")

# 2. ЛОГИ УДАЛЕННЫХ СООБЩЕНИЙ
@bot.event
async def on_message_delete(message):
    if message.author.bot:
        return

    log_channel = bot.get_channel(LOG_CHANNEL_ID)
    if not log_channel:
        return

    # Сохраняем в кэш
    deleted_messages_cache[message.id] = {
        "author": message.author,
        "content": message.content,
        "channel": message.channel,
        "time": message.created_at,
        "attachments": [att.url for att in message.attachments]
    }

    # Ждём 2 секунды, чтобы аудит-лог успел обновиться
    await asyncio.sleep(2)

    # Если сообщение всё ещё в кэше — его удалил сам автор
    if message.id in deleted_messages_cache:
        data = deleted_messages_cache.pop(message.id)
        
        embed = discord.Embed(
            title="🗑️ Сообщение удалено",
            description=f"**Автор:** {data['author'].mention}\n**Канал:** {data['channel'].mention}",
            color=discord.Color.orange()
        )
        
        content = data["content"] if data["content"] else "*Текст отсутствует (возможно, вложение)*"
        embed.add_field(name="Содержимое", value=content[:1024], inline=False)
        
        if data["attachments"]:
            embed.add_field(name="Вложения", value="\n".join(data["attachments"]), inline=False)

        await log_channel.send(embed=embed)

# 3. ОТСЛЕЖИВАНИЕ АУДИТ-ЛОГА (кто удалил чужое сообщение)
@bot.event
async def on_audit_log_entry_create(entry):
    # Нас интересует только удаление сообщений
    if entry.action != discord.AuditLogAction.message_delete:
        return

    # Проверяем, есть ли это сообщение в нашем кэше
    msg_id = entry.extra.message_id
    if msg_id not in deleted_messages_cache:
        return

    # Достаём данные из кэша и удаляем его
    data = deleted_messages_cache.pop(msg_id)

    log_channel = bot.get_channel(LOG_CHANNEL_ID)
    if not log_channel:
        return

    embed = discord.Embed(
        title="🗑️ Сообщение удалено модератором",
        description=f"**Автор:** {data['author'].mention}\n**Удалил:** {entry.user.mention}\n**Канал:** {data['channel'].mention}",
        color=discord.Color.red()
    )
    
    content = data["content"] if data["content"] else "*Текст отсутствует*"
    embed.add_field(name="Содержимое", value=content[:1024], inline=False)
    
    if data["attachments"]:
        embed.add_field(name="Вложения", value="\n".join(data["attachments"]), inline=False)

    await log_channel.send(embed=embed)

# --- ЗАПУСК ---
if __name__ == '__main__':
    TOKEN = os.getenv('DISCORD_TOKEN')
    if TOKEN:
        print("Попытка запуска бота...")
        try:
            bot.run(TOKEN)
        except discord.LoginFailure:
            print("❌ ОШИБКА: Неверный токен. Проверь переменную DISCORD_TOKEN на хостинге.")
        except discord.PrivilegedIntentsRequired:
            print("❌ ОШИБКА: Не включены привилегированные интенты (Message Content Intent или Server Members Intent) в Discord Developer Portal.")
        except Exception as e:
            print(f"❌ Критическая ошибка при запуске: {e}")
    else:
        print("❌ Ошибка: Токен не найден! Проверь переменные окружения на хостинге.")
