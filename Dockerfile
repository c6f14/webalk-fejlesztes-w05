FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY MeetingNotesAPI_NET10/MeetingNotesAPI/MeetingNotesAPI.csproj ./
RUN dotnet restore MeetingNotesAPI.csproj
COPY MeetingNotesAPI_NET10/MeetingNotesAPI/ ./
RUN dotnet publish MeetingNotesAPI.csproj -c Release --no-restore -o /publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS api
WORKDIR /app
COPY --from=build /publish/ ./
COPY docker/start-api.sh ./start-api.sh
RUN mkdir -p /app/private && chown app:app /app/private
USER app
ENV ASPNETCORE_HTTP_PORTS=8080
ENTRYPOINT ["sh", "/app/start-api.sh"]

FROM api AS demo
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /demo
COPY MeetingNotes_HTML5/ ./MeetingNotes_HTML5/
COPY tests/browser.py ./tests/browser.py
USER app
ENV W05_DEMO_CONTAINER=1 W05_DEMO_API_DIR=/app PYTHONUNBUFFERED=1
ENTRYPOINT ["python3", "tests/browser.py", "--demo"]

FROM nginx:stable-alpine AS web
COPY MeetingNotes_HTML5/ /usr/share/nginx/html/
COPY docker/config.js /usr/share/nginx/html/js/config.js
COPY docker/default.conf /etc/nginx/conf.d/default.conf
