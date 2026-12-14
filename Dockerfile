FROM python:3.11-slim
WORKDIR /app
COPY . .
ENV PYTHONPATH=/app
CMD ["python3", "-m", "swarm_bot.apify_actor"]
