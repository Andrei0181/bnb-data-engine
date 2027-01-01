FROM python:3.11-slim
WORKDIR /app
COPY . /app
ENV PORT=7860
ENV PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["python3", "-u", "swarm_bot/paid_v32_gateway.py"]
