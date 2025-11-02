import customtkinter as ctk
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
import threading
import subprocess
from datetime import datetime
import mysql.connector
from tkinter import ttk
from collections import defaultdict
import time
import queue

# Clases de EPP requeridas
REQUIRED_EPP = {'Mask', 'Eye Wear', 'glove', 'helmet', 'vest', 'Shield', 'boots', 'Dust'}
AREAS = ['construccion', 'mantenimiento', 'ensamblaje', 'inspección']


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("EPP - WATCHDOG")
        self.geometry("1524x800")
        self.resizable(False, False)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Cache optimizado
        self.data_cache = {
            'epp_data': None,
            'empleados_data': None,
            'stats_data': None,
            'last_update': 0,
            'charts_created': False
        }

        # Estado de la aplicación
        self.current_frame = None
        self.db_connection = None
        self.initial_load_done = False

        # Cola para comunicación entre hilos
        self.task_queue = queue.Queue()

        # Control de procesos en ejecución
        self.running_processes = {}

        # Crear interfaz
        self._setup_ui()
        self._preload_data()  # Pre-cargar datos en segundo plano

        # Verificar tareas en cola periódicamente
        self._check_task_queue()

    def _check_task_queue(self):
        """Verifica periódicamente si hay tareas pendientes en la cola"""
        try:
            while True:
                task_type, result = self.task_queue.get_nowait()
                if task_type == "yolo_completed":
                    self._on_yolo_completed(result)
                elif task_type == "pdf_completed":
                    self._on_pdf_completed(result)
                elif task_type == "email_completed":
                    self._on_email_completed(result)
        except queue.Empty:
            pass
        finally:
            # Verificar nuevamente después de 100ms
            self.after(100, self._check_task_queue)

    def _setup_ui(self):
        """Configura la UI principal una sola vez"""
        self.menu_frame = self._create_menu_frame()
        self.buttons = {}
        self._create_menu_buttons()

        self.main_content_frame = ctk.CTkFrame(self, corner_radius=20, fg_color="black")
        self.main_content_frame.grid(row=0, column=1, sticky="nswe", padx=10, pady=10)

        # Crear todos los frames al inicio (NO bajo demanda)
        self.frames = {}
        self._create_all_frames()

        # Mostrar frame inicial
        self.show_frame("dogcam")

    def _create_all_frames(self):
        """Crea todos los frames al inicio para navegación instantánea"""
        self.frames["dogcam"] = self._create_dogcam_frame()
        self.frames["registros"] = self._create_registros_frame()
        self.frames["seguridad"] = self._create_seguridad_frame()

    def _create_dogcam_frame(self):
        """Frame DOGCAM simplificado"""
        frame = ctk.CTkFrame(self.main_content_frame, corner_radius=20, fg_color="black")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(4, weight=1)

        self._create_header(frame)

        # Botón mejorado con indicador de estado
        self.yolo_button = ctk.CTkButton(
            frame,
            text="VER EN TIEMPO REAL",
            corner_radius=20,
            fg_color="#ff8c00",
            hover_color="#cc7000",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="white",
            command=self.start_yolo_detection
        )
        self.yolo_button.grid(row=4, column=0, pady=20, padx=100)

        # Indicador de estado
        self.yolo_status_label = ctk.CTkLabel(
            frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="white"
        )
        self.yolo_status_label.grid(row=5, column=0, pady=5)

        return frame

    def _create_registros_frame(self):
        """Frame REGISTROS optimizado"""
        frame = ctk.CTkFrame(self.main_content_frame, corner_radius=20, fg_color="black")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(4, weight=1)

        self._create_header(frame)

        # Contenedor scrollable
        content_frame = ctk.CTkScrollableFrame(frame, fg_color="black", scrollbar_button_color="#ff8c00")
        content_frame.grid(row=4, column=0, pady=(10, 20), padx=20, sticky="nsew")
        content_frame.grid_columnconfigure(0, weight=1)

        # Coincidencias
        coincidencias_frame = ctk.CTkFrame(content_frame, corner_radius=20, fg_color="black", border_width=2,
                                           border_color="#ff8c00")
        coincidencias_frame.pack(fill="both", expand=True, pady=(0, 10))
        ctk.CTkLabel(coincidencias_frame, text="COINCIDENCIAS Y ÁREAS",
                     font=ctk.CTkFont(size=16, weight="bold"), text_color="white").pack(pady=10)

        self.coincidencias_tree = self._create_treeview(coincidencias_frame,
                                                        columns=('area', 'epp_faltante'),
                                                        headings=('Área', 'EPP Faltante'))

        # Empleados
        empleados_frame = ctk.CTkFrame(content_frame, corner_radius=20, fg_color="black", border_width=2,
                                       border_color="#ff8c00")
        empleados_frame.pack(fill="both", expand=True, pady=(0, 10))
        ctk.CTkLabel(empleados_frame, text="EMPLEADOS",
                     font=ctk.CTkFont(size=16, weight="bold"), text_color="white").pack(pady=10)

        self.empleados_tree = self._create_treeview(empleados_frame,
                                                    columns=('nombre', 'numero_de_empleado'),
                                                    headings=('Nombre', 'Número de Empleado'))

        # Agregar empleado
        self._create_add_employee_section(content_frame)

        return frame

    def _create_seguridad_frame(self):
        """Frame SEGURIDAD optimizado"""
        frame = ctk.CTkFrame(self.main_content_frame, corner_radius=20, fg_color="black")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(4, weight=1)

        self._create_header(frame)

        # Contenedor principal
        main_container = ctk.CTkFrame(frame, fg_color="black")
        main_container.grid(row=4, column=0, sticky="nsew", padx=20, pady=(0, 20))
        main_container.grid_columnconfigure(0, weight=2)
        main_container.grid_columnconfigure(1, weight=1)
        main_container.grid_rowconfigure(0, weight=1)

        # Gráficas (izquierda)
        charts_col = ctk.CTkFrame(main_container, fg_color="black")
        charts_col.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        charts_col.grid_columnconfigure(0, weight=1)
        charts_col.grid_rowconfigure(0, weight=1)

        self.charts_container = ctk.CTkFrame(charts_col, fg_color="black")
        self.charts_container.grid(row=0, column=0, sticky="nsew")
        self.charts_container.grid_columnconfigure(0, weight=1)
        self.charts_container.grid_columnconfigure(1, weight=1)

        # Estadísticas (derecha)
        stats_col = ctk.CTkFrame(main_container, fg_color="black")
        stats_col.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        stats_col.grid_columnconfigure(0, weight=1)

        self._create_stats_section(stats_col)
        self._create_actions_section(frame)

        return frame

    def _create_stats_section(self, parent):
        """Crea la sección de estadísticas"""
        stats_frame = ctk.CTkFrame(parent, corner_radius=15, fg_color="#1a1a1a", border_width=2,
                                   border_color="#ff8c00")
        stats_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 15))
        stats_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(stats_frame, text="📊 ESTADÍSTICAS RÁPIDAS",
                     font=ctk.CTkFont(size=14, weight="bold"), text_color="#ff8c00").grid(row=0, column=0, pady=(10, 5))

        self.total_epp_label = ctk.CTkLabel(stats_frame, text="Total EPP: --",
                                            font=ctk.CTkFont(size=12), text_color="white")
        self.total_epp_label.grid(row=1, column=0, pady=2)

        self.tipos_epp_label = ctk.CTkLabel(stats_frame, text="Tipos EPP: --",
                                            font=ctk.CTkFont(size=12), text_color="white")
        self.tipos_epp_label.grid(row=2, column=0, pady=2)

        self.areas_label = ctk.CTkLabel(stats_frame, text="Áreas: --",
                                        font=ctk.CTkFont(size=12), text_color="white")
        self.areas_label.grid(row=3, column=0, pady=2)

    def _create_actions_section(self, parent):
        """Crea la sección de acciones (email + PDF)"""
        actions_frame = ctk.CTkFrame(parent, corner_radius=20, fg_color="black", border_width=2,
                                     border_color="#ff8c00")
        actions_frame.grid(row=5, column=0, sticky="ew", padx=20, pady=(0, 10))
        actions_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(actions_frame, text="📧 ENVIAR POR EMAIL", font=ctk.CTkFont(size=14, weight="bold"),
                     text_color="white").grid(row=0, column=0, padx=(20, 10), pady=10, sticky="w")

        self.email_var = ctk.StringVar(value="INGRESA TU CORREO")
        ctk.CTkEntry(actions_frame, textvariable=self.email_var, corner_radius=20, fg_color="#1a1a1a", border_width=2,
                     border_color="#ff8c00", text_color="white").grid(row=0, column=1, padx=(0, 10), pady=10,
                                                                      sticky="ew")

        # Botones con manejo de estado
        self.email_button = ctk.CTkButton(
            actions_frame,
            text="Enviar",
            corner_radius=20,
            fg_color="#ff8c00",
            hover_color="#cc7000",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="white",
            command=self.send_email
        )
        self.email_button.grid(row=0, column=2, padx=(0, 10), pady=10)

        self.pdf_button = ctk.CTkButton(
            actions_frame,
            text="📄 REPORTE PDF",
            corner_radius=20,
            fg_color="#ff0000",
            hover_color="#cc0000",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="white",
            width=120,
            command=self.generate_pdf_report
        )
        self.pdf_button.grid(row=0, column=3, padx=(0, 20), pady=10)

        # Indicadores de estado
        self.pdf_status_label = ctk.CTkLabel(
            actions_frame,
            text="",
            font=ctk.CTkFont(size=10),
            text_color="white"
        )
        self.pdf_status_label.grid(row=1, column=3, pady=2)

        self.email_status_label = ctk.CTkLabel(
            actions_frame,
            text="",
            font=ctk.CTkFont(size=10),
            text_color="white"
        )
        self.email_status_label.grid(row=1, column=2, pady=2)

    def _create_add_employee_section(self, parent):
        """Crea la sección para agregar empleados"""
        add_frame = ctk.CTkFrame(parent, corner_radius=20, fg_color="black", border_width=2,
                                 border_color="#ff8c00")
        add_frame.pack(fill="x", pady=10)
        add_frame.grid_columnconfigure((1, 3), weight=1)

        ctk.CTkLabel(add_frame, text="Agregar Empleado:", font=ctk.CTkFont(size=14, weight="bold"),
                     text_color="white").grid(row=0, column=0, padx=10, pady=10, sticky="w", columnspan=4)

        # Campos del formulario
        ctk.CTkLabel(add_frame, text="Nombre:", text_color="white").grid(row=1, column=0, padx=(10, 5), pady=5,
                                                                         sticky="e")
        self.employee_name_var = ctk.StringVar()
        ctk.CTkEntry(add_frame, placeholder_text="Nombre", corner_radius=20, fg_color="#1a1a1a",
                     border_width=2, border_color="#ff8c00", text_color="white",
                     textvariable=self.employee_name_var).grid(row=1, column=1, padx=(0, 5), pady=5, sticky="ew")

        ctk.CTkLabel(add_frame, text="Área:", text_color="white").grid(row=1, column=2, padx=(5, 5), pady=5, sticky="e")
        self.employee_area_var = ctk.StringVar(value=AREAS[0])
        ctk.CTkOptionMenu(add_frame, values=AREAS, corner_radius=20, fg_color="#1a1a1a",
                          button_color="#ff8c00", button_hover_color="#cc7000", text_color="white",
                          variable=self.employee_area_var).grid(row=1, column=3, padx=(0, 10), pady=5, sticky="ew")

        ctk.CTkLabel(add_frame, text="Número:", text_color="white").grid(row=2, column=0, padx=(10, 5), pady=5,
                                                                         sticky="e")
        self.employee_num_var = ctk.StringVar()
        ctk.CTkEntry(add_frame, placeholder_text="Número", corner_radius=20, fg_color="#1a1a1a",
                     border_width=2, border_color="#ff8c00", text_color="white",
                     textvariable=self.employee_num_var).grid(row=2, column=1, padx=(0, 5), pady=5, sticky="ew")

        ctk.CTkButton(add_frame, text="AGREGAR", corner_radius=20, fg_color="#ff8c00",
                      hover_color="#cc7000", font=ctk.CTkFont(size=16, weight="bold"), text_color="white",
                      command=self.add_employee).grid(row=2, column=2, padx=(5, 10), pady=10, columnspan=2, sticky="ew")

        self.add_employee_status = ctk.CTkLabel(add_frame, text="", text_color="red")
        self.add_employee_status.grid(row=3, column=0, columnspan=4, pady=5)

    def _create_treeview(self, parent_frame, columns, headings):
        """Crea un treeview con estilo uniforme"""
        tree_frame = ctk.CTkFrame(parent_frame, fg_color="black")
        tree_frame.pack(expand=True, fill="both", padx=10, pady=10)

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background="#1a1a1a", foreground="white", fieldbackground="#1a1a1a",
                        bordercolor="#ff8c00", borderwidth=1, rowheight=25, font=('Arial', 12))
        style.configure("Treeview.Heading", font=('Arial', 12, 'bold'), background="#333333", foreground="#ff8c00")
        style.map('Treeview', background=[('selected', '#cc7000')])

        tree = ttk.Treeview(tree_frame, columns=columns, show='headings')
        for col, head in zip(columns, headings):
            tree.heading(col, text=head)

        tree.pack(side="left", fill="both", expand=True)

        scrollbar = ctk.CTkScrollbar(tree_frame, orientation="vertical", command=tree.yview)
        scrollbar.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scrollbar.set)

        return tree

    def _preload_data(self):
        """Pre-carga datos en segundo plano al iniciar la aplicación"""

        def load_data():
            try:
                # Cargar datos iniciales
                self._load_fresh_data('epp_data')
                self._load_fresh_data('empleados_data')
                self._load_fresh_data('stats_data')
                self.initial_load_done = True
                print("✅ Datos precargados correctamente")
            except Exception as e:
                print(f"❌ Error en pre-carga: {e}")

        threading.Thread(target=load_data, daemon=True).start()

    # ===== MÉTODOS DE NAVEGACIÓN Y RENDIMIENTO =====

    def show_frame(self, frame_name):
        """Cambio instantáneo entre frames"""
        if self.current_frame:
            self.current_frame.pack_forget()

        self.current_frame = self.frames[frame_name]
        self.current_frame.pack(expand=True, fill="both")

        # Actualizar botones del menú
        for name, button in self.buttons.items():
            button.configure(text_color="#f5e042" if name == frame_name else "white")

        # Cargar datos específicos del frame si es necesario
        if frame_name in ["registros", "seguridad"] and self.initial_load_done:
            self._update_frame_data(frame_name)

    def _update_frame_data(self, frame_name):
        """Actualiza datos específicos del frame"""
        if frame_name == "registros":
            self._populate_trees()
        elif frame_name == "seguridad":
            if not self.data_cache['charts_created']:
                self._create_charts()
            self._update_stats()

    def _populate_trees(self):
        """Llena los árboles con datos cacheados"""
        epp_data = self.data_cache['epp_data']
        empleados_data = self.data_cache['empleados_data']

        if epp_data:
            self.coincidencias_tree.delete(*self.coincidencias_tree.get_children())
            for row in epp_data:
                self.coincidencias_tree.insert('', 'end', values=row)

        if empleados_data:
            self.empleados_tree.delete(*self.empleados_tree.get_children())
            for row in empleados_data:
                self.empleados_tree.insert('', 'end', values=row)

    def _create_charts(self):
        """Crea las gráficas una sola vez"""
        if self.data_cache['charts_created'] or not self.data_cache['epp_data']:
            return

        self._draw_stacked_bar_chart()
        self._draw_line_chart()
        self.data_cache['charts_created'] = True

    def _update_stats(self):
        """Actualiza las estadísticas rápidas"""
        stats_data = self.data_cache['stats_data']
        if stats_data:
            total_epp, tipos_epp, areas_count = stats_data
            self.total_epp_label.configure(text=f"Total EPP: {total_epp}")
            self.tipos_epp_label.configure(text=f"Tipos EPP: {tipos_epp}")
            self.areas_label.configure(text=f"Áreas: {areas_count}")

    # ===== MÉTODOS DE DATOS OPTIMIZADOS =====

    def connect_to_db(self):
        """Conexión bajo demanda optimizada"""
        if self.db_connection and self.db_connection.is_connected():
            return self.db_connection

        try:
            self.db_connection = mysql.connector.connect(
                host="localhost", user="root", password="",
                database="EPP", ssl_disabled=True, connect_timeout=3
            )
            return self.db_connection
        except mysql.connector.Error as err:
            print(f"Error de conexión: {err}")
            return None

    def _load_fresh_data(self, data_type):
        """Carga datos frescos de forma optimizada"""
        db = self.connect_to_db()
        if not db:
            return None

        try:
            cursor = db.cursor()

            if data_type == 'epp_data':
                cursor.execute("SELECT area, epp_faltante FROM epp")
                self.data_cache['epp_data'] = cursor.fetchall()

            elif data_type == 'empleados_data':
                cursor.execute("SELECT nombre, numero_de_empleado FROM empleados")
                self.data_cache['empleados_data'] = cursor.fetchall()

            elif data_type == 'stats_data':
                cursor.execute("""
                    SELECT COUNT(*), 
                           COUNT(DISTINCT epp_faltante), 
                           COUNT(DISTINCT area) 
                    FROM epp
                """)
                self.data_cache['stats_data'] = cursor.fetchone()

            self.data_cache['last_update'] = time.time()
            cursor.close()

        except mysql.connector.Error as err:
            print(f"Error cargando {data_type}: {err}")
        finally:
            if db:
                db.close()

    def force_refresh_data(self):
        """Actualización forzada de datos"""
        print("🔄 Actualizando datos...")
        self.data_cache['last_update'] = 0  # Forzar recarga
        self.data_cache['charts_created'] = False

        def refresh():
            try:
                self._load_fresh_data('epp_data')
                self._load_fresh_data('empleados_data')
                self._load_fresh_data('stats_data')

                # Actualizar UI si estamos en frame que muestra datos
                if self.current_frame == self.frames["registros"]:
                    self.after(0, self._populate_trees)
                elif self.current_frame == self.frames["seguridad"]:
                    self.after(0, self._update_stats)
                    self.data_cache['charts_created'] = False
                    self.after(0, self._create_charts)

                print("✅ Datos actualizados")
            except Exception as e:
                print(f"❌ Error en actualización: {e}")

        threading.Thread(target=refresh, daemon=True).start()

    # ===== MÉTODOS DE GRÁFICAS OPTIMIZADAS =====

    def _draw_stacked_bar_chart(self):
        """Dibuja gráfica de barras optimizada"""
        epp_data = self.data_cache['epp_data']
        if not epp_data:
            return

        counts = defaultdict(lambda: defaultdict(int))
        epp_types = set()
        for area, epp in epp_data:
            counts[area][epp] += 1
            epp_types.add(epp)

        areas = list(counts.keys())
        epp_types = sorted(list(epp_types))

        fig, ax = plt.subplots(figsize=(5, 3))
        colormap = plt.colormaps['viridis'].resampled(len(epp_types))

        bottom = np.zeros(len(areas))
        for i, epp_type in enumerate(epp_types):
            values = [counts[area][epp_type] for area in areas]
            ax.bar(areas, values, bottom=bottom, label=epp_type, color=colormap(i))
            bottom += values

        self._style_chart(ax, "Coincidencias por Área", "Áreas", "Frecuencia")

        canvas = FigureCanvasTkAgg(fig, master=self.charts_container)
        canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=(0, 5))
        canvas.draw()

    def _draw_line_chart(self):
        """Dibuja gráfica de línea optimizada"""
        db = self.connect_to_db()
        if not db:
            return

        try:
            cursor = db.cursor()
            cursor.execute("SELECT DATE(fecha), COUNT(*) FROM epp GROUP BY DATE(fecha) ORDER BY DATE(fecha)")
            data = cursor.fetchall()
            cursor.close()

            dates = [row[0].strftime("%Y-%m-%d") for row in data]
            counts = [row[1] for row in data]

            fig, ax = plt.subplots(figsize=(5, 3))
            ax.plot(dates, counts, marker='o', color='#10b981', linewidth=2, markersize=4)

            self._style_chart(ax, "Detecciones por Fecha", "Fecha", "Detecciones")
            ax.tick_params(axis='x', rotation=45)

            canvas = FigureCanvasTkAgg(fig, master=self.charts_container)
            canvas.get_tk_widget().grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=(0, 5))
            canvas.draw()

        except mysql.connector.Error as err:
            print(f"Error en gráfica de línea: {err}")
        finally:
            if db:
                db.close()

    def _style_chart(self, ax, title, xlabel, ylabel):
        """Estilo uniforme para gráficas"""
        ax.set_title(title, color='white', fontsize=10)
        ax.set_xlabel(xlabel, color='white', fontsize=9)
        ax.set_ylabel(ylabel, color='white', fontsize=9)
        ax.tick_params(colors='white', labelsize=8)
        ax.set_facecolor('black')
        ax.figure.patch.set_facecolor('black')
        ax.legend(facecolor='#333333', edgecolor='white', labelcolor='white',
                  fontsize=7, loc='upper right', bbox_to_anchor=(1, 1))
        plt.tight_layout()

    # ===== MÉTODOS OPTIMIZADOS PARA EJECUCIÓN DE SCRIPTS =====

    def start_yolo_detection(self):
        """Inicia YOLO en un proceso separado sin bloquear la UI"""
        if self.running_processes.get('yolo'):
            self.yolo_status_label.configure(text="⚠️ YOLO ya está en ejecución", text_color="#ff8c00")
            return

        # Actualizar UI inmediatamente
        self.yolo_button.configure(state="disabled", text="INICIANDO YOLO...")
        self.yolo_status_label.configure(text="🔄 Iniciando detección...", text_color="#ff8c00")

        def run_yolo_async():
            try:
                process = subprocess.Popen(
                    ["python3", "runyolov10.py"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                self.running_processes['yolo'] = process

                # Esperar que termine sin bloquear
                stdout, stderr = process.communicate()

                # Enviar resultado a la cola
                result = {
                    'success': process.returncode == 0,
                    'stdout': stdout,
                    'stderr': stderr,
                    'returncode': process.returncode
                }
                self.task_queue.put(("yolo_completed", result))

            except Exception as e:
                result = {'success': False, 'error': str(e)}
                self.task_queue.put(("yolo_completed", result))
            finally:
                if 'yolo' in self.running_processes:
                    del self.running_processes['yolo']

        # Ejecutar en hilo separado
        threading.Thread(target=run_yolo_async, daemon=True).start()

    def _on_yolo_completed(self, result):
        """Maneja la finalización de YOLO"""
        if result['success']:
            self.yolo_button.configure(state="normal", text="VER EN TIEMPO REAL")
            self.yolo_status_label.configure(text="✅ YOLO ejecutado correctamente", text_color="#10b981")
        else:
            self.yolo_button.configure(state="normal", text="VER EN TIEMPO REAL")
            error_msg = result.get('stderr', result.get('error', 'Error desconocido'))
            self.yolo_status_label.configure(text=f"❌ Error: {error_msg[:50]}...", text_color="#ff0000")

        # Limpiar mensaje después de 5 segundos
        self.after(5000, lambda: self.yolo_status_label.configure(text=""))

    def generate_pdf_report(self):
        """Genera PDF en proceso separado sin bloquear la UI"""
        if self.running_processes.get('pdf'):
            self.pdf_status_label.configure(text="⚠️ PDF en proceso...", text_color="#ff8c00")
            return

        # Actualizar UI inmediatamente
        self.pdf_button.configure(state="disabled", text="📄 GENERANDO...")
        self.pdf_status_label.configure(text="🔄 Generando reporte...", text_color="#ff8c00")

        def run_pdf_async():
            try:
                process = subprocess.Popen(
                    ["python3", "pdfReport.py"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                self.running_processes['pdf'] = process

                stdout, stderr = process.communicate()

                result = {
                    'success': process.returncode == 0,
                    'stdout': stdout,
                    'stderr': stderr,
                    'returncode': process.returncode
                }
                self.task_queue.put(("pdf_completed", result))

            except Exception as e:
                result = {'success': False, 'error': str(e)}
                self.task_queue.put(("pdf_completed", result))
            finally:
                if 'pdf' in self.running_processes:
                    del self.running_processes['pdf']

        threading.Thread(target=run_pdf_async, daemon=True).start()

    def _on_pdf_completed(self, result):
        """Maneja la finalización del PDF"""
        if result['success']:
            self.pdf_button.configure(state="normal", text="📄 REPORTE PDF")
            self.pdf_status_label.configure(text="✅ PDF generado correctamente", text_color="#10b981")
        else:
            self.pdf_button.configure(state="normal", text="📄 REPORTE PDF")
            error_msg = result.get('stderr', result.get('error', 'Error desconocido'))
            self.pdf_status_label.configure(text=f"❌ Error: {error_msg[:50]}...", text_color="#ff0000")

        self.after(5000, lambda: self.pdf_status_label.configure(text=""))

    def send_email(self):
        email_address = self.email_var.get()

        if "@" not in email_address:
            self.email_status_label.configure(text="❌ Correo no válido", text_color="#ff0000")
            self.after(3000, lambda: self.email_status_label.configure(text=""))
            return

        if self.running_processes.get('email'):
            self.email_status_label.configure(text="⚠️ Email en proceso...", text_color="#ff8c00")
            return

        # Actualizar UI inmediatamente
        self.email_button.configure(state="disabled", text="ENVIANDO...")
        self.email_status_label.configure(text="🔄 Enviando email...", text_color="#ff8c00")

        def run_email_async():
            try:
                process = subprocess.Popen(
                    ["python3", "send_email.py", email_address],  # Solo pasamos el correo
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                self.running_processes['email'] = process

                stdout, stderr = process.communicate()

                result = {
                    'success': process.returncode == 0,
                    'stdout': stdout,
                    'stderr': stderr,
                    'returncode': process.returncode
                }
                self.task_queue.put(("email_completed", result))

            except Exception as e:
                result = {'success': False, 'error': str(e)}
                self.task_queue.put(("email_completed", result))
            finally:
                if 'email' in self.running_processes:
                    del self.running_processes['email']

        threading.Thread(target=run_email_async, daemon=True).start()

    def _on_email_completed(self, result):
        """Maneja la finalización del envío de email"""
        if result['success']:
            self.email_button.configure(state="normal", text="Enviar")
            self.email_status_label.configure(text="✅ Email enviado", text_color="#10b981")
            self.email_var.set("Correo Enviado!")
        else:
            self.email_button.configure(state="normal", text="Enviar")
            error_msg = result.get('stderr', result.get('error', 'Error desconocido'))
            self.email_status_label.configure(text=f"❌ Error: {error_msg[:50]}...", text_color="#ff0000")
            self.email_var.set("Error al enviar")

        self.after(5000, lambda: self.email_status_label.configure(text=""))

    # ===== MÉTODOS DE SEGURIDAD PARA DETENER PROCESOS =====

    def stop_all_processes(self):
        """Detiene todos los procesos en ejecución"""
        for name, process in self.running_processes.items():
            try:
                process.terminate()
                print(f"Proceso {name} terminado")
            except:
                pass
        self.running_processes.clear()

    # ===== MÉTODOS RESTANTES =====

    def _create_menu_frame(self):
        menu_frame = ctk.CTkFrame(self, width=200, corner_radius=20, fg_color="#1a1a1a", border_width=2,
                                  border_color="#f5e042")
        menu_frame.grid(row=0, column=0, sticky="nswe", padx=10, pady=10)
        menu_frame.grid_rowconfigure(5, weight=1)
        ctk.CTkLabel(menu_frame, text="MENÚ", font=ctk.CTkFont(size=20, weight="bold"), text_color="#f5e042").grid(
            row=0, column=0, pady=20, padx=20)
        return menu_frame

    def _create_menu_buttons(self):
        button_info = [("DOGCAM", "dogcam"), ("REGISTROS", "registros"), ("SEGURIDAD", "seguridad")]
        for i, (text, name) in enumerate(button_info):
            button = ctk.CTkButton(self.menu_frame, text=text, fg_color="transparent", hover_color="#333333",
                                   font=ctk.CTkFont(size=16, weight="bold"), text_color="white",
                                   command=lambda n=name: self.show_frame(n))
            button.grid(row=i + 1, column=0, sticky="ew", padx=10, pady=5)
            self.buttons[name] = button

    def _create_header(self, parent_frame):
        parent_frame.grid_columnconfigure(0, weight=1)

        header_container = ctk.CTkFrame(parent_frame, fg_color="black")
        header_container.grid(row=0, column=0, sticky="nw", padx=20, pady=20)

        dog_container = ctk.CTkFrame(header_container, fg_color="#333333", corner_radius=20, border_width=2,
                                     border_color="#7042f5")
        dog_container.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(dog_container, text="DOG: 01", font=ctk.CTkFont(size=14), fg_color="#333333").pack(padx=10, pady=5)

        ctk.CTkButton(header_container, text="ACTUALIZAR", corner_radius=20, fg_color="#ff8c00",
                      hover_color="#cc7000", font=ctk.CTkFont(size=12, weight="bold"), text_color="white",
                      width=120, command=self.force_refresh_data).pack(side="left")

        date_container = ctk.CTkFrame(parent_frame, fg_color="#333333", corner_radius=20, border_width=2,
                                      border_color="#7042f5")
        date_container.grid(row=0, column=0, sticky="ne", padx=20, pady=20)
        ctk.CTkLabel(date_container, text=datetime.now().strftime("%d/%m/%Y"), font=ctk.CTkFont(size=14),
                     fg_color="#333333").pack(padx=10, pady=5)

        ctk.CTkLabel(parent_frame, text="EPP - WATCHDOG", font=ctk.CTkFont(size=40, weight="bold"),
                     text_color="white").grid(row=1, column=0, pady=(20, 5))
        ctk.CTkFrame(parent_frame, height=3, fg_color="#ff8c00", corner_radius=0).grid(row=2, column=0, sticky="ew",
                                                                                       padx=20)
        ctk.CTkLabel(parent_frame, text="DEPARTAMENTO DE SEGURIDAD", font=ctk.CTkFont(size=16),
                     text_color="white").grid(row=3, column=0, pady=(10, 20))

    def add_employee(self):
        employee_name = self.employee_name_var.get()
        employee_area = self.employee_area_var.get()
        employee_num = self.employee_num_var.get()
        if not all([employee_name, employee_area, employee_num]):
            self.add_employee_status.configure(text="Todos los campos son obligatorios.")
            return

        db = self.connect_to_db()
        if not db:
            self.add_employee_status.configure(text="Error de conexión a la base de datos.")
            return

        try:
            cursor = db.cursor()
            cursor.execute("SELECT COUNT(*) FROM empleados WHERE numero_de_empleado = %s", (employee_num,))
            if cursor.fetchone()[0] > 0:
                self.add_employee_status.configure(text=f"El empleado con número {employee_num} ya existe.")
                return

            sql = "INSERT INTO empleados (id, nombre, area, numero_de_empleado) VALUES (%s, %s, %s, %s)"
            val = (employee_num, employee_name, employee_area, employee_num)
            cursor.execute(sql, val)
            db.commit()
            self.add_employee_status.configure(text=f"Empleado '{employee_name}' agregado con éxito.",
                                               text_color="#10b981")
            self.employee_name_var.set("")
            self.employee_num_var.set("")

            # Invalidar cache de empleados
            self.data_cache['empleados_data'] = None
            self.force_refresh_data()

        except mysql.connector.Error as err:
            self.add_employee_status.configure(text=f"Error al agregar empleado: {err}", text_color="red")
        finally:
            if 'cursor' in locals() and cursor:
                cursor.close()

    def on_closing(self):
        """Maneja el cierre de la aplicación de forma segura"""
        # Detener todos los procesos
        self.stop_all_processes()

        # Cerrar conexión a BD
        if self.db_connection and self.db_connection.is_connected():
            self.db_connection.close()

        # Cerrar aplicación
        self.destroy()


if __name__ == "__main__":
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()