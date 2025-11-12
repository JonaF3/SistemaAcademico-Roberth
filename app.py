from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_cors import CORS
import requests
from database import get_db_connection, init_db, generar_numero_proforma, obtener_precio_curso
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'sistema_academico_renovado_2025'
CORS(app, resources={
    r"/api/*": {
        "origins": "*",
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type"]
    }
})

# URL Sistema Contable
SISTEMA_CONTABLE_URL = 'http://192.168.0.14:5001'

# Inicializar BD
init_db()

# ========== RUTAS WEB ==========

@app.route('/')
def index():
    """Página principal con estadísticas"""
    conn = get_db_connection()
    estudiantes = conn.execute('SELECT * FROM estudiantes ORDER BY fecha_registro DESC').fetchall()
    proformas = conn.execute('''
        SELECT p.*, e.nombre, e.apellido, e.cedula
        FROM proformas p 
        JOIN estudiantes e ON p.id_estudiante = e.id 
        ORDER BY p.fecha_generacion DESC
    ''').fetchall()
    conn.close()
    
    return render_template('index.html', estudiantes=estudiantes, proformas=proformas)

@app.route('/registro')
def registro():
    """Formulario registro estudiante"""
    return render_template('registro.html')

@app.route('/estudiantes', methods=['POST'])
def crear_estudiante():
    """Registrar estudiante (SIN codigo_estudiante)"""
    try:
        cedula = request.form['cedula']
        nombre = request.form['nombre']
        apellido = request.form['apellido']
        curso = request.form['curso']
        email = request.form['email']
        telefono = request.form.get('telefono', '')
        direccion = request.form.get('direccion', '')
        
        conn = get_db_connection()
        
        # Verificar si cédula existe
        existe = conn.execute('SELECT id FROM estudiantes WHERE cedula = ?', (cedula,)).fetchone()
        
        if existe:
            flash('❌ La cédula ya está registrada en el sistema', 'error')
            conn.close()
            return redirect(url_for('registro'))
        
        # Insertar estudiante
        conn.execute('''
            INSERT INTO estudiantes (cedula, nombre, apellido, curso, email, telefono, direccion)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (cedula, nombre, apellido, curso, email, telefono, direccion))
        
        conn.commit()
        conn.close()
        
        flash(f'✅ Estudiante {nombre} {apellido} registrado exitosamente', 'success')
        return redirect(url_for('index'))
        
    except Exception as e:
        flash(f'❌ Error: {str(e)}', 'error')
        return redirect(url_for('registro'))

@app.route('/generar-proforma')
def formulario_proforma():
    """Formulario generación proforma"""
    conn = get_db_connection()
    
    estudiantes = conn.execute('''
        SELECT e.* FROM estudiantes e
        WHERE e.estado_matricula = 'no_matriculado'
        AND NOT EXISTS (
            SELECT 1 FROM proformas p 
            WHERE p.id_estudiante = e.id 
            AND p.estado = 'pendiente'
        )
        ORDER BY e.fecha_registro DESC
    ''').fetchall()
    
    conn.close()
    
    return render_template('generar_proforma.html', estudiantes=estudiantes)

@app.route('/obtener-asignaturas/<curso>')
def obtener_asignaturas(curso):
    """API: obtener asignaturas por curso"""
    conn = get_db_connection()
    asignaturas = conn.execute(
        'SELECT * FROM asignaturas WHERE curso = ?',
        (curso,)
    ).fetchall()
    conn.close()
    
    return jsonify([dict(row) for row in asignaturas])

@app.route('/proformas', methods=['POST'])
def crear_proforma():
    """Generar proforma con asignaturas"""
    try:
        id_estudiante = request.form['id_estudiante']
        asignaturas_ids = request.form.getlist('asignaturas[]')
        
        if not asignaturas_ids:
            flash('❌ Selecciona al menos una asignatura', 'error')
            return redirect(url_for('formulario_proforma'))
        
        conn = get_db_connection()
        
        estudiante = conn.execute('SELECT * FROM estudiantes WHERE id = ?', (id_estudiante,)).fetchone()
        
        if not estudiante:
            flash('❌ Estudiante no encontrado', 'error')
            conn.close()
            return redirect(url_for('formulario_proforma'))
        
        monto = obtener_precio_curso(estudiante['curso'])
        numero_proforma = generar_numero_proforma()
        
        # Insertar proforma
        cursor = conn.execute('''
            INSERT INTO proformas (numero_proforma, id_estudiante, cedula_estudiante, curso, monto)
            VALUES (?, ?, ?, ?, ?)
        ''', (numero_proforma, id_estudiante, estudiante['cedula'], estudiante['curso'], monto))
        
        id_proforma = cursor.lastrowid
        
        # Insertar asignaturas
        for asignatura_id in asignaturas_ids:
            asignatura = conn.execute('SELECT * FROM asignaturas WHERE id = ?', (asignatura_id,)).fetchone()
            
            conn.execute('''
                INSERT INTO proforma_asignaturas (id_proforma, id_asignatura, nombre_asignatura)
                VALUES (?, ?, ?)
            ''', (id_proforma, asignatura['id'], asignatura['nombre']))
        
        conn.commit()
        conn.close()
        
        # Comunicación con sistema contable
        print("🔄 Notificando al sistema contable...")
        
        try:
            response = requests.post(
                f'{SISTEMA_CONTABLE_URL}/api/pagos/registrar-proforma',
                json={
                    'numero_proforma': numero_proforma,
                    'cedula_estudiante': estudiante['cedula'],
                    'nombre_completo': f"{estudiante['nombre']} {estudiante['apellido']}",
                    'curso': estudiante['curso'],
                    'monto': monto
                },
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 200:
                flash(f'✅ Proforma {numero_proforma} generada y notificada a contabilidad', 'success')
            else:
                flash(f'✅ Proforma {numero_proforma} generada (problema al notificar contabilidad)', 'warning')
                
        except requests.exceptions.ConnectionError:
            flash(f'⚠️ Proforma {numero_proforma} generada (sistema contable no disponible)', 'warning')
        except Exception as e:
            flash(f'⚠️ Proforma {numero_proforma} generada (error: {str(e)})', 'warning')
        
        return redirect(url_for('ver_proforma', numero_proforma=numero_proforma))
        
    except Exception as e:
        flash(f'❌ Error: {str(e)}', 'error')
        return redirect(url_for('formulario_proforma'))

@app.route('/proforma/<numero_proforma>')
def ver_proforma(numero_proforma):
    """Ver detalles proforma"""
    conn = get_db_connection()
    
    proforma = conn.execute('''
        SELECT p.*, e.nombre, e.apellido, e.cedula, e.curso, e.email, e.telefono
        FROM proformas p
        JOIN estudiantes e ON p.id_estudiante = e.id
        WHERE p.numero_proforma = ?
    ''', (numero_proforma,)).fetchone()
    
    if not proforma:
        flash('❌ Proforma no encontrada', 'error')
        conn.close()
        return redirect(url_for('index'))
    
    asignaturas = conn.execute('''
        SELECT pa.nombre_asignatura, a.descripcion, a.creditos
        FROM proforma_asignaturas pa
        LEFT JOIN asignaturas a ON pa.id_asignatura = a.id
        WHERE pa.id_proforma = ?
    ''', (proforma['id'],)).fetchall()
    
    conn.close()
    
    return render_template('ver_proforma.html', proforma=proforma, asignaturas=asignaturas)

@app.route('/buscar-proforma')
def buscar_proforma():
    """Página de búsqueda de proformas"""
    return render_template('buscar_proforma.html')

@app.route('/api/buscar-proforma/<numero>')
def api_buscar_proforma(numero):
    """API: Buscar proforma por número"""
    try:
        conn = get_db_connection()
        
        proforma = conn.execute('''
            SELECT p.*, e.nombre, e.apellido, e.cedula
            FROM proformas p
            JOIN estudiantes e ON p.id_estudiante = e.id
            WHERE p.numero_proforma LIKE ?
        ''', (f'%{numero}%',)).fetchone()
        
        conn.close()
        
        if proforma:
            return jsonify({
                'success': True,
                'proforma': dict(proforma)
            })
        else:
            return jsonify({
                'success': False,
                'mensaje': 'No se encontró ninguna proforma con ese número'
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'mensaje': f'Error: {str(e)}'
        }), 500

# ========== API PARA SISTEMA CONTABLE ==========

@app.route('/api/estudiantes/<int:id>/matricular', methods=['PUT'])
def matricular_estudiante(id):
    """Endpoint para actualizar estado cuando se registra pago"""
    try:
        data = request.get_json()
        numero_proforma = data.get('numero_proforma')
        numero_comprobante = data.get('numero_comprobante')
        
        if not numero_proforma or not numero_comprobante:
            return jsonify({'error': 'Faltan datos requeridos'}), 400
        
        conn = get_db_connection()
        
        proforma = conn.execute(
            'SELECT * FROM proformas WHERE id_estudiante = ? AND numero_proforma = ? AND estado = "pendiente"',
            (id, numero_proforma)
        ).fetchone()
        
        if not proforma:
            conn.close()
            return jsonify({'error': 'Proforma no encontrada o ya procesada'}), 404
        
        conn.execute('UPDATE estudiantes SET estado_matricula = "matriculado" WHERE id = ?', (id,))
        conn.execute('UPDATE proformas SET estado = "pagado" WHERE id = ?', (proforma['id'],))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'mensaje': 'Estudiante matriculado exitosamente',
            'id_estudiante': id,
            'numero_proforma': numero_proforma,
            'numero_comprobante': numero_comprobante
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/proformas/<numero_proforma>', methods=['GET'])
def consultar_proforma(numero_proforma):
    """Consultar proforma"""
    try:
        conn = get_db_connection()
        proforma = conn.execute('''
            SELECT p.*, e.nombre, e.apellido, e.cedula, e.curso 
            FROM proformas p
            JOIN estudiantes e ON p.id_estudiante = e.id
            WHERE p.numero_proforma = ?
        ''', (numero_proforma,)).fetchone()
        conn.close()
        
        if not proforma:
            return jsonify({'error': 'Proforma no encontrada'}), 404
        
        return jsonify(dict(proforma)), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)