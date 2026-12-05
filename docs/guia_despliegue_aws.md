# Guía de Despliegue en AWS (EC2 + Gunicorn + Nginx + HTTPS)

Esta guía resume los pasos para publicar **SmartConnect** en una instancia **AWS EC2 (Ubuntu 22.04/24.04)** con **HTTPS**, **`DEBUG=False`** y variables de entorno fuera del repositorio.

## 1. Requisitos previos en AWS
- Instancia **EC2 Ubuntu** con Security Group permitiendo puertos:
  - `22` (SSH solo desde tu IP)
  - `80` (HTTP para validación Certbot y redirección a HTTPS)
  - `443` (HTTPS público)
- Dominio o subdominio apuntando a la IP pública de EC2 (`52.203.145.84`) para emitir certificado TLS con Let's Encrypt. Si aún no creas uno en DuckDNS/No-IP, puedes usar directamente **`52-203-145-84.sslip.io`** (resuelve automáticamente a `52.203.145.84` sin registrar cuenta).

## 2. Clonar proyecto y preparar entorno virtual

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip nginx certbot python3-certbot-nginx git
git clone https://github.com/Moniiwiis/SmartConnect_DM_KM.git
cd SmartConnect_DM_KM
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install gunicorn
```

## 3. Configurar `.env` fuera de Git

```bash
cp .env.example .env
nano .env
```

Completa en `.env`:
```env
DJANGO_SECRET_KEY=<generar-clave-larga-aleatoria>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,52.203.145.84,52-203-145-84.sslip.io
DJANGO_CSRF_TRUSTED_ORIGINS=https://52-203-145-84.sslip.io
SMARTCONNECT_AUTHORS=Nombre Apellido 1,Nombre Apellido 2
SMARTCONNECT_READER_SECRET=<clave-lector-produccion>
SMARTCONNECT_DEMO_PASSWORD=<clave-demo-segura>
```

## 4. Migraciones, semillas y archivos estáticos

```bash
python manage.py migrate
python manage.py seed_demo
python manage.py collectstatic --noinput
```

## 5. Servicio Systemd para Gunicorn

Crear `/etc/systemd/system/smartconnect.service`:

```ini
[Unit]
Description=SmartConnect Gunicorn daemon
After=network.target

[Service]
User=ubuntu
Group=www-data
WorkingDirectory=/home/ubuntu/SmartConnect_DM_KM
ExecStart=/home/ubuntu/SmartConnect_DM_KM/.venv/bin/gunicorn \
          --workers 3 \
          --bind unix:/run/smartconnect.sock \
          config.wsgi:application

[Install]
WantedBy=multi-user.target
```

Activar:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now smartconnect
```

## 6. Nginx + Certificado HTTPS (Certbot)

Crear `/etc/nginx/sites-available/smartconnect`:

```nginx
server {
    listen 80;
    server_name 52-203-145-84.sslip.io 52.203.145.84;

    location /static/ {
        alias /home/ubuntu/SmartConnect_DM_KM/staticfiles/;
    }

    location / {
        include proxy_params;
        proxy_pass http://unix:/run/smartconnect.sock;
    }
}
```

Habilitar sitio y activar HTTPS:
```bash
sudo ln -s /etc/nginx/sites-available/smartconnect /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl restart nginx
sudo certbot --nginx -d 52-203-145-84.sslip.io
```

## 7. Verificación post-despliegue
1. `GET https://52-203-145-84.sslip.io/api/info/` → `200 OK` JSON con autores y proyecto.
2. `GET https://52-203-145-84.sslip.io/api/ruta-inexistente/` → `404 Not Found` en formato **JSON** (`handler404` con `DEBUG=False`).
3. `POST https://52-203-145-84.sslip.io/api/token/` → `200 OK` con JWT y pruebas de los 3 medios desde Apidog.
