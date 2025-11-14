# NIKO SUN - Backend API

Backend API para la plataforma de inversión solar fraccionada NIKO SUN.

## Stack Tecnológico

- **Framework**: FastAPI 0.104+
- **Base de Datos**: PostgreSQL 15
- **ORM**: SQLAlchemy 2.0 (async)
- **Migraciones**: Alembic
- **Cache**: Redis 7
- **Web3**: web3.py (integración blockchain)
- **Auth**: JWT (python-jose)

## Estructura del Proyecto

```
backend/
├── app/
│   ├── api/
│   │   ├── deps.py           # Dependencias (get_db, get_current_user)
│   │   └── v1/
│   │       ├── auth.py       # Endpoints de autenticación
│   │       ├── projects.py   # Endpoints de proyectos
│   │       └── tokens.py     # Endpoints de tokens
│   ├── core/
│   │   ├── config.py         # Configuración (Pydantic Settings)
│   │   ├── database.py       # SQLAlchemy setup
│   │   └── security.py       # JWT, passwords
│   ├── models/               # Modelos SQLAlchemy
│   ├── schemas/              # Schemas Pydantic
│   ├── services/             # Lógica de negocio
│   ├── blockchain/           # Web3 integration (próximo)
│   └── main.py               # Aplicación FastAPI
├── alembic/                  # Migraciones
├── tests/                    # Tests
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Setup Local

### 1. Requisitos Previos

- Python 3.11+
- PostgreSQL 15+
- Redis 7+ (opcional)

### 2. Instalación

```bash
# Clonar repositorio
cd backend

# Crear entorno virtual
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt

# Copiar variables de entorno
cp .env.example .env
# Editar .env con tus configuraciones
```

### 3. Configurar Base de Datos

```bash
# Crear base de datos PostgreSQL
createdb nikosun_db

# O con Docker
docker-compose up -d db
```

### 4. Ejecutar Migraciones

```bash
# Crear migración inicial
alembic revision --autogenerate -m "Initial migration"

# Aplicar migraciones
alembic upgrade head
```

### 5. Ejecutar Servidor

```bash
# Desarrollo
uvicorn app.main:app --reload --port 8000

# O con Docker Compose (incluye DB + Redis)
docker-compose up
```

La API estará disponible en: http://localhost:8000

- **Documentación interactiva**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Endpoints Principales

### Autenticación (`/api/v1/auth`)

- `POST /register` - Registrar nuevo usuario
- `POST /login` - Login con email/password
- `POST /refresh` - Refrescar access token
- `GET /me` - Obtener usuario actual
- `PUT /me` - Actualizar usuario actual

### Proyectos (`/api/v1/projects`)

- `GET /` - Listar proyectos (paginado)
- `GET /{project_id}` - Detalle de proyecto con métricas
- `POST /` - Crear proyecto (admin)
- `PUT /{project_id}` - Actualizar proyecto (admin)
- `GET /{project_id}/metrics` - Métricas del proyecto

### Tokens (`/api/v1/tokens`)

- `POST /purchase` - Comprar tokens
- `GET /portfolio` - Portfolio del usuario autenticado
- `GET /portfolio/{wallet_address}` - Portfolio de cualquier wallet
- `POST /balance` - Balance de tokens

## Variables de Entorno

```bash
# Database
DATABASE_URL=postgresql+asyncpg://nikosun:password@localhost:5432/nikosun_db

# Security
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Blockchain (Polygon Mumbai Testnet)
POLYGON_RPC_URL=https://rpc-mumbai.maticvigil.com
DEPLOYER_PRIVATE_KEY=0xYOUR_PRIVATE_KEY
CONTRACT_ADDRESS=

# NASA API
NASA_API_KEY=DEMO_KEY

# Frontend
FRONTEND_URL=http://localhost:3000
CORS_ORIGINS=["http://localhost:3000"]
```

## Desarrollo

### Crear Nueva Migración

```bash
alembic revision --autogenerate -m "Descripción del cambio"
alembic upgrade head
```

### Ejecutar Tests

```bash
pytest
pytest --cov=app tests/
```

### Formateo de Código

```bash
black app/
ruff check app/
```

## Modelos de Datos

### User
- Email, password, wallet address
- Roles: investor, admin

### Project
- Proyecto solar con especificaciones técnicas
- Tokenización (total_tokens, token_price_usd)
- Blockchain (contract_address, contract_token_id)
- Métricas acumuladas

### TokenOwnership
- Relación wallet-proyecto
- Cantidad de tokens
- Retornos acumulados (energía, ingresos, CO2)

### Transaction
- Registro de todas las operaciones
- Tipos: mint, transfer, payout, energy_record
- Hash blockchain para trazabilidad

### EnergyRecord
- Generación diaria de energía por proyecto
- Datos meteorológicos (irradiancia, temperatura)

## API Authentication

La mayoría de endpoints requieren autenticación JWT. Pasos:

1. **Registrarse**: `POST /api/v1/auth/register`
2. **Login**: `POST /api/v1/auth/login` → obtener `access_token`
3. **Usar token**: Incluir en header:
   ```
   Authorization: Bearer YOUR_ACCESS_TOKEN
   ```

## Docker Compose

```bash
# Iniciar todos los servicios
docker-compose up -d

# Ver logs
docker-compose logs -f api

# Detener
docker-compose down

# Limpiar (incluyendo volúmenes)
docker-compose down -v
```

## Próximos Pasos

1. ✅ Backend core implementado
2. ⏳ Integración blockchain (web3.py)
3. ⏳ Sistema de simulación de energía
4. ⏳ Celery para tareas asíncronas
5. ⏳ Tests completos

## Soporte

Para dudas o issues, crear un issue en el repositorio.
