import mysql.connector
import matplotlib.pyplot as plt
import os
import platform
import subprocess
from collections import defaultdict
import datetime
import numpy as np
from fpdf import FPDF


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
        print(f"Error al conectar a la base de datos para el reporte: {err}")
        return None


def get_report_data(db_connection):
    """Obtiene los datos necesarios de la base de datos para el reporte."""
    if not db_connection:
        return None, None, None

    data_by_area = defaultdict(lambda: defaultdict(int))
    data_by_date = defaultdict(int)
    raw_data = []

    try:
        cursor = db_connection.cursor()
        cursor.execute("SELECT area, epp_faltante, fecha FROM epp")
        for row in cursor.fetchall():
            area, epp, date = row
            data_by_area[area][epp] += 1
            date_str = date.strftime("%Y-%m-%d")
            data_by_date[date_str] += 1
            raw_data.append(row)
        cursor.close()
        return data_by_area, data_by_date, raw_data
    except mysql.connector.Error as err:
        print(f"Error al obtener datos: {err}")
        return None, None, None


def create_area_chart(data):
    """Genera y guarda el gráfico de coincidencias por área."""
    if not data:
        return None

    areas = list(data.keys())
    epp_types = sorted(list(set(epp for epp_counts in data.values() for epp in epp_counts)))

    if not areas or not epp_types:
        return None

    fig, ax = plt.subplots(figsize=(10, 6))

    # Usar colormap compatible
    colormap = plt.cm.viridis
    colors_list = [colormap(i / len(epp_types)) for i in range(len(epp_types))]

    bottom = np.zeros(len(areas))
    for i, epp_type in enumerate(epp_types):
        values = [data[area].get(epp_type, 0) for area in areas]
        ax.bar(areas, values, bottom=bottom, label=epp_type, color=colors_list[i], alpha=0.8)
        bottom += values

    ax.set_title("Coincidencias por Área", fontsize=14, fontweight='bold', pad=20)
    ax.set_xlabel("Áreas", fontsize=12, fontweight='bold')
    ax.set_ylabel("Frecuencia", fontsize=12, fontweight='bold')
    ax.legend(title="EPP Faltante", bbox_to_anchor=(1.05, 1), loc='upper left')
    ax.grid(axis='y', alpha=0.3)

    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()

    chart_path = "area_chart.png"
    fig.savefig(chart_path, format='png', dpi=150, bbox_inches='tight')
    plt.close(fig)
    return chart_path


def create_date_chart(data):
    """Genera y guarda el gráfico de detecciones por fecha."""
    if not data:
        return None

    dates = sorted(data.keys())
    counts = [data[date] for date in dates]

    if not dates:
        return None

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(dates, counts, marker='o', color='#10b981', linewidth=2.5, markersize=6,
            markerfacecolor='white', markeredgewidth=2)
    ax.set_title("Detecciones por Fecha", fontsize=14, fontweight='bold', pad=20)
    ax.set_xlabel("Fecha", fontsize=12, fontweight='bold')
    ax.set_ylabel("Número de Detecciones", fontsize=12, fontweight='bold')
    ax.grid(True, alpha=0.3)

    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()

    chart_path = "date_chart.png"
    fig.savefig(chart_path, format='png', dpi=150, bbox_inches='tight')
    plt.close(fig)
    return chart_path


def get_documents_path():
    """Devuelve la ruta de la carpeta de Documentos del usuario."""
    if platform.system() == "Windows":
        return os.path.join(os.path.expanduser("~"), "Documents")
    else:
        return os.path.join(os.path.expanduser("~"), "Documents")


def open_generated_file(filepath):
    """Abre el archivo generado usando el comando apropiado para el sistema operativo."""
    try:
        system = platform.system()
        if system == 'Windows':
            os.startfile(filepath)
        elif system == 'Darwin':  # macOS
            subprocess.run(['open', filepath], check=True)
        elif system == 'Linux':
            subprocess.run(['xdg-open', filepath], check=True)
        else:
            print(f"Ábrelo manualmente: {filepath}")
    except Exception as e:
        print(f"Error al abrir el archivo: {e}")


def safe_text(text, max_length=80):
    """Convierte texto a formato seguro para FPDF evitando caracteres problemáticos."""
    if text is None:
        return ""

    # Reemplazar caracteres problemáticos
    text = str(text)
    replacements = {
        '•': '-',
        '✅': '[OK]',
        '⚠️': '[!]',
        '📊': '[CHART]',
        '📄': '[DOC]',
        '📂': '[FILE]',
        '🔄': '[UPDATE]',
        '❌': '[ERROR]'
    }

    for char, replacement in replacements.items():
        text = text.replace(char, replacement)

    # Limitar longitud
    if len(text) > max_length:
        text = text[:max_length - 3] + "..."

    return text


class EPPReportPDF(FPDF):
    """PDF personalizado para reportes EPP"""

    def header(self):
        # Logo
        if os.path.exists("nixlogo.png"):
            self.image("nixlogo.png", 10, 8, 25)

        # Title
        self.set_font('Arial', 'B', 16)
        self.cell(0, 10, 'EPP - WATCHDOG', 0, 1, 'C')
        self.set_font('Arial', 'B', 14)
        self.cell(0, 10, 'REPORTE DE SEGURIDAD', 0, 1, 'C')

        # Fecha
        self.set_font('Arial', 'I', 10)
        self.cell(0, 10, f'Generado: {datetime.datetime.now().strftime("%d/%m/%Y a las %H:%M:%S")}', 0, 1, 'C')

        # Línea separadora
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Página {self.page_no()}', 0, 0, 'C')

    def add_section_title(self, title):
        self.set_font('Arial', 'B', 12)
        self.set_fill_color(200, 200, 200)
        self.cell(0, 8, safe_text(title), 0, 1, 'L', 1)
        self.ln(2)

    def add_metric(self, label, value):
        self.set_font('Arial', 'B', 10)
        self.cell(60, 6, safe_text(label), 0, 0)
        self.set_font('Arial', '', 10)
        self.cell(0, 6, safe_text(str(value)), 0, 1)
        self.ln(2)


def generate_pdf_report():
    """Genera el reporte PDF usando FPDF"""
    print("Iniciando generacion de reporte PDF...")

    db_connection = connect_to_db()
    if not db_connection:
        print("Error: No se pudo conectar a la base de datos")
        return

    data_by_area, data_by_date, raw_data = get_report_data(db_connection)
    db_connection.close()

    if data_by_area is None:
        print("Error: No se pudieron obtener datos de la base de datos")
        return

    # Crear nombre de archivo único
    timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    doc_path = os.path.join(get_documents_path(), f"Reporte_EPP_{timestamp}.pdf")

    area_chart_path = None
    date_chart_path = None

    try:
        print("Generando graficas...")

        # Generar gráficas
        area_chart_path = create_area_chart(data_by_area)
        date_chart_path = create_date_chart(data_by_date)

        print("Creando documento PDF...")

        # Crear PDF
        pdf = EPPReportPDF()
        pdf.add_page()

        # Métricas Clave
        pdf.add_section_title("METRICAS CLAVE")

        total_detections = sum(sum(epp_counts.values()) for epp_counts in data_by_area.values())
        pdf.add_metric("Total de Detecciones Registradas:", total_detections)

        # Calcular EPP más frecuente
        epp_totals = defaultdict(int)
        for area_data in data_by_area.values():
            for epp, count in area_data.items():
                epp_totals[epp] += count

        if epp_totals:
            most_common_epp = max(epp_totals, key=epp_totals.get)
            most_common_count = epp_totals[most_common_epp]
            pdf.add_metric("EPP mas Frecuente:", f"{most_common_epp} ({most_common_count} apariciones)")

        # Calcular área con más incidencias
        area_totals = {area: sum(epp_counts.values()) for area, epp_counts in data_by_area.items()}
        if area_totals:
            most_common_area = max(area_totals, key=area_totals.get)
            most_common_area_count = area_totals[most_common_area]
            pdf.add_metric("Area con mas Incidencias:", f"{most_common_area} ({most_common_area_count} detecciones)")

        pdf.ln(10)

        # Gráficas
        if area_chart_path and os.path.exists(area_chart_path):
            pdf.add_section_title("GRAFICA - COINCIDENCIAS POR AREA")
            pdf.image(area_chart_path, x=10, y=pdf.get_y(), w=180)
            pdf.ln(100)  # Espacio después de la imagen

        if date_chart_path and os.path.exists(date_chart_path):
            # Verificar si necesitamos nueva página
            if pdf.get_y() > 200:
                pdf.add_page()

            pdf.add_section_title("GRAFICA - DETECCIONES POR FECHA")
            pdf.image(date_chart_path, x=10, y=pdf.get_y(), w=180)
            pdf.ln(100)

        # Tabla de datos
        if raw_data:
            if pdf.get_y() > 150:
                pdf.add_page()

            pdf.add_section_title("REGISTROS DE DETECCIONES")

            # Encabezados de tabla
            pdf.set_font('Arial', 'B', 9)
            pdf.set_fill_color(100, 100, 100)
            pdf.set_text_color(255, 255, 255)
            pdf.cell(50, 8, 'AREA', 1, 0, 'C', 1)
            pdf.cell(90, 8, 'EPP FALTANTE', 1, 0, 'C', 1)
            pdf.cell(50, 8, 'FECHA', 1, 1, 'C', 1)

            # Datos de la tabla
            pdf.set_text_color(0, 0, 0)
            pdf.set_font('Arial', '', 8)

            row_count = 0
            for area, epp, fecha in raw_data:
                # Alternar colores de fila
                if row_count % 2 == 0:
                    pdf.set_fill_color(240, 240, 240)
                else:
                    pdf.set_fill_color(255, 255, 255)

                # Preparar texto
                area_text = safe_text(area, 25)
                epp_text = safe_text(epp, 45)
                fecha_text = fecha.strftime("%Y-%m-%d") if hasattr(fecha, 'strftime') else safe_text(str(fecha), 15)

                # Verificar si necesitamos nueva página
                if pdf.get_y() > 270:
                    pdf.add_page()
                    # Volver a poner encabezados
                    pdf.set_font('Arial', 'B', 9)
                    pdf.set_fill_color(100, 100, 100)
                    pdf.set_text_color(255, 255, 255)
                    pdf.cell(50, 8, 'AREA', 1, 0, 'C', 1)
                    pdf.cell(90, 8, 'EPP FALTANTE', 1, 0, 'C', 1)
                    pdf.cell(50, 8, 'FECHA', 1, 1, 'C', 1)
                    pdf.set_text_color(0, 0, 0)
                    pdf.set_font('Arial', '', 8)

                pdf.cell(50, 6, area_text, 1, 0, 'L', 1)
                pdf.cell(90, 6, epp_text, 1, 0, 'L', 1)
                pdf.cell(50, 6, fecha_text, 1, 1, 'C', 1)
                row_count += 1

            # Resumen
            pdf.ln(5)
            pdf.set_font('Arial', 'I', 8)
            pdf.cell(0, 6, f"Total de registros: {len(raw_data)}", 0, 1)

        # Guardar PDF
        pdf.output(doc_path)
        print(f"Reporte PDF generado exitosamente en: {doc_path}")

        # Abrir el archivo
        open_generated_file(doc_path)
        print("Abriendo reporte generado...")

    except Exception as e:
        print(f"Error al generar PDF: {e}")
        return

    finally:
        # Limpiar archivos temporales
        for chart_path in [area_chart_path, date_chart_path]:
            if chart_path and os.path.exists(chart_path):
                try:
                    os.remove(chart_path)
                except Exception as e:
                    print(f"Error al eliminar archivo temporal: {e}")


if __name__ == "__main__":
    generate_pdf_report()