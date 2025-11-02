import sys
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import glob
from datetime import datetime


def find_latest_pdf():
    """
    Encuentra el archivo PDF más reciente en la carpeta de Documentos
    """
    documents_path = os.path.join(os.path.expanduser("~"), "Documents")
    pdf_files = glob.glob(os.path.join(documents_path, "Reporte_EPP_*.pdf"))

    if not pdf_files:
        return None

    # Ordenar por fecha de modificación (más reciente primero)
    pdf_files.sort(key=os.path.getmtime, reverse=True)
    return pdf_files[0]


def send_email(recipient_email, attachment_path=None):
    """
    Envía un correo electrónico con el reporte PDF adjunto.
    """
    sender_email = "eliansolis603@gmail.com"
    password = "wmxi rzua hpfr bqcm"

    # Si no se proporciona ruta, buscar el PDF más reciente
    if not attachment_path:
        attachment_path = find_latest_pdf()

    if not attachment_path or not os.path.exists(attachment_path):
        print(f"Error: No se encontró ningún archivo PDF para adjuntar")
        print(f"Buscando en: {os.path.join(os.path.expanduser('~'), 'Documents')}")
        return False

    print(f"Enviando archivo: {attachment_path}")

    msg = MIMEMultipart()
    msg['From'] = sender_email
    msg['To'] = recipient_email
    msg['Subject'] = f"Reporte de Seguridad EPP WATCHDOG - {datetime.now().strftime('%d/%m/%Y')}"

    body = f"""Estimado usuario,

Adjunto encontrarás el reporte de seguridad del sistema EPP WATCHDOG generado el {datetime.now().strftime('%d/%m/%Y a las %H:%M')}.

Este reporte incluye:
• Métricas clave de detecciones
• Gráficas de incidencias por área y fecha
• Registros completos de detecciones

Saludos cordiales,
Sistema EPP WATCHDOG
"""
    msg.attach(MIMEText(body, 'plain'))

    try:
        with open(attachment_path, "rb") as attachment:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(attachment.read())

        encoders.encode_base64(part)
        filename = os.path.basename(attachment_path)
        part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
        msg.attach(part)

        # Configuración SMTP para Gmail
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, password)
        text = msg.as_string()
        server.sendmail(sender_email, recipient_email, text)
        server.quit()

        print(f"✅ Correo enviado exitosamente a: {recipient_email}")
        print(f"📎 Archivo adjunto: {filename}")
        return True

    except smtplib.SMTPAuthenticationError as e:
        print(f"❌ Error de autenticación: {e}")
        print("   Verifica que:")
        print("   1. El correo electrónico sea correcto")
        print("   2. La contraseña de aplicación sea válida")
        print("   3. La verificación en 2 pasos esté activada y uses una contraseña de aplicación")
        return False

    except smtplib.SMTPException as e:
        print(f"❌ Error SMTP: {e}")
        return False

    except Exception as e:
        print(f"❌ Error inesperado: {e}")
        return False


def test_email_configuration():
    """
    Función para probar la configuración del correo
    """
    print("🧪 Probando configuración de correo...")

    # Probar conexión SMTP
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        print("✅ Conexión SMTP establecida")
        server.quit()
    except Exception as e:
        print(f"❌ Error de conexión SMTP: {e}")
        return False

    # Buscar PDF más reciente
    pdf_path = find_latest_pdf()
    if pdf_path:
        print(f"✅ PDF encontrado: {os.path.basename(pdf_path)}")
    else:
        print("❌ No se encontraron archivos PDF")
        # Crear un archivo de prueba
        test_pdf = os.path.join(os.path.expanduser("~"), "Documents", "test.pdf")
        try:
            with open(test_pdf, 'w') as f:
                f.write("Test file")
            print(f"✅ Archivo de prueba creado: {test_pdf}")
            pdf_path = test_pdf
        except:
            print("❌ No se pudo crear archivo de prueba")
            return False

    return True


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python send_email.py <correo_destinatario> [ruta_al_archivo]")
        print("\nEjemplos:")
        print("  python send_email.py destinatario@gmail.com")
        print("  python send_email.py destinatario@gmail.com /ruta/al/reporte.pdf")
        print("\nSi no se especifica ruta, se usará el PDF más reciente de Documentos")

        # Ejecutar prueba de configuración
        test_email_configuration()
    else:
        recipient_email = sys.argv[1]
        attachment_path = sys.argv[2] if len(sys.argv) > 2 else None

        success = send_email(recipient_email, attachment_path)
        sys.exit(0 if success else 1)