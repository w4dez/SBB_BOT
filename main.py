import asyncio
from aiogram import Bot,Dispatcher
from aiogram.types import Message
from aiogram.filters import Command

BOT_TOKEN = "9211225074:AAEujytO9Wi_X68Dfgy7JZReESG1GwbY3DY"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def handle_start(massage: Message):
    await massage.answer("Hello!")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
