import sys
import threading
import time
import pystray
from PIL import Image, ImageDraw, ImageTk
import win32gui
import win32con
import win32api
import win32process  # ← ЭТО ВАЖНО! Именно отсюда берётся функция
import ctypes
import comtypes
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox  # ← ЭТО ТОЖЕ ОБЯЗАТЕЛЬНО!
import os

# Глобальные переменные
icon_running = False

class WindowController:
    @staticmethod
    def get_window_list():
        def callback(hwnd, windows):
            if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if "Window Controller" not in title and hwnd != win32gui.GetDesktopWindow():
                    windows.append((hwnd, title))
            return True
        
        windows = []
        win32gui.EnumWindows(callback, windows)
        return windows
    
    @staticmethod
    def set_window_click_through(hwnd, enable):
        try:
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            if enable:
                style |= win32con.WS_EX_TRANSPARENT | win32con.WS_EX_LAYERED
            else:
                style &= ~win32con.WS_EX_TRANSPARENT
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)
            return True
        except Exception as e:
            print(f"Ошибка click-through: {e}")
            return False
    
    @staticmethod
    def set_window_no_border(hwnd, enable):
        try:
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            if enable:
                style &= ~(win32con.WS_BORDER | win32con.WS_DLGFRAME | win32con.WS_THICKFRAME | win32con.WS_SYSMENU | win32con.WS_CAPTION)
            else:
                style |= win32con.WS_BORDER | win32con.WS_DLGFRAME | win32con.WS_THICKFRAME | win32con.WS_SYSMENU | win32con.WS_CAPTION
            win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
            win32gui.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_FRAMECHANGED)
            return True
        except Exception as e:
            print(f"Ошибка no-border: {e}")
            return False
    
    @staticmethod
    def set_window_topmost(hwnd, enable):
        try:
            win32gui.SetWindowPos(hwnd, 
                win32con.HWND_TOPMOST if enable else win32con.HWND_NOTOPMOST,
                0, 0, 0, 0, win32con.SWP_NOMOVE | win32con.SWP_NOSIZE)
            return True
        except Exception as e:
            print(f"Ошибка topmost: {e}")
            return False
    
    @staticmethod
    def mute_window_audio(hwnd, mute):
        try:
            # Правильный способ получить PID через win32process
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            sessions = AudioUtilities.GetAllSessions()
            for session in sessions:
                if session.Process and session.Process.pid == pid:
                    volume = session.SimpleAudioVolume
                    volume.SetMute(1 if mute else 0, None)
                    return True
            return False
        except Exception as e:
            print(f"Ошибка при управлении звуком: {e}")
            return False
    
    @staticmethod
    def set_window_transparency(hwnd, alpha=255):
        try:
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            style |= win32con.WS_EX_LAYERED
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)
            win32gui.SetLayeredWindowAttributes(hwnd, 0, alpha, win32con.LWA_ALPHA)
            return True
        except Exception as e:
            print(f"Ошибка прозрачности: {e}")
            return False

def create_image():
    width = height = 64
    img = Image.new('RGB', (width, height), (0, 120, 215))
    draw = ImageDraw.Draw(img)
    m = 8
    draw.rectangle((m, m, width-m, height-m), fill="white")
    draw.rectangle((m+6, m+6, width-m-6, height//2-2), fill=(200, 200, 255))
    return img

def on_exit(icon, item):
    global icon_running
    icon_running = False
    icon.stop()
    os._exit(0)

def on_show_window(icon, item):
    global icon_running
    icon_running = False
    icon.stop()

def create_tray_icon(root):
    global icon_running
    menu = pystray.Menu(
        pystray.MenuItem('Показать окно', on_show_window),
        pystray.MenuItem('Выход', on_exit)
    )
    icon = pystray.Icon("window_controller", create_image(), "Window Controller", menu)
    icon_running = True
    icon.run()

def create_main_window():
    root = tk.Tk()
    root.title("Window Controller")
    root.geometry("500x400")
    root.resizable(False, False)

    icon_img = ImageTk.PhotoImage(create_image())
    root.iconphoto(True, icon_img)

    # Переменные
    click_var = tk.BooleanVar()
    border_var = tk.BooleanVar()
    topmost_var = tk.BooleanVar()
    mute_var = tk.BooleanVar()
    trans_var = tk.IntVar(value=255)

    windows = WindowController.get_window_list()
    window_names = [name for _, name in windows]
    selected_name = tk.StringVar()

    # GUI
    tk.Label(root, text="Выберите окно:", font=("", 11)).pack(pady=10)
    combo = ttk.Combobox(root, textvariable=selected_name, values=window_names, state="readonly", width=60)
    combo.pack(pady=5)

    def refresh():
        nonlocal windows
        windows = WindowController.get_window_list()
        combo['values'] = [name for _, name in windows]
        if windows:
            combo.current(0)

    tk.Button(root, text="Обновить список", command=refresh).pack(pady=5)

    ttk.Separator(root).pack(fill="x", pady=15)

    tk.Checkbutton(root, text="Игнорировать клики (click-through)", variable=click_var).pack(anchor="w", padx=40)
    tk.Checkbutton(root, text="Убрать рамку окна", variable=border_var).pack(anchor="w", padx=40)
    tk.Checkbutton(root, text="Поверх всех окон", variable=topmost_var).pack(anchor="w", padx=40)
    tk.Checkbutton(root, text="Выключить звук", variable=mute_var).pack(anchor="w", padx=40)

    tk.Label(root, text="Прозрачность:").pack(anchor="w", padx=40, pady=(10,0))
    tk.Scale(root, from_=50, to=255, orient="horizontal", variable=trans_var, length=300).pack(padx=40)

    ttk.Separator(root).pack(fill="x", pady=15)

    def apply():
        name = selected_name.get()
        if not name:
            messagebox.showwarning("Ошибка", "Выберите окно!")
            return
        hwnd = next((h for h, n in windows if n == name), None)
        if hwnd:
            WindowController.set_window_click_through(hwnd, click_var.get())
            WindowController.set_window_no_border(hwnd, border_var.get())
            WindowController.set_window_topmost(hwnd, topmost_var.get())
            WindowController.mute_window_audio(hwnd, mute_var.get())
            WindowController.set_window_transparency(hwnd, trans_var.get())
            messagebox.showinfo("Готово", "Настройки применены!")

    def to_tray():
        root.withdraw()
        threading.Thread(target=create_tray_icon, args=(root,), daemon=True).start()
        def check():
            if not icon_running:
                root.after(0, root.deiconify)
            else:
                root.after(100, check)
        root.after(100, check)

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=10)
    tk.Button(btn_frame, text="Применить", width=15, command=apply).pack(side="left", padx=5)
    tk.Button(btn_frame, text="В трей", width=12, command=to_tray).pack(side="left", padx=5)
    tk.Button(btn_frame, text="Выход", width=10, command=root.quit).pack(side="left", padx=5)

    refresh()
    root.mainloop()

if __name__ == "__main__":
    create_main_window()