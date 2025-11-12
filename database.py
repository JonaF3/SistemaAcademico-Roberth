import sqlite3
from datetime import datetime

DATABASE = 'academico.db'

def get_db_connection():
    """Establece conexión con la base de datos"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Inicializa la base de datos con las tablas necesarias"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Tabla estudiantes (SIN codigo_estudiante)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS estudiantes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cedula TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            apellido TEXT NOT NULL,
            curso TEXT NOT NULL,
            email TEXT NOT NULL,
            telefono TEXT,
            direccion TEXT,
            estado_matricula TEXT DEFAULT 'no_matriculado',
            fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Tabla proformas (sin codigo_estudiante)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS proformas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_proforma TEXT UNIQUE NOT NULL,
            id_estudiante INTEGER NOT NULL,
            cedula_estudiante TEXT NOT NULL,
            curso TEXT NOT NULL,
            monto REAL NOT NULL,
            fecha_generacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            estado TEXT DEFAULT 'pendiente',
            FOREIGN KEY (id_estudiante) REFERENCES estudiantes(id)
        )
    ''')
    
    # Tabla asignaturas (nuevas asignaturas por curso)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS asignaturas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            curso TEXT NOT NULL,
            creditos INTEGER,
            descripcion TEXT
        )
    ''')
    
    # Tabla relacional: asignaturas en proforma
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS proforma_asignaturas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_proforma INTEGER NOT NULL,
            id_asignatura INTEGER NOT NULL,
            nombre_asignatura TEXT NOT NULL,
            FOREIGN KEY (id_proforma) REFERENCES proformas(id),
            FOREIGN KEY (id_asignatura) REFERENCES asignaturas(id)
        )
    ''')
    
    conn.commit()
    
    # Insertar asignaturas por defecto
    insertar_asignaturas_default(conn)
    
    conn.close()
    print("✅ Base de datos inicializada correctamente")

def insertar_asignaturas_default(conn):
    """Inserta NUEVAS asignaturas por curso"""
    cursor = conn.cursor()
    
    # Verificar si ya existen
    cursor.execute('SELECT COUNT(*) as total FROM asignaturas')
    if cursor.fetchone()['total'] > 0:
        return
    
    asignaturas = [
        # PRIMER CURSO - Bachillerato General
        ('Lengua y Literatura', 'Primer Curso', 5, 'Comunicación oral y escrita, análisis de textos'),
        ('Matemática Básica', 'Primer Curso', 5, 'Álgebra, geometría plana y espacial'),
        ('Ciencias Naturales', 'Primer Curso', 4, 'Biología celular y ecología'),
        ('Estudios Sociales', 'Primer Curso', 4, 'Historia del Ecuador y ciudadanía'),
        ('Inglés A1', 'Primer Curso', 3, 'Inglés nivel básico'),
        ('Educación Cultural y Artística', 'Primer Curso', 2, 'Arte, música y cultura'),
        ('Educación Física', 'Primer Curso', 2, 'Desarrollo físico y deportes'),
        
        # SEGUNDO CURSO - Profundización
        ('Literatura Hispanoamericana', 'Segundo Curso', 5, 'Análisis literario de obras representativas'),
        ('Trigonometría y Geometría Analítica', 'Segundo Curso', 5, 'Funciones trigonométricas y geometría'),
        ('Física General', 'Segundo Curso', 4, 'Mecánica, cinemática y dinámica'),
        ('Química Inorgánica', 'Segundo Curso', 4, 'Tabla periódica, enlaces químicos'),
        ('Historia Universal', 'Segundo Curso', 3, 'Grandes acontecimientos mundiales'),
        ('Inglés A2', 'Segundo Curso', 3, 'Inglés nivel elemental'),
        ('Informática Aplicada', 'Segundo Curso', 3, 'Ofimática y herramientas digitales'),
        
        # TERCER CURSO - Bachillerato Técnico
        ('Cálculo Diferencial', 'Tercer Curso', 6, 'Límites, derivadas y aplicaciones'),
        ('Programación en Python', 'Tercer Curso', 5, 'Fundamentos de programación orientada a objetos'),
        ('Electrónica Digital', 'Tercer Curso', 4, 'Circuitos lógicos y sistemas digitales'),
        ('Física Aplicada', 'Tercer Curso', 4, 'Electricidad, magnetismo y óptica'),
        ('Emprendimiento y Gestión', 'Tercer Curso', 3, 'Planes de negocio y gestión empresarial'),
        ('Inglés B1', 'Tercer Curso', 3, 'Inglés nivel intermedio'),
        ('Investigación Científica', 'Tercer Curso', 3, 'Metodología de la investigación'),
    ]
    
    cursor.executemany('''
        INSERT INTO asignaturas (nombre, curso, creditos, descripcion)
        VALUES (?, ?, ?, ?)
    ''', asignaturas)
    
    conn.commit()
    print("✅ Asignaturas actualizadas insertadas")

def generar_numero_proforma():
    """Genera número único: PROF-YYYYMMDD-XXXX"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    fecha_actual = datetime.now().strftime('%Y%m%d')
    
    cursor.execute('''
        SELECT COUNT(*) as total FROM proformas 
        WHERE numero_proforma LIKE ?
    ''', (f'PROF-{fecha_actual}-%',))
    
    total = cursor.fetchone()['total']
    numero_secuencial = str(total + 1).zfill(4)
    
    conn.close()
    
    return f'PROF-{fecha_actual}-{numero_secuencial}'

def obtener_precio_curso(curso):
    """Retorna precio según curso"""
    precios = {
        'Primer Curso': 50.00,
        'Segundo Curso': 149.00,
        'Tercer Curso': 200.00
    }
    return precios.get(curso, 0.00)

if __name__ == '__main__':
    init_db()