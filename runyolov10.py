import cv2
import supervision as sv
from ultralytics import YOLOv10
import os
import math
import pyzbar.pyzbar as pyzbar
import mysql.connector
import random
from datetime import datetime
import time

# Carga el modelo previamente entrenado
model = YOLOv10('bestv1.pt')

# Inicializa los anotadores para las cajas de detección y las etiquetas
boundingBoxAnnotator = sv.RoundBoxAnnotator()
labelAnnotator = sv.LabelAnnotator()

# Define las clases de EPP requeridas
REQUIRED_EPP = {'Mask', 'Eye Wear', 'glove', 'helmet', 'vest', 'Shield', 'boots', 'Dust'}
AREAS = ['construccion', 'mantenimiento', 'ensamblaje', 'inspección']

# Inicializa las variables de estado de la detección
epp_detection_start_time = None
current_employee_id = None
epp_detections_in_period = set()
feedback_message = ""

# Abre la webcam
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print('No se pudo abrir la cámara')
    exit()


def connect_to_db():
    """Establece una conexión con la base de datos."""
    try:
        db = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="EPP",
            ssl_disabled=True
        )
        return db
    except mysql.connector.Error as err:
        print(f"Error al conectar a la base de datos: {err}")
        return None


def save_epp_detection(employee_id, missing_epp_list):
    """Guarda la detección de EPP faltante en la base de datos."""
    global feedback_message
    db = connect_to_db()
    if not db:
        return

    try:
        cursor = db.cursor()

        # Selecciona un área aleatoria
        random_area = random.choice(AREAS)

        # Obtiene la fecha actual en formato de MySQL
        current_date = datetime.now().strftime('%Y-%m-%d')

        # Convierte la lista de EPP faltante en una cadena
        epp_missing_str = ", ".join(missing_epp_list)
        if not epp_missing_str:
            epp_missing_str = "Ninguno"

        sql = "INSERT INTO epp (id, area, fecha, epp_faltante) VALUES (%s, %s, %s, %s)"
        val = (employee_id, random_area, current_date, epp_missing_str)
        cursor.execute(sql, val)
        db.commit()
        print(f"Registro creado para el empleado {employee_id}. EPP faltante: {epp_missing_str}")
        feedback_message = f"Detección registrada: ID {employee_id}, Falta: {epp_missing_str}"

    except mysql.connector.Error as err:
        print(f"Error al insertar en la base de datos: {err}")
        feedback_message = f"Error DB: {err}"
    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()
        if db:
            db.close()


while True:
    ret, frame = cap.read()
    if not ret:
        break

    # Realiza las detecciones usando el modelo
    results = model(frame)[0]
    detections = sv.Detections.from_ultralytics(results)

    # Anota las imágenes con las cajas y las etiquetas
    annotatedImage = boundingBoxAnnotator.annotate(scene=frame, detections=detections)
    annotatedImage = labelAnnotator.annotate(scene=annotatedImage, detections=detections)

    # --- Lógica de detección de QR y registro de EPP ---

    # 1. Lee los códigos QR
    decoded_qrs = pyzbar.decode(frame)
    qr_id = None
    if decoded_qrs:
        qr_data = decoded_qrs[0].data.decode('utf-8')
        qr_id = qr_data

        # Dibuja un polígono alrededor del QR detectado
        (x, y, w, h) = decoded_qrs[0].rect
        cv2.rectangle(annotatedImage, (x, y), (x + w, y + h), (0, 255, 0), 2)
        cv2.putText(annotatedImage, f'QR ID: {qr_id}', (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

    # 2. Revisa si hay una persona detectada
    person_detected = any(model.names[class_id] == 'person' for class_id in detections.class_id)

    # 3. Comienza o resetea el temporizador si se cumple la condición
    if person_detected and qr_id:
        if current_employee_id != qr_id:
            current_employee_id = qr_id
            epp_detection_start_time = time.time()
            epp_detections_in_period = set()
            feedback_message = f"ID {qr_id} detectado. Iniciando monitoreo de EPP..."

    # 4. Monitorea el EPP si el temporizador está activo
    if current_employee_id and epp_detection_start_time:
        elapsed_time = time.time() - epp_detection_start_time

        # Muestra el temporizador en la pantalla
        cv2.putText(annotatedImage, f'Monitoreando: {4 - elapsed_time:.1f}s', (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 1,
                    (255, 255, 0), 2)

        # Agrega las detecciones de EPP al set durante el periodo
        # CORRECCIÓN: Se itera sobre el array de class_id para evitar el error.
        for class_id in detections.class_id:
            class_name = model.names[class_id]
            if class_name in REQUIRED_EPP:
                epp_detections_in_period.add(class_name)

        # 5. Guarda la información en la base de datos si el temporizador ha finalizado
        if elapsed_time >= 4:
            missing_epp = REQUIRED_EPP - epp_detections_in_period
            save_epp_detection(current_employee_id, list(missing_epp))

            # Resetea las variables de estado para la siguiente detección
            current_employee_id = None
            epp_detection_start_time = None
            epp_detections_in_period = set()

    # Muestra los mensajes de retroalimentación
    cv2.putText(annotatedImage, feedback_message, (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    # Muestra la imagen anotada
    cv2.imshow('WebCam', annotatedImage)

    # Sale del loop si se presiona la tecla ESC
    if cv2.waitKey(1) & 0xFF == ord('q'):
        print('Cerrando...')
        break

# Libera la cámara y cierra las ventanas de OpenCV
cap.release()
cv2.destroyAllWindows()
