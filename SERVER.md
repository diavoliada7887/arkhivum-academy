# Academy v2 — тестовый стенд
Ветка academy-v2, main и прежний index.html не изменены. 98 кейсов + 74 термина. PostgreSQL хранит попытки и сессии, пользователи создаются администратором.
1. git clone -b academy-v2 https://github.com/diavoliada7887/arkhivum-academy.git
2. cd arkhivum-academy; cp .env.example .env
3. Установить DB_PASSWORD как случайную hex-строку (openssl rand -hex 32); PUBLIC_ORIGIN — точный HTTPS origin. Не коммитить .env.
4. docker compose up -d --build
5. docker compose exec app python create_user.py oksana
6. docker compose exec app python create_user.py timofey
7. curl http://127.0.0.1:8085/api/health
8. Настроить DNS, TLS и Nginx по deploy/nginx.example.conf, включая limit_req_zone; nginx -t перед reload. PostgreSQL не опубликован наружу. До настройки HTTPS не открывать приложение в Интернет.
Для локальной проверки через SSH-туннель: PUBLIC_ORIGIN=http://localhost:8085, COOKIE_SECURE=false; открыть localhost:8085. Вернуть HTTPS-настройки перед публикацией.
Обновление: git pull --ff-only; docker compose up -d --build. Не применять down -v. Backup: docker compose exec -T db pg_dump -U academy -Fc academy > academy.dump; хранить копию вне сервера, проверять восстановление.
Ограничения прототипа: ручной ввод проверяет точное нормализованное совпадение, не выполняет команды; старый прогресс импортируется как архив, не пересчитывает веса; вопросы и термины версионируются в JSON, ID не переставлять. История попыток и веса вычисляются на сервере. Нет отдельной таблицы тестовых сессий, полноценной миграции, тестов и проверенного восстановления. Не считать production-ready до проверки.
