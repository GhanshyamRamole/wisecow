FROM alpine:3.20

RUN apk add --no-cache fortune cowsay netcat-openbsd

WORKDIR /app

COPY wisecow.sh .

RUN chmod +x wisecow.sh

EXPOSE 4499

ENTRYPOINT ["./wisecow.sh"]