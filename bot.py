import os
import time
from datetime import timedelta
from collections import defaultdict

import discord
from google import genai
from pydantic import BaseModel
from dotenv import load_dotenv

# Load secret keys
load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not DISCORD_TOKEN or not GEMINI_API_KEY:
    raise ValueError("API keys missing. Check your .env file.")

ai_client = genai.Client(api_key=GEMINI_API_KEY)


class CheckResult(BaseModel):
    is_bad: bool


intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = discord.Client(intents=intents)

user_msg_times = defaultdict(list)


@bot.event
async def on_ready():
    print(f"{bot.user} is online!")
    print("AI Spam Detection Started!")


@bot.event
async def on_message(message):

    if message.author.bot or not message.guild:
        return

    if message.author.guild_permissions.administrator:
        return

    user_id = message.author.id
    now = time.time()

    # Spam detection
    user_msg_times[user_id] = [
        t for t in user_msg_times[user_id]
        if now - t < 5
    ]

    user_msg_times[user_id].append(now)

    if len(user_msg_times[user_id]) >= 5:
        try:
            await message.author.timeout(
                timedelta(minutes=5),
                reason="Message spam"
            )
            await message.channel.send(
                f"⏳ {message.author.mention}, spam detected! 5 min timeout.",
                delete_after=5
            )
            user_msg_times[user_id].clear()

        except discord.Forbidden:
            print("Missing moderation permissions.")

        return

    # AI bad-word detection
    if len(message.content.strip()) > 1:

        prompt = f"""
        Check whether this Discord message contains abusive,
        vulgar or swearing language in Tamil, Tanglish or English.

        Return is_bad as true or false.
        Message: {message.content}
        """

        try:
            response = ai_client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": CheckResult,
                },
            )

            result = CheckResult.model_validate_json(response.text)

            if result.is_bad:
                await message.delete()

                await message.author.timeout(
                    timedelta(minutes=5),
                    reason="Abusive language"
                )

                await message.channel.send(
                    f"🚫 {message.author.mention}, abusive language detected!",
                    delete_after=5
                )

        except discord.Forbidden:
            print("Bot needs Manage Messages and Moderate Members.")

        except Exception as e:
            print(f"AI Detection Error: {e}")


bot.run(DISCORD_TOKEN)