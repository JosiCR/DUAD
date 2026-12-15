# Documentación técnica - Pet Store Backend 🐾

Este documento explica el diseño de la base de datos y las decisiones técnicas del backend: permisos, caché, TTL, ventas, devoluciones y pruebas.

---

## 1. Diagrama Entidad-Relación

![Diagrama Entidad-Relación](er-diagram.png)

El código fuente del diagrama está en [`er-diagram.mmd`](er-diagram.mmd), en formato Mermaid. GitHub también lo muestra aquí:

```mermaid
erDiagram
    ROLES ||--o{ USERS : "has"
    USERS ||--o{ CARTS : "owns"
    USERS ||--o{ INVOICES : "buys"
    CATEGORIES ||--o{ PRODUCTS : "groups"
    CARTS ||--o{ CART_ITEMS : "contains"
    PRODUCTS ||--o{ CART_ITEMS : "is added to"
    CARTS |o--o| INVOICES : "becomes"
    INVOICES ||--|{ INVOICE_ITEMS : "lists"
    PRODUCTS |o--o{ INVOICE_ITEMS : "is sold as"
    INVOICES ||--|| BILLING_ADDRESSES : "is billed to"
    INVOICES ||--|| PAYMENTS : "is paid with"
    INVOICES ||--o{ RETURNS : "has"
    USERS |o--o{ RETURNS : "processes"
    RETURNS ||--|{ RETURN_ITEMS : "contains"
    INVOICE_ITEMS ||--o{ RETURN_ITEMS : "is returned in"
```

### Tablas

| Tabla | Para qué sirve |
|---|---|
| `roles` | Catálogo de roles: `admin` y `client`. |
| `users` | Usuarios. La contraseña se guarda como hash, nunca en texto plano. |
| `categories` | Categorías de productos (Alimentos, Juguetes, etc.). |
| `products` | Productos con precio, stock, imagen y categoría. |
| `carts` | Carritos de compra. Estado `open` (se puede modificar) o `completed` (ya se compró). |
| `cart_items` | Tabla cruz entre carritos y productos, con la cantidad. |
| `invoices` | Facturas. Tienen un número único (`INV-000001`), total y estado. |
| `invoice_items` | Productos vendidos en cada factura, con nombre y precio del momento de la compra. |
| `billing_addresses` | Dirección de facturación de cada factura (relación 1 a 1). |
| `payments` | Datos de pago de cada factura (relación 1 a 1). |
| `returns` | Devoluciones hechas sobre una factura. |
| `return_items` | Tabla cruz entre devoluciones y productos de la factura, con la cantidad devuelta. |

---

## 2. Normalización

La base de datos está en **tercera forma normal (3FN)**:

- **1FN:** cada columna guarda un solo valor. Los productos de una compra no van en una lista dentro de la factura, sino en filas de `invoice_items`. Lo mismo pasa con `cart_items` y `return_items`.
- **2FN:** las tablas cruz (`cart_items`, `return_items`) usan una llave primaria propia (`id`), y sus demás columnas (por ejemplo `quantity`) dependen de la combinación completa. `cart_items` tiene además una restricción única `(cart_id, product_id)` para que un producto no se repita en el mismo carrito.
- **3FN:** no hay datos que dependan de otra columna que no sea la llave:
  - La categoría no se guarda como texto repetido en cada producto (`"Alimentos"`). Se separó en la tabla `categories`, y el producto solo guarda `category_id`. Así, renombrar una categoría se hace en un solo lugar.
  - El rol se separó en la tabla `roles` por la misma razón.
  - La dirección de facturación y el pago se separaron de `invoices` en sus propias tablas, porque son grupos de datos con significado propio.

### Desnormalización intencional (historial de ventas)

`invoice_items` guarda `product_name` y `unit_price` aunque esos datos también estén en `products`. **Es a propósito:** una factura es un documento histórico. Si mañana el producto sube de precio, cambia de nombre o se elimina, la factura tiene que seguir mostrando lo que realmente se cobró. Por eso:

- `invoice_items.product_id` usa `ON DELETE SET NULL`: si se borra el producto, la factura conserva su nombre y precio.
- `cart_items.product_id` usa `ON DELETE CASCADE`: si se borra el producto, simplemente desaparece de los carritos abiertos.

### Restricciones de integridad

- `price > 0` y `stock >= 0` en `products`.
- `quantity > 0` en `cart_items`, `invoice_items` y `return_items`.
- `0 <= returned_quantity <= quantity` en `invoice_items`, para que nunca se devuelva más de lo que se compró.
- Emails, nombres de rol, nombres de categoría y números de factura son únicos.

---

## 3. Uso del ORM

Todo el acceso a datos se hace con **SQLAlchemy ORM** (modelos en `models.py` y lógica en `managers/`). No hay scripts SQL ni cambios hechos con pgAdmin:

- Las tablas se crean con `Base.metadata.create_all()` desde `init_db.py`.
- Los datos iniciales (roles, categorías y los 10 productos de la tienda) se insertan con objetos del ORM.

**Única excepción:** crear la base de datos vacía (`CREATE DATABASE pet_store`). Un ORM trabaja *dentro* de una base de datos, así que no puede crearla. `init_db.py` hace solo ese paso con la conexión de SQLAlchemy. Todo lo demás pasa por los modelos.

---

## 4. Autenticación y permisos

- **JWT firmado con RS256** (llave privada para firmar y pública para verificar), igual que en el ejercicio de autorización.
- Hay dos tokens: `access_token` (15 minutos), para usar la API, y `refresh_token` (7 días), solo para pedir tokens nuevos en `/auth/refresh`. Cada token tiene un campo `type`, así que no se puede usar uno en lugar del otro.
- El decorador `require_auth()` **vuelve a leer el usuario de la base de datos en cada request**. Así, si un admin cambia el rol de alguien o borra su cuenta, el cambio aplica de inmediato, sin esperar a que venza el token.
- Si un usuario fue eliminado, sus tokens dejan de servir: tanto el `access_token` como el `refresh_token` reciben **401** `"The user of this token no longer exists"`, porque el problema es de autenticación (el token ya no identifica a nadie), no un recurso que se esté buscando.
- Un admin **no puede eliminarse a sí mismo ni cambiarse su propio rol** (409). Así el sistema nunca se queda sin administradores: para quitarle el rol a un admin, otro admin tiene que hacerlo. Un admin sí puede editar su propio nombre, email o contraseña.
- El registro público (`/auth/register`) **siempre crea clientes**. Si alguien manda `"role": "admin"`, recibe 400. Solo un admin puede crear otros admins con `POST /users`.

### Matriz de permisos

| Acción | Cliente | Admin |
|---|---|---|
| Consultar productos y categorías | ✅ | ✅ |
| Crear, editar o eliminar productos y categorías | ❌ 403 | ✅ |
| Ver usuarios | Solo su perfil | ✅ Todos |
| Crear, editar o eliminar usuarios | ❌ 403 | ✅ |
| Carritos: crear, agregar productos, comprar | ✅ Solo los suyos | ✅ Solo los suyos |
| Ver carritos | Solo los suyos | Todos (`?all=true`) |
| Ver facturas | Solo las suyas | ✅ Todas |
| Editar o anular facturas | ❌ 403 | ✅ |
| Registrar devoluciones | ❌ 403 | ✅ |

Como pide el enunciado, todo lo que **crea, modifica o elimina** productos, usuarios o facturas es solo para admin. Una devolución modifica la factura, por eso también es solo para admin. Los clientes administran sus propias compras: carritos y checkout.

Cuando un cliente pide un carrito o una factura de otra persona, recibe **404** en lugar de 403. Así no puede averiguar qué IDs o números de factura existen.

---

## 5. Módulo de ventas

### Carritos

- Un usuario puede tener **varios carritos abiertos**. `GET /carts?status=open` lista los que no se finalizaron, para poder volver a cualquiera de ellos.
- Al agregar productos se valida el stock disponible. Si el producto ya estaba en el carrito, se suma la cantidad.
- Un carrito `completed` ya no se puede modificar ni borrar (409).

### Checkout (carrito → venta)

`POST /carts/<id>/checkout` hace todo en **una sola transacción**: si algo falla, no se guarda nada.

1. Bloquea las filas de los productos con `SELECT ... FOR UPDATE`, en orden de ID para evitar *deadlocks*. Así, dos clientes que compran al mismo tiempo no pueden vender el mismo stock.
2. Vuelve a validar el stock, porque pudo cambiar desde que se agregó al carrito.
3. Crea la factura, sus productos, la dirección de facturación y el pago.
4. Reduce el stock de cada producto.
5. Marca el carrito como `completed`.

**Datos de pago:** se aceptan tarjeta (`card`) y SINPE Móvil (`sinpe`). La tarjeta se valida con el algoritmo de Luhn, con la fecha de vencimiento y con el CVV, pero **solo se guardan los últimos 4 dígitos**. El número completo y el CVV nunca se almacenan, por seguridad.

### Facturas y devoluciones

- `GET /invoices/<número>` devuelve todos los datos de la compra a partir del número de factura.
- `POST /invoices/<número>/returns` registra una devolución parcial o total: **restaura el stock**, aumenta `returned_quantity`, calcula el reembolso y cambia el estado de la factura (`paid` → `partially_returned` → `returned`).
- `DELETE /invoices/<número>` **anula** la factura y devuelve al inventario las unidades que no se habían devuelto antes.
- No existe `POST /invoices`: las facturas solo se crean con el checkout, que es el único flujo que garantiza que el stock y el pago queden consistentes. Por la misma razón, los pagos, las direcciones de facturación y las devoluciones no tienen CRUD propio: siempre se manejan a través de su factura.

---

## 6. Caché con Redis

### Qué se cachea y por qué

| Endpoint | Llave en Redis | TTL | Por qué |
|---|---|---|---|
| `GET /products` (con o sin filtros) | `products:all` | 10 min | Es lo más consultado (el catálogo) y cambia poco. |
| `GET /products/<id>` | `product:<id>` | 10 min | Página de detalle, muy consultada. |
| `GET /categories` | `categories:all` | 1 hora | Casi nunca cambia. |
| `GET /categories/<id>` | `category:<id>` | 1 hora | Igual que la anterior. |
| `GET /invoices` (cliente) | `invoices:user:<id>` | 30 min | Historial de compras, que solo cambia con compras o devoluciones. |
| `GET /invoices` (admin) | `invoices:all` | 30 min | Historial de ventas del panel de administración. |
| `GET /invoices/<número>` | `invoice:<número>` | 30 min | Una factura casi nunca cambia después de creada. |

**Decisión sobre los filtros:** `GET /products?category_id=1&search=perro` no crea una llave distinta por cada combinación de filtros. Se cachea la lista completa una sola vez y se filtra en memoria. Con un catálogo de este tamaño es más rápido y evita tener que invalidar decenas de llaves.

### Qué NO se cachea y por qué

- **Carritos:** cambian en casi cada request (agregar, quitar, cambiar cantidad). El caché se invalidaría todo el tiempo y no ahorraría consultas.
- **Usuarios y autenticación:** el admin los consulta poco, y la validación del token tiene que leer el rol actualizado de la base de datos por seguridad.
- **Checkout y devoluciones:** son escrituras, no lecturas.

### Invalidación

El caché se invalida **solo para lo que cambió**, nunca se borra todo:

| Evento | Llaves que se borran |
|---|---|
| Crear producto | `products:all` |
| Editar o eliminar el producto X | `product:X` y `products:all`. Los demás productos siguen en caché. |
| Eliminar un producto que ya se vendió | Además, las facturas que lo contienen y sus listas |
| Checkout | `product:X` de cada producto vendido (cambió su stock), `products:all`, `invoices:all` e `invoices:user:<comprador>` |
| Devolución o anulación de factura | `invoice:<número>`, las listas de facturas y los productos cuyo stock se restauró |
| Editar la dirección de una factura | `invoice:<número>` y las listas de facturas |
| Crear categoría | `categories:all` |
| Renombrar la categoría X | `category:X`, `categories:all`, `products:all` y los productos de esa categoría (muestran el nombre de la categoría) |
| Renombrar un usuario | Sus facturas en caché (muestran el nombre y email del comprador) |

### ¿Por qué usar TTL si ya hay invalidación?

La invalidación es la forma principal de mantener el caché correcto. El TTL es una **red de seguridad**: si alguna vez falla un borrado (por ejemplo, Redis se desconecta justo en ese momento) o alguien cambia datos fuera de la API, el dato viejo desaparece solo al vencer. Además, evita que Redis se llene con datos que ya nadie consulta.

- **Productos (10 min):** el stock es el dato más sensible. Si quedara desactualizado, el cliente vería unidades que ya no existen. Por eso tiene el TTL más corto. De todas formas, el checkout siempre valida el stock real en la base de datos.
- **Categorías (1 hora):** casi nunca cambian.
- **Facturas (30 min):** solo cambian con devoluciones o ediciones del admin, y esas acciones ya las invalidan.

### Tolerancia a fallos

Si Redis no está disponible, `CacheManager` registra un *warning* y la API **sigue funcionando** leyendo de PostgreSQL. El caché es una optimización, no un requisito para atender clientes. Esto está probado en `test_api_keeps_working_when_redis_is_down`.

Por seguridad, la verificación de dueño de una factura (cliente solo ve las suyas) se hace **también sobre los datos que vienen del caché**.

---

## 7. Manejo de errores

Todas las respuestas de error son JSON con el formato `{"error": "mensaje"}`:

| Código | Cuándo se usa |
|---|---|
| 400 Bad Request | Body inválido, campos faltantes o desconocidos, tipos incorrectos, carrito vacío, tarjeta inválida |
| 401 Unauthorized | Sin token, token inválido o vencido, credenciales incorrectas |
| 403 Forbidden | El usuario está autenticado pero su rol no le permite la acción |
| 404 Not Found | El recurso no existe o no le pertenece al cliente |
| 405 Method Not Allowed | Método HTTP no soportado en esa ruta |
| 409 Conflict | Email o categoría duplicada, stock insuficiente, carrito ya completado, borrar algo que tiene dependencias, devolver más de lo comprado |
| 500 Internal Server Error | Error inesperado o de base de datos. El detalle queda en el log y nunca se muestra al cliente. |

---

## 8. Unit testing

- **Herramienta:** `pytest`.
- **Cómo corren:** cada test crea la app real con `create_app()`, usando una **base de datos SQLite en memoria** (se crea de cero en cada test) y el **`CacheManager` real** con un cliente Redis falso en memoria. Así los tests no necesitan PostgreSQL ni Redis instalados, son rápidos y no dependen del orden en que corren.
- **Qué cubren:** 154 tests sobre todos los endpoints, con casos de éxito y de error. Además del código HTTP, cada test **verifica el mensaje exacto** que recibe el cliente.

| Archivo | Qué prueba |
|---|---|
| `test_auth.py` | Registro, login, refresh, `/auth/me`, tokens inválidos o de usuarios borrados, intento de registrarse como admin |
| `test_users.py` | CRUD de usuarios, permisos, cambio de rol inmediato, no poder borrarse ni cambiarse el rol a sí mismo, usuarios con facturas |
| `test_categories.py` | CRUD, duplicados, borrar categorías con productos |
| `test_products.py` | CRUD, filtros, validaciones (precio, decimales, stock, categoría), historial al borrar productos vendidos |
| `test_carts.py` | Carritos múltiples, stock, cantidades, carritos de otros usuarios, carritos completados, cantidad de consultas SQL (sin N+1) |
| `test_sales.py` | Checkout (tarjeta, SINPE, validaciones de pago y dirección, stock que cambió a mitad de compra), facturas y devoluciones |
| `test_cache.py` | Hits, TTLs, invalidación selectiva, la API funcionando con Redis caído, datos corruptos en caché |
| `test_general.py` | 404 y 405 en JSON, validación de Luhn y fecha de vencimiento |

Para comprobar que los tests sí detectan errores reales, se probó romper a propósito la reducción de stock en el checkout, y fallaron 5 tests. No son tests que "pasan siempre".

**Script de reporte:** `python run_tests.py` corre todos los tests y genera `test-reports/test_report.md` con el resultado por archivo y el detalle de los que fallen.

---

## 9. Otras decisiones

- **App factory (`create_app`)** y **Blueprints** (un archivo de rutas por módulo): permiten crear la app con otra configuración en los tests y mantienen el código ordenado.
- **Capas:** `routes/` valida la entrada HTTP, `managers/` tiene la lógica de negocio y el ORM, y `models.py` define las tablas.
- **Consultas sin N+1:** los carritos, facturas y listas de productos se cargan con `selectinload`, que trae los productos relacionados en una sola consulta extra en lugar de una consulta por producto. Un carrito con 6 productos hace las mismas consultas que uno con 1, y eso está verificado en `test_carts.py`. En el checkout, la consulta que bloquea los productos (`FOR UPDATE`) usa `populate_existing` para volver a leer el stock real aunque los productos ya se hubieran cargado con el carrito.
- **Precios:** se guardan como `Numeric(10, 2)` y se calculan con `Decimal`, que no tiene errores de redondeo. En el JSON se envían como número.
- **Secretos:** la URL de la base de datos, las credenciales de Redis y las llaves JWT están en `.env` y `keys/`, que están en `.gitignore`. El repositorio solo incluye `.env.example` con valores `PLACEHOLDER`.
