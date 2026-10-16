import os
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox


def seleziona_sorgente():
  path = filedialog.askdirectory()
  if path:
    entry_sorgente.delete(0, tk.END)
    entry_sorgente.insert(0, path)


def seleziona_destinazione():
  path = filedialog.askdirectory()
  if path:
    entry_destinazione.delete(0, tk.END)
    entry_destinazione.insert(0, path)


def esegui_backup():
  sorgente = entry_sorgente.get()
  destinazione = entry_destinazione.get()

  if not sorgente or not destinazione:
    messagebox.showerror("Errore", "Seleziona sia la sorgente che la destinazione!")
    return

  # Esempio con Robocopy (ottimizzato per Windows Server)
  # /E = copia anche le sottocartelle, incluse quelle vuote
  # /ZB = usa la modalità di backup (gestisce meglio i permessi)
  # /R:2 /W:2 = 2 tentativi in caso di errore, 2 secondi di attesa
  cmd = f'robocopy "{sorgente}" "{destinazione}" /E /ZB /R:2 /W:2'

  try:
    # Esegue il comando in background
    risultato = subprocess.run(
        cmd,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    # Robocopy restituisce codici da 0 a 7 in caso di successo (0=nessun cambiamento, 1=copiati, ecc.)
    if risultato.returncode < 8:
      messagebox.showinfo("Successo", "Backup completato con successo!")
    else:
      messagebox.showwarning(
          "Attenzione",
          f"Backup terminato con codici di errore anomali:\n{risultato.stderr}",
      )
  except Exception as e:
    messagebox.showerror("Errore Critico", str.format("Errore: {e}"))


# Configurazione finestra principale
root = tk.Tk()
root.title("Server to NAS Backup Tool")
root.geometry("550x300")
root.resizable(False, False)

# Sorgente
tk.Label(root, text="Cartella Sorgente (Server):", anchor="w").pack(
    fill="x", padx=20, pady=(20, 5)
)
frame_sorgente = tk.Frame(root)
frame_sorgente.pack(fill="x", padx=20)
entry_sorgente = tk.Entry(frame_sorgente, width=50)
entry_sorgente.pack(side=tk.LEFT, expand=True, fill="x")
tk.Button(frame_sorgente, text="Sfoglia...", command=seleziona_sorgente).pack(
    side=tk.RIGHT, padx=5
)

# Destinazione
tk.Label(root, text="Cartella Destinazione (NAS):", anchor="w").pack(
    fill="x", padx=20, pady=(15, 5)
)
frame_destinazione = tk.Frame(root)
frame_destinazione.pack(fill="x", padx=20)
entry_destinazione = tk.Entry(frame_destinazione, width=50)
entry_destinazione.pack(side=tk.LEFT, expand=True, fill="x")
tk.Button(
    frame_destinazione, text="Sfoglia...", command=seleziona_destinazione
).pack(side=tk.RIGHT, padx=5
)

# Pulsante Avvio
btn_avvia = tk.Button(
    root,
    text="AVVIA BACKUP",
    bg="#28a745",
    fg="white",
    font=("Arial", 10, "bold"),
    command=esegui_backup,
)
btn_avvia.pack(fill="x", padx=20, pady=30)

root.mainloop()
