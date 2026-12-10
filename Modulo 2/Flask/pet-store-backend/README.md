# Lyfter Pet Store - Backend 🐾

API REST para la tienda de productos para mascotas Lyfter Pet Store. Maneja usuarios, productos, carritos, ventas, facturas y devoluciones.

**Tecnologías:** Python, Flask, SQLAlchemy (ORM), PostgreSQL, Redis, JWT y pytest.

La documentación técnica, con el diagrama de la base de datos y la justificación de cada decisión, está en [`docs/DOCUMENTATION.md`](docs/DOCUMENTATION.md).

---

## Requisitos

- Python 3.11 o superior
- PostgreSQL corriendo localmente (o una instancia remota)
- Una instancia de Redis (local o en Redis Cloud)

---

## Instalación y ejecución

Todos los comandos se corren **dentro de la carpeta `pet-store-backend`**.

### 1. Instalar las dependencias

```bash
pip install -r requirements.txt
```

### 2. Configurar las variables de entorno

Copiá `.env.example` como `.env` y reemplazá los valores `PLACEHOLDER`:

```env
DATABASE_URL=postgresql+psycopg://postgres:TU_CONTRASEÑA@localhost:5432/pet_store
REDIS_HOST=tu-host-de-redis
REDIS_PORT=12345
REDIS_PASSWORD=tu-contraseña-de-redis
```

> ⚠️ El archivo `.env` está en `.gitignore`. Nunca lo subas al repositorio.

### 3. Generar las llaves para los tokens JWT

```bash
python generate_keys.py
```

Esto crea la carpeta `keys/` con `private.pem` y `public.pem`. También está en `.gitignore`.

### 4. Crear la base de datos

```bash
python init_db.py
```

Crea la base de datos `pet_store` si no existe, todas las tablas, los roles (`admin` y `client`), las 6 categorías y los 10 productos de la tienda. Se puede correr varias veces sin duplicar datos.

### 5. Crear un usuario administrador

```bash
python create_admin.py
```

Pide el nombre, el email y la contraseña (mínimo 8 caracteres).

### 6. Levantar el servidor

```bash
python app.py
```

El servidor queda en `http://127.0.0.1:5000`. En la consola aparecen los mensajes del caché (`Cache HIT`, `Cache MISS` y `Cache INVALIDATED`).

---

## Correr los unit tests

Los tests **no necesitan PostgreSQL ni Redis**: usan una base de datos SQLite en memoria y un Redis falso.

```bash
python run_tests.py
```

Muestra el resumen en la consola y guarda el reporte en `test-reports/test_report.md`.

Para correr los tests directamente con pytest:

```bash
python -m pytest            # todos
python -m pytest -v         # con el nombre de cada test
python -m pytest tests/test_sales.py   # solo un archivo
```

---

## Autenticación

1. Hacé login con `POST /auth/login` o registrate con `POST /auth/register`.
2. Copiá el `access_token` de la respuesta.
3. Mandalo en cada request con el header:
   ```
   Authorization: Bearer <access_token>
   ```
4. El `access_token` vence en 15 minutos. Para obtener uno nuevo sin hacer login otra vez, usá `POST /auth/refresh` con el `refresh_token`.

---

## Endpoints

**Permisos:** 🌐 público · 🔑 cualquier usuario autenticado · 👑 solo admin

### Autenticación

| Método | Ruta | Permiso | Descripción |
|---|---|---|---|
| POST | `/auth/register` | 🌐 | Registra un cliente y devuelve sus tokens |
| POST | `/auth/login` | 🌐 | Inicia sesión |
| POST | `/auth/refresh` | 🌐 | Genera tokens nuevos con el `refresh_token` |
| GET | `/auth/me` | 🔑 | Datos del usuario actual |

### Usuarios

| Método | Ruta | Permiso | Descripción |
|---|---|---|---|
| GET | `/users` | 👑 | Lista los usuarios |
| GET | `/users/<id>` | 🔑 | Ver un usuario (el cliente solo puede ver su propio perfil) |
| POST | `/users` | 👑 | Crea un usuario con cualquier rol |
| PUT | `/users/<id>` | 👑 | Edita nombre, email, contraseña o rol |
| DELETE | `/users/<id>` | 👑 | Elimina un usuario (no si tiene facturas) |
| GET | `/roles` | 👑 | Lista los roles |

### Categorías

| Método | Ruta | Permiso | Descripción |
|---|---|---|---|
| GET | `/categories` | 🔑 | Lista las categorías |
| GET | `/categories/<id>` | 🔑 | Ver una categoría |
| POST | `/categories` | 👑 | Crea una categoría |
| PUT | `/categories/<id>` | 👑 | Renombra una categoría |
| DELETE | `/categories/<id>` | 👑 | Elimina una categoría (no si tiene productos) |

### Productos

| Método | Ruta | Permiso | Descripción |
|---|---|---|---|
| GET | `/products` | 🔑 | Lista los productos. Filtros opcionales: `?category_id=1&search=perro` |
| GET | `/products/<id>` | 🔑 | Ver un producto |
| POST | `/products` | 👑 | Crea un producto |
| PUT | `/products/<id>` | 👑 | Edita uno o varios campos |
| DELETE | `/products/<id>` | 👑 | Elimina un producto |

### Carritos

| Método | Ruta | Permiso | Descripción |
|---|---|---|---|
| GET | `/carts` | 🔑 | Mis carritos. `?status=open` muestra los no finalizados. El admin puede usar `?all=true` |
| POST | `/carts` | 🔑 | Crea un carrito vacío |
| GET | `/carts/<id>` | 🔑 | Ver un carrito con sus productos y total |
| DELETE | `/carts/<id>` | 🔑 | Elimina un carrito abierto |
| POST | `/carts/<id>/items` | 🔑 | Agrega un producto |
| PUT | `/carts/<id>/items/<product_id>` | 🔑 | Cambia la cantidad de un producto |
| DELETE | `/carts/<id>/items/<product_id>` | 🔑 | Quita un producto |
| POST | `/carts/<id>/checkout` | 🔑 | Convierte el carrito en una venta y genera la factura |

### Facturas y devoluciones

| Método | Ruta | Permiso | Descripción |
|---|---|---|---|
| GET | `/invoices` | 🔑 | Mis facturas (el admin ve todas) |
| GET | `/invoices/<número>` | 🔑 | Ver una factura por su número, por ejemplo `INV-000001` |
| PUT | `/invoices/<número>` | 👑 | Edita la dirección de facturación |
| DELETE | `/invoices/<número>` | 👑 | Anula la factura y restaura el stock |
| GET | `/invoices/<número>/returns` | 🔑 | Lista las devoluciones de una factura |
| POST | `/invoices/<número>/returns` | 👑 | Registra una devolución y restaura el stock |

---

## Ejemplos de body

**Registro** (`POST /auth/register`)

```json
{ "name": "Ana Mora", "email": "ana@example.com", "password": "password123" }
```

**Crear producto** (`POST /products`)

```json
{
  "name": "Hueso de Nylon",
  "description": "Juguete resistente para perros.",
  "price": 3500,
  "stock": 12,
  "image_url": "../assets/images/bone.png",
  "category_id": 2
}
```

**Agregar al carrito** (`POST /carts/1/items`)

```json
{ "product_id": 3, "quantity": 2 }
```

**Checkout con tarjeta** (`POST /carts/1/checkout`)

```json
{
  "billing_address": {
    "full_name": "Ana Mora",
    "email": "ana@example.com",
    "phone": "8888-7777",
    "address_line": "200 m norte de la iglesia",
    "city": "Heredia",
    "province": "Heredia",
    "postal_code": "40101",
    "country": "Costa Rica"
  },
  "payment": {
    "method": "card",
    "card_holder": "Ana Mora",
    "card_number": "4111 1111 1111 1111",
    "expiration": "12/30",
    "cvv": "123"
  }
}
```

**Checkout con SINPE Móvil:** igual al anterior, pero con este `payment`:

```json
{ "method": "sinpe", "sinpe_phone": "88887777", "sinpe_reference": "123456789" }
```

**Devolución** (`POST /invoices/INV-000001/returns`). El `invoice_item_id` es el `id` de cada producto que aparece en `items` de la factura.

```json
{
  "items": [{ "invoice_item_id": 1, "quantity": 1 }],
  "reason": "El producto llegó dañado"
}
```

---

## Códigos de respuesta

| Código | Significado |
|---|---|
| 200 / 201 | Éxito / recurso creado |
| 400 | Datos inválidos o incompletos |
| 401 | Sin token, token inválido o credenciales incorrectas |
| 403 | No tenés permisos (se necesita rol admin) |
| 404 | No existe o no te pertenece |
| 405 | Método no permitido |
| 409 | Conflicto: duplicado, sin stock, carrito ya completado, etc. |
| 500 | Error interno del servidor |

Todos los errores tienen el formato `{"error": "mensaje"}`.

---

## Estructura del proyecto

```text
pet-store-backend/
├── app.py                  # create_app(): arma la aplicación Flask
├── config.py               # Configuración (lee el .env)
├── database.py             # Conexión de SQLAlchemy
├── models.py               # Modelos del ORM (tablas)
├── auth.py                 # Decoradores require_auth / require_admin
├── jwt_manager.py          # Creación y validación de tokens
├── cache_manager.py        # Redis: llaves, TTL e invalidación
├── errors.py               # Errores HTTP y sus handlers
├── validators.py           # Validación de datos de entrada
├── checkout_validators.py  # Validación de dirección y pago
├── managers/               # Lógica de negocio de cada módulo
├── routes/                 # Endpoints (un Blueprint por módulo)
├── tests/                  # Unit tests (pytest)
├── docs/                   # Documentación y diagrama ER
├── init_db.py              # Crea la base de datos y los datos iniciales
├── seed_data.py            # Catálogo inicial de la tienda
├── create_admin.py         # Crea un administrador
├── generate_keys.py        # Genera las llaves JWT
├── run_tests.py            # Corre los tests y genera el reporte
├── requirements.txt
└── .env.example
```
