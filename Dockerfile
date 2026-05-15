FROM mcr.microsoft.com/playwright:v1.48.0-focal

WORKDIR /app

RUN apt-get update && apt-get install -y python3-pip && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip3 install -q -r requirements.txt

COPY pw_server.py .
COPY static/ static/

EXPOSE 3000 3001

CMD ["python3", "pw_server.py"]
