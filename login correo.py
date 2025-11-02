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