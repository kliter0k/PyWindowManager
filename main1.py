import sys
import threading
import time
import pystray
from PIL import Image, ImageDraw, ImageTk
import win32gui
import win32con
import win32process
import win32api
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume
import tkinter as tk
from tkinter import ttk, messagebox
import os

icon_running = False

class WindowController:
    @staticmethod
    def get_window_list():
        def enum_handler(hwnd, result):
            if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if "Window Controller" not in title and "Program Manager" not in title:
                    result.append((hwnd, title))
        windows = []
        win32gui.EnumWindows(enum_handler, windows)
        return windows

    @staticmethod
    def make_desktop_wallpaper(hwnd):
        """
        Делает любое окно настоящими живыми обоями (под ярлыками рабочего стола)
        Работает на Windows 10/11 любой сборки 2021–2025 гг.
        """
        try:
            # === ШАГ 1: Принудительно создаём нужный WorkerW (старый и новый трюк вместе) ===
            progman = win32gui.FindWindow("Progman", "Program Manager")
            win32gui.SendMessage(progman, 0x052C, 0x0000000D, 0)  # Создаём DefView
            win32gui.SendMessage(progman, 0x052C, 0x0000000D, 1)  # Ещё раз (на новых сборках)

            # Даём системе 50 мс на создание WorkerW
            time.sleep(0.05)

            # === ШАГ 2: Перебираем все WorkerW и ищем тот, который НАД DefView ===
            worker_w = None

            def enum_child_windows(parent):
                nonlocal worker_w
                children = []
                def callback(child_hwnd, _):
                    children.append(child_hwnd)
                    return True
                win32gui.EnumChildWindows(parent, callback, None)
                return children

            # Ищем DefView
            def_view = None
            children = enum_child_windows(progman)
            for child in children:
                if win32gui.GetClassName(child) == "SHELLDLL_DefView":
                    def_view = child
                    break

            if not def_view:
                messagebox.showerror("Ошибка", "Не найден SHELLDLL_DefView. Перезапустите explorer.exe и попробуйте снова.")
                return False

            # Ищем WorkerW, который находится ПОД DefView (именно он нам нужен!)
            hwnd = win32gui.GetWindow(def_view, win32con.GW_HWNDPREV)  # Предыдущее окно
            while hwnd:
                if win32gui.GetClassName(hwnd) == "WorkerW":
                    worker_w = hwnd
                    break
                hwnd = win32gui.GetWindow(hwnd, win32con.GW_HWNDPREV)

            if not worker_w:
                messagebox.showerror("Ошибка", "WorkerW всё ещё не найден.\nПопробуйте перезагрузить компьютер или запустить от имени администратора.")
                return False

            # === ШАГ 3: Делаем окно дочерним к найденному WorkerW ===
            old_parent = win32gui.SetParent(hwnd, worker_w)
            if old_parent == 0:
                messagebox.showerror("Ошибка", "SetParent не сработал (возможно, права доступа).")
                return False

            # === ШАГ 4: Растягиваем на весь экран и отправляем вниз ===
            w = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
            h = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)

            win32gui.SetWindowPos(
                hwnd,
                win32con.HWND_BOTTOM,     # Самый низ
                0, 0, w, h,
                win32con.SWP_NOACTIVATE | win32con.SWP_NOOWNERZORDER
            )

            # === ШАГ 5: Убираем всё лишнее (рамка, клики, в Alt+Tab и т.д.) ===
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            style &= ~(win32con.WS_CAPTION | win32con.WS_THICKFRAME | win32con.WS_SYSMENU | win32con.WS_MINIMIZEBOX | win32con.WS_MAXIMIZEBOX)
            win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, style)

            exstyle = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            exstyle |= win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT | win32con.WS_EX_TOOLWINDOW
            exstyle &= ~win32con.WS_EX_APPWINDOW
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, exstyle)

            # Перерисовываем, чтобы точно применилось
            win32gui.ShowWindow(hwnd, win32con.SW_HIDE)
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

            return True

        except Exception as e:
            messagebox.showerror("Неизвестная ошибка", f"Ошибка: {e}")
            return False

    @staticmethod
    def set_window_transparency(hwnd, alpha=255):
        try:
            win32gui.SetLayeredWindowAttributes(hwnd, 0, alpha, win32con.LWA_ALPHA)
            return True
        except:
            return False

    @staticmethod
    def mute_window_audio(hwnd, mute=True):
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            sessions = AudioUtilities.GetAllSessions()
            for session in sessions:
                if session.Process and session.Process.pid == pid:
                    session.SimpleAudioVolume.SetMute(1 if mute else 0, None)
                    return True
            return False
        except Exception as e:
            print(f"Ошибка звука: {e}")
            return False

def create_image():
    img = Image.new('RGB', (64, 64), (0, 100, 200))
    d = ImageDraw.Draw(img)
    d.rectangle((12, 12, 52, 52), fill="white")
    d.rectangle((18, 18, 46, 34), fill=(100, 150, 255))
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
        pystray.MenuItem("Показать", on_show_window),
        pystray.MenuItem("Выход", on_exit)
    )
    icon = pystray.Icon("wallpaper_tool", create_image(), "Живые обои", menu)
    icon_running = True
    icon.run()

def create_main_window():
    root = tk.Tk()
    root.title("Живые обои из окна")
    root.geometry("520x480")
    root.resizable(False, False)

    root.iconphoto(True, ImageTk.PhotoImage(create_image()))

    tk.Label(root, text="Выберите окно-обои:", font=("Segoe UI", 12)).pack(pady=12)

    windows = WindowController.get_window_list()
    selected_hwnd = None
    selected_name = tk.StringVar()

    combo = ttk.Combobox(root, textvariable=selected_name, state="readonly", width=65, font=("Segoe UI", 9))
    combo.pack(pady=8)

    def refresh():
        nonlocal windows
        windows = WindowController.get_window_list()
        names = [n for _, n in windows]
        combo['values'] = names
        if names:
            combo.current(0)

    ttk.Button(root, text="Обновить список окон", command=refresh).pack(pady=5)

    ttk.Separator(root).pack(fill="x", pady=15, padx=20)

    mute_var = tk.BooleanVar(value=True)
    trans_var = tk.IntVar(value=255)

    tk.Checkbutton(root, text="Отключить звук окна", variable=mute_var, font=("Segoe UI", 10)).pack(anchor="w", padx=50)
    
    tk.Label(root, text="Прозрачность окна:", font=("Segoe UI", 10)).pack(anchor="w", padx=50, pady=(15,0))
    scale = tk.Scale(root, from_=80, to=255, orient="horizontal", variable=trans_var, length=380)
    scale.pack(padx=50)

    def apply_wallpaper():
        nonlocal selected_hwnd
        name = selected_name.get()
        if not name:
            messagebox.showwarning("Ошибка", "Выберите окно!")
            return

        hwnd = next((h for h, n in windows if n == name), None)
        if not hwnd:
            messagebox.showerror("Ошибка", "Окно не найдено!")
            return

        success = WindowController.make_desktop_wallpaper(hwnd)
        if success:
            WindowController.mute_window_audio(hwnd, mute_var.get())
            WindowController.set_window_transparency(hwnd, trans_var.get())
            messagebox.showinfo("Готово!", f"Окно «{name}» теперь — живые обои!\nЯрлыки на рабочем столе видны.")
        else:
            messagebox.showerror("Ошибка", "Не удалось сделать обои.\nПопробуйте запустить от имени администратора.")

    ttk.Button(root, text="СДЕЛАТЬ ЖИВЫМИ ОБОЯМИ", command=apply_wallpaper).pack(pady=20)

    def to_tray():
        root.withdraw()
        threading.Thread(target=create_tray_icon, args=(root,), daemon=True).start()

    ttk.Button(root, text="Свернуть в трей", command=to_tray).pack(pady=5)
    ttk.Button(root, text="Выход", command=root.destroy).pack(pady=5)

    refresh()
    root.mainloop()

if __name__ == "__main__":
    create_main_window()