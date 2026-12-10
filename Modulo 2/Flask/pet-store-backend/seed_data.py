"""Initial catalog of the pet store (categories and products)."""

CATEGORIES = [
    "Alimentos",
    "Juguetes",
    "Camas",
    "Accesorios",
    "Hábitats",
    "Higiene",
]

PRODUCTS = [
    {
        "name": "Alimento Premium para Perro",
        "category": "Alimentos",
        "price": 24900,
        "stock": 30,
        "image_url": "../assets/images/dog-food.png",
        "description": (
            "Alimento premium para perros adultos, elaborado con ingredientes "
            "de alta calidad que proporcionan una nutrición completa, "
            "fortalecen el sistema inmunológico y favorecen un pelaje sano y "
            "brillante."
        ),
    },
    {
        "name": "Alimento Premium para Gato",
        "category": "Alimentos",
        "price": 21900,
        "stock": 25,
        "image_url": "../assets/images/cat-food.png",
        "description": (
            "Alimento premium formulado para gatos adultos, rico en proteínas y "
            "nutrientes esenciales que contribuyen a una digestión saludable, "
            "un pelaje brillante y un sistema inmunológico fuerte."
        ),
    },
    {
        "name": "Pelota de Goma para Perro",
        "category": "Juguetes",
        "price": 5500,
        "stock": 50,
        "image_url": "../assets/images/dog-ball.png",
        "description": (
            "Pelota de goma resistente diseñada para juegos interactivos con tu "
            "perro. Ayuda a estimular la actividad física, fortalecer la "
            "mandíbula y proporcionar horas de entretenimiento."
        ),
    },
    {
        "name": "Rascador para Gato",
        "category": "Juguetes",
        "price": 28900,
        "stock": 15,
        "image_url": "../assets/images/scratching-post.png",
        "description": (
            "Rascador fabricado con materiales resistentes que permite a los "
            "gatos afilar sus uñas de forma segura, proteger los muebles y "
            "mantenerse activos mientras juegan."
        ),
    },
    {
        "name": "Cama Ortopédica para Perro",
        "category": "Camas",
        "price": 45900,
        "stock": 10,
        "image_url": "../assets/images/orthopedic-bed.png",
        "description": (
            "Cama ortopédica elaborada con espuma de alta densidad que brinda "
            "un excelente soporte para las articulaciones, proporcionando mayor "
            "comodidad y descanso a perros de todas las edades."
        ),
    },
    {
        "name": "Correa Ajustable para Perro",
        "category": "Accesorios",
        "price": 9900,
        "stock": 40,
        "image_url": "../assets/images/dog-leash.png",
        "description": (
            "Correa ajustable y resistente, ideal para paseos diarios. Su "
            "diseño ergonómico ofrece comodidad, seguridad y un mejor control "
            "durante cada recorrido."
        ),
    },
    {
        "name": "Jaula para Aves",
        "category": "Hábitats",
        "price": 49900,
        "stock": 8,
        "image_url": "../assets/images/bird-cage.png",
        "description": (
            "Jaula espaciosa fabricada con materiales de alta calidad que "
            "ofrece un ambiente seguro y cómodo para aves pequeñas y medianas, "
            "facilitando su movilidad y bienestar."
        ),
    },
    {
        "name": "Acuario de Vidrio 40L",
        "category": "Hábitats",
        "price": 69900,
        "stock": 5,
        "image_url": "../assets/images/aquarium.png",
        "description": (
            "Acuario de vidrio con capacidad de 40 litros, ideal para crear un "
            "entorno limpio y atractivo para peces de agua dulce. Su diseño "
            "moderno facilita la decoración y el mantenimiento."
        ),
    },
    {
        "name": "Rueda para Hámster",
        "category": "Accesorios",
        "price": 7900,
        "stock": 20,
        "image_url": "../assets/images/hamster-wheel.png",
        "description": (
            "Rueda de ejercicio silenciosa que promueve la actividad física "
            "diaria de los hámsteres, ayudando a mantenerlos saludables, "
            "activos y entretenidos."
        ),
    },
    {
        "name": "Champú para Mascotas",
        "category": "Higiene",
        "price": 8500,
        "stock": 35,
        "image_url": "../assets/images/pet-shampoo.png",
        "description": (
            "Champú de fórmula suave especialmente desarrollado para perros y "
            "gatos. Limpia profundamente, elimina malos olores y deja el pelaje "
            "limpio, brillante y con un agradable aroma."
        ),
    },
]
