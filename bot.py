import os
import asyncio
import logging
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Переменные окружения (их зададим на Render)
TOKEN = os.environ["8534021235:AAEk4YWqV91SCB6y9HxSdIdntDDhyhNgJwc"]
# Render сам подставляет внешний URL вашего сервиса
URL = os.environ.get("RENDER_EXTERNAL_URL")
PORT = int(os.getenv("PORT", 8000))

# --- Обработчики команд (те же, что были) ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привет! Я эхо-бот. Напиши что-нибудь, и я повторю.")

async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Вы сказали: {update.message.text}")

# --- Запуск приложения ---
async def main():
    # Создаём объект Application (без Updater, так как webhook)
    app = Application.builder().token(TOKEN).updater(None).build()
    
    # Добавляем обработчики
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))
    
    # Устанавливаем webhook (Telegram будет слать обновления на этот URL)
    await app.bot.set_webhook(url=f"{URL}/telegram", allowed_updates=Update.ALL_TYPES)
    logging.info(f"Webhook set to {URL}/telegram")
    
    # Создаём Starlette-приложение с двумя эндпоинтами:
    # /telegram — сюда Telegram будет присылать обновления (POST)
    # /healthcheck — Render проверяет, жив ли сервис (GET)
    async def telegram(request: Request) -> Response:
        # Получаем JSON от Telegram и кладём в очередь обновлений
        await app.update_queue.put(Update.de_json(await request.json(), app.bot))
        return Response()
    
    async def health(_: Request) -> PlainTextResponse:
        return PlainTextResponse("OK")
    
    starlette_app = Starlette(routes=[
        Route("/telegram", telegram, methods=["POST"]),
        Route("/healthcheck", health, methods=["GET"]),
    ])
    
    # Запускаем веб-сервер (uvicorn)
    import uvicorn
    server = uvicorn.Server(
        uvicorn.Config(starlette_app, host="0.0.0.0", port=PORT, log_level="info")
    )
    
    # Запускаем Telegram-приложение и веб-сервер одновременно
    async with app:
        await app.start()
        await server.serve()
        await app.stop()

if __name__ == "__main__":
    asyncio.run(main())