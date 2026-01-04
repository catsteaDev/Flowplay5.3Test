import shutil
import atexit
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, Menu, scrolledtext
import os
import time
import random
from enum import Enum
import sys
import threading
import psutil
import win32api
import json
import platform
import logging
from datetime import datetime
import io
import ctypes

print("\033[31mFlowPlay Media Player 5.3 - zh-CN/en-US\033[0m")

def clean_win32com_cache():
    try:
        temp_dir = os.environ.get('TEMP', 'C:\\Temp')
        gen_py_path = os.path.join(temp_dir, 'gen_py')
        if os.path.exists(gen_py_path):
            shutil.rmtree(gen_py_path)
            print("win32com cache has been successfully cleaned.")
    except Exception as e:
        messagebox.showerror('Errror Win32com',"""无法导入win32com，缓存清理失败！
Error: Unable to import win32com module. Cache cleanup operation failed!""")
        sys.exit(0)

clean_win32com_cache()
atexit.register(clean_win32com_cache)

System = platform.system()
print("Test SysMain:", sys.argv)

if getattr(sys, 'frozen', False):
    app_dir = os.path.dirname(sys.executable)
else:
    app_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(app_dir)

vlc_path = os.path.join(app_dir, "subassembly")  
if os.path.exists(vlc_path):
    os.environ['PATH'] = vlc_path + os.pathsep + os.environ['PATH']

import vlc

print("\033[33m[DEBUG] Initializing FlowPlay Media Player 5.3 - zh-CN/en-US\033[0m")

System = platform.system()
release = platform.release()
print("""[VLC] Found libvlc.dll in subassembly directory (VLC 3.0.16)
[INIT] Creating VLC instance with parameters: --no-xlib --quiet
[PLAYLIST] History loaded from play_history.json
[THEME] Configured dark color scheme:
 - Primary: #121212
 - Secondary: #1E1E1E
 - Accent: #4285F4
 ***
 callable([str*delattr(0)le])
 ImportWarning""")
print(f"System:{System} {release}")
print("---------------------------------")

class PlayMode(Enum):
    NORMAL = 0
    LOOP = 1
    SHUFFLE = 2
    LOOP_ONE = 3

class VideoPlayer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.language = "zh" 
        self.title("FlowPlay Media Player 5.3 - zh-CN/en-US")
        self.geometry("1200x680")
        
        self.settings_file = os.path.join(app_dir, "settings.json")
        self.settings = self.load_settings()
        self.use_classic_theme = self.settings.get("use_classic_theme", False)
        
        if self.use_classic_theme:
            self.apply_classic_theme()
        
        self.dark_mode = True
        self.configure_theme()
        self.after_ids = []
        self.window_instances = {
            'settings': None,
            'about': None,
            'shortcuts': None,
            'search': None,
            'log': None
        }
        
        try:
            self.iconbitmap("player.ico")
        except:
            System = platform.system()
            release = platform.release()
            messagebox.showerror('Error', 
            f"程序在加载图标文件 player.ico 时失败，\n"
            f"可能原因是该文件被删除、移动或路径配置错误，\n"
            f"建议检查文件是否存在或重新安装应用程序以恢复默认配置。\n"
            f"当前系统: {System} {release}")
            sys.exit()
            
        self.resizable(True, True)
        
        vlc_args = [
            '--no-xlib', 
            '--quiet',
            '--file-caching=1000',
            '--network-caching=1000',
            '--live-caching=1000',
            '--clock-jitter=0',
            '--clock-synchro=0'
        ]
        
        self.vlc_instance = vlc.Instance(vlc_args)
        self.player = self.vlc_instance.media_player_new()
        self.is_playing = False
        self.current_file = None
        self.current_index = -1
        self.playlist = []
        self.play_mode = PlayMode.NORMAL
        self.dragging_progress = False
        self.playback_rate = 1.0
        self.pause_overlay = None
        self.pause_label = None
        self.wave_canvas = None
        self.audio_info_label = None
        self.mp3_filename_label = None 
        self.usb_check_thread = None
        self.usb_check_running = False 
        self.history_file = os.path.join(app_dir, "play_history.json")
        self.play_history = self.load_history()
        
        self.usb_detection_enabled = self.settings.get("usb_detection", True)
        self.playlist_visible = self.settings.get("playlist_visible", True)
        self.double_click_play = self.settings.get("double_click_play", True)
        self.power_memory = self.settings.get("power_memory", True)
        
        self.memory_file = os.path.join(app_dir, "play_memory.json")
        self.memory_data = self.load_memory()
        
        self.log_file = os.path.join(app_dir, "player.log")
        self.setup_logging()
        
        self.status_indicator = None
        self.status_color = "yellow"
        
        self.create_menu()
        self.create_widgets()
        self.bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self.safe_quit)
        self.safe_after(1000, self.update_status)
        
        if self.usb_detection_enabled:
            self.safe_after(2000, self.start_usb_detection)
        
        if len(sys.argv) > 1:
            self.process_dropped_files(sys.argv[1:])
        
        if self.power_memory and self.memory_data and "file" in self.memory_data:
            self.show_memory_recovery()

    def apply_classic_theme(self):
        try:
            self.withdraw()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            DWMWA_NCRENDERING_POLICY = 2
            DWMNCRP_DISABLED = 1
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,
                DWMWA_NCRENDERING_POLICY,
                ctypes.byref(ctypes.c_int(DWMNCRP_DISABLED)),
                4
            )
            DWMWA_MICA_EFFECT = 1029
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,
                DWMWA_MICA_EFFECT,
                ctypes.byref(ctypes.c_int(0)),
                4
            )
            GWL_STYLE = -16
            GWL_EXSTYLE = -20
            WS_EX_COMPOSITED = 0x02000000
            WS_EX_LAYERED = 0x00080000
            
            ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ex_style = ex_style & ~WS_EX_COMPOSITED & ~WS_EX_LAYERED
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)
            try:
                ctypes.windll.uxtheme.SetThemeAppProperties(0)
            except:
                pass
                
        except Exception as e:
            print(f"强制经典主题失败: {e}")
        finally:
            self.deiconify()

    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(self.log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info("FlowPlay Media Player 5.3 started")

    def load_memory(self):
        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def save_memory(self):
        try:
            if self.current_file and self.player:
                time_pos = self.player.get_time() // 1000
                memory_data = {
                    "file": self.current_file,
                    "time": time_pos,
                    "timestamp": datetime.now().isoformat()
                }
                with open(self.memory_file, 'w', encoding='utf-8') as f:
                    json.dump(memory_data, f, ensure_ascii=False, indent=4)
        except Exception as e:
            self.logger.error(f"保存记忆失败: {e}")

    def show_memory_recovery(self):
        memory_bar = tk.Frame(self, bg=self.secondary_bg, height=30)
        memory_bar.pack(side=tk.BOTTOM, fill=tk.X, padx=5, pady=(0, 5))
        memory_bar.pack_propagate(False)
        
        file_name = os.path.basename(self.memory_data.get("file", ""))
        time_pos = self.memory_data.get("time", 0)
        time_str = time.strftime("%H:%M:%S", time.gmtime(time_pos))
        
        memory_text = tk.Label(
            memory_bar, 
            text=f"{self.get_text('memory_recovery')}: '{file_name}', {self.get_text('time')} {time_str}",
            bg=self.secondary_bg, 
            fg=self.text_color, 
            font=("Microsoft JhengHei", 9)
        )
        memory_text.pack(side=tk.LEFT, padx=10, pady=5)
        
        recover_btn = tk.Button(
            memory_bar, 
            text=self.get_text('recover'), 
            bg=self.play_button_bg, 
            fg=self.text_color,
            font=("Microsoft JhengHei", 9),
            relief=tk.FLAT,
            command=lambda: self.recover_memory(memory_bar)
        )
        recover_btn.pack(side=tk.LEFT, padx=5)
        
        close_btn = tk.Button(
            memory_bar, 
            text="✕", 
            bg=self.pause_button_bg, 
            fg=self.text_color,
            font=("Microsoft JhengHei", 9),
            relief=tk.FLAT,
            command=memory_bar.destroy
        )
        close_btn.pack(side=tk.RIGHT, padx=10)
        
        self.safe_after(5000, memory_bar.destroy)

    def recover_memory(self, memory_bar):
        file_path = self.memory_data.get("file", "")
        time_pos = self.memory_data.get("time", 0)
        
        if os.path.exists(file_path):
            if file_path not in self.playlist:
                self.playlist.append(file_path)
                self.update_playlist_display()
            
            self.current_index = self.playlist.index(file_path)
            self.play_current()
            
            def seek_to_position():
                if self.player:
                    self.player.set_time(time_pos * 1000)
            
            self.safe_after(1000, seek_to_position)
        
        memory_bar.destroy()

    def show_log_window(self):
        if not self.manage_window_instance('log', None):
            return
            
        log_win = tk.Toplevel(self)
        log_win.title(self.get_text("log_title"))
        log_win.geometry("800x500")
        try:
            log_win.iconbitmap("player.ico")
        except:
            pass
        log_win.configure(bg=self.secondary_bg)
        log_win.resizable(True, True)
        
        def on_log_close():
            self.remove_window_instance('log', log_win)
            log_win.destroy()
        
        log_win.protocol("WM_DELETE_WINDOW", on_log_close)
        if not self.manage_window_instance('log', log_win):
            log_win.destroy()
            return
        
        header_frame = tk.Frame(log_win, bg=self.tertiary_bg)
        header_frame.pack(fill=tk.X, padx=5, pady=5)
        
        tk.Label(header_frame, text=self.get_text("log_header"), bg=self.tertiary_bg, 
                fg=self.text_color, font=("Microsoft JhengHei", 12, "bold")).pack(side=tk.LEFT, padx=10, pady=5)
        
        refresh_btn = tk.Button(header_frame, text=self.get_text("refresh"), bg=self.play_button_bg, 
                               fg=self.text_color, relief=tk.FLAT, command=lambda: self.refresh_log(log_text))
        refresh_btn.pack(side=tk.RIGHT, padx=10)
        
        log_frame = tk.Frame(log_win, bg=self.secondary_bg)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        log_text = scrolledtext.ScrolledText(
            log_frame,
            bg=self.secondary_bg,
            fg=self.text_color,
            insertbackground="white",
            selectbackground=self.select_bg,
            selectforeground=self.select_fg,
            font=("Consolas", 9)
        )
        log_text.pack(fill=tk.BOTH, expand=True)
        
        self.refresh_log(log_text)
        
        button_frame = tk.Frame(log_win, bg=self.secondary_bg)
        button_frame.pack(fill=tk.X, padx=10, pady=(5, 10))
        
        close_btn = tk.Button(button_frame, text=self.get_text("close"), bg=self.pause_button_bg, 
                            fg=self.text_color, relief=tk.FLAT, command=on_log_close)
        close_btn.pack(side=tk.RIGHT, padx=5)

    def refresh_log(self, log_text):
        log_text.delete(1.0, tk.END)
        try:
            with open(self.log_file, 'r', encoding='utf-8') as f:
                content = f.read()
                log_text.insert(tk.END, content)
                log_text.see(tk.END)
        except Exception as e:
            log_text.insert(tk.END, f"Error reading log file: {e}")

    def safe_after(self, delay, callback, *args):
        after_id = self.after(delay, callback, *args)
        self.after_ids.append(after_id)
        return after_id

    def cancel_all_after_tasks(self):
        for after_id in self.after_ids:
            try:
                self.after_cancel(after_id)
            except:
                pass
        self.after_ids.clear()

    def manage_window_instance(self, window_type, window_obj):
        if self.window_instances[window_type] is not None:
            try:
                self.window_instances[window_type].lift()
                self.window_instances[window_type].focus_force()
            except:
                self.window_instances[window_type] = window_obj
                return True
            return False
        else:
            self.window_instances[window_type] = window_obj
            return True

    def remove_window_instance(self, window_type, window_obj):
        if self.window_instances[window_type] == window_obj:
            self.window_instances[window_type] = None

    def safe_quit(self):
        print("[APP] Shutting down...")
        self.cancel_all_after_tasks()
        self.usb_check_running = False
        
        if self.power_memory:
            self.save_memory()
        
        if hasattr(self, 'player') and self.player:
            try:
                self.player.stop()
                self.player.release()
            except:
                pass
        
        if hasattr(self, '_current_media'):
            try:
                self._current_media.release()
            except:
                pass
        
        if hasattr(self, 'vlc_instance') and self.vlc_instance:
            try:
                self.vlc_instance.release()
            except:
                pass
        
        for child in self.winfo_children():
            if isinstance(child, tk.Toplevel):
                try:
                    child.destroy()
                except:
                    pass
        
        try:
            self.save_history()
        except:
            pass
        
        try:
            self.save_settings()
        except:
            pass
        
        self.destroy()
        print("[APP] Application closed")

    def load_settings(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {
                    "usb_detection": True, 
                    "playlist_visible": True,
                    "double_click_play": True,
                    "power_memory": True,
                    "use_classic_theme": False
                }
        return {
            "usb_detection": True, 
            "playlist_visible": True,
            "double_click_play": True,
            "power_memory": True,
            "use_classic_theme": False
        }

    def save_settings(self):
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"保存设置失败: {e}")

    def update_settings(self):
        self.settings["usb_detection"] = self.usb_detection_enabled
        self.settings["playlist_visible"] = self.playlist_visible
        self.settings["double_click_play"] = self.double_click_play
        self.settings["power_memory"] = self.power_memory
        self.settings["use_classic_theme"] = self.use_classic_theme
        self.save_settings()

    def start_usb_detection(self):
        if not self.usb_check_running and self.usb_detection_enabled:
            self.usb_check_running = True
            self.usb_check_thread = threading.Thread(target=self.check_usb_devices, daemon=True)
            self.usb_check_thread.start()
            print("[USB] USB detection thread started")

    def check_usb_devices(self):
        known_drives = set()
        check_interval = 3 
        
        while self.usb_check_running and self.usb_detection_enabled:
            try:
                current_drives = set()
                removable_drives = [d for d in psutil.disk_partitions() if 'removable' in d.opts]
                
                for drive in removable_drives:
                    try:
                        drive_letter = drive.device[:2]
                        current_drives.add(drive_letter)
                        
                        if drive_letter not in known_drives:
                            known_drives.add(drive_letter)
                            print(f"[USB] New USB device detected: {drive_letter}")
                            self.safe_after(0, self.show_usb_files, drive_letter)
                    except Exception as e:
                        print(f"[USB] Error processing drive {drive}: {e}")
                
                removed_drives = known_drives - current_drives
                for drive in removed_drives:
                    known_drives.discard(drive)
                    print(f"[USB] USB device removed: {drive}")
                
                time.sleep(check_interval)
                
            except Exception as e:
                print(f"[USB] Error in USB detection loop: {e}")
                time.sleep(check_interval)

    def get_text(self, key):
        texts = {
            "zh": {
                "app_title": "FlowPlay Media Player 5.3 - zh-CN/en-US",
                "history_title": "历史播放记录",
                "history_header": "历史文件播放记录",
                "clear_history": "清空播放历史",
                "add_to_playlist": "将文件添加到播放列表",
                "play_selected": "播放选中文件",
                "close": "关闭",
                "select_file": "请先选择历史记录中的文件",
                "file_not_found": "文件不存在或已被移动",
                "usb_title": "插入设备USB/Type-C：{volume_name}",
                "usb_header": "USB/Type-C设备: {volume_name} ({drive_letter})----(需要菜单栏选择文件播放)",
                "search": "搜索",
                "playlist_title": "播放列表（可调整）",
                "clear_list": "清空列表",
                "remove_item": "移除文件",
                "move_up": "文件上移",
                "move_down": "文件下移",
                "normal": "顺序播放",
                "loop": "循环列表",
                "shuffle": "随机播放",
                "loop_one": "视频循环",
                "speed": "速度: {rate}x",
                "reset": "重置",
                "file": "文件: {name}",
                "file_size": "文件大小: {size}",
                "file_time": "创建时间: {time}",
                "search_title": "搜索媒体文件",
                "search_path": "搜索文件路径:",
                "browse": "浏览...",
                "search_btn": "搜索",
                "add_selected": "添加选中文件",
                "add_all": "添加所有文件",
                "close_search": "关闭文件搜索",
                "no_media": "当前未检测到可播放的媒体文件，请先添加支持的媒体格式\n\n（包括：视频格式 .mp4/.avi/.mkv/.mov/.flv/.wmv/.webm/.3gp/.rmvb/.vob，音频格式 .mp3，以及图片格式 .png/.jpg），\n或检查文件路径是否正确",
                "shortcuts_title": "快捷键说明",
                "shortcuts_header": "快捷键列表",
                "shortcuts": [
                    ("空格", "播放/暂停"),
                    ("←", "上一个视频"),
                    ("→", "下一个视频"),
                    ("↑", "音量增加"),
                    ("↓", "音量减少"),
                    ("F", "全屏切换"),
                    ("Esc", "退出全屏"),
                    ("M", "静音切换"),
                    ("+", "增加速度"),
                    ("-", "降低速度"),
                    ("0", "重置速度"),
                    ("Ctrl+O", "打开文件"),
                    ("Ctrl+Shift+O", "打开文件夹"),
                    ("Ctrl+F", "搜索文件"),
                    ("Ctrl+T", "切换主题"),
                ],
                "about_title": "关于/使用方法",
                "about_content": """FlowPlay Media Player 5.3

警告！不建议将倍速调为0.4以下！否则程序将会卡顿！
在"播放列表"里播放·其他文件需要双击！！！

版本 5.3   ©VLC--Copyright Player-CATS_TEA    版权所有

FlowPlay Media Player是一个简洁的播放器，由Python开发，通过Python-VLC的结合，
一个为了播放视频而打造的播放器，随身携带，方便使用

使用方法:

点击菜单栏"文件" > "打开文件" (Ctrl+O) 选择单个媒体文件
点击菜单栏"文件" > "打开文件夹" (Ctrl+Shift+O) 添加整个文件夹中的媒体文件

支持格式：MP4, MKV, AVI, MOV, FLV, WMV, WEBM, MPG, MPEG, 3GP, RMVB, VOB, MP3等

播放/暂停：空格键 或 点击播放按钮，上一个：左箭头键 或 点击⏮按钮
下一个：右箭头键 或 点击⏭按钮，快进/快退：右箭头键/左箭头键 (每次10秒)

增大音量：上箭头键，减小音量：下箭头键，静音切换：M键 或 点击音量按钮

按F键或点击"🗖"按钮切换全屏，按Esc键退出全屏

增加速度：+键 或 点击"+"按钮，降低速度：-键 或 点击"-"按钮
重置速度：0键 或 点击"重置"按钮，速度范围：0.1x - 4.0x

清空列表：点击"清空"按钮，移除项目：选中后点击"移除"按钮
调整顺序：选中后点击"上移"/"下移"按钮，双击列表中的项目可直接播放

点击"🔍"按钮或按Ctrl+F打开搜索窗口
可搜索指定文件夹内的所有媒体文件，可选择添加单个或多个文件到播放列表

按Ctrl+T或点击"🌓"按钮切换深色/浅色主题""",
                "settings_title": "设置",
                "usb_detection": "USB设备检测",
                "usb_detection_desc": "启用USB/Type-C设备自动检测功能。当插入USB设备时自动弹出文件浏览窗口。",
                "playlist_visible": "显示播放列表",
                "playlist_visible_desc": "启动播放器时显示播放列表面板。如果关闭，播放列表将默认隐藏。",
                "double_click_play": "双击播放",
                "double_click_play_desc": "在播放列表中的文件需要双击才能播放。如果关闭，则单击即可播放。",
                "power_memory": "断电记忆",
                "power_memory_desc": "当程序或电脑异常关闭后，保留之前的播放状态，重新启动时可以恢复观看。",
                "use_classic_theme": "使用经典主题",
                "use_classic_theme_desc": "打开后将禁用程序自身DWM，恢复到经典主题。需要重启应用才能生效。",
                "enable": "启用",
                "disable": "禁用",
                "save_settings": "保存设置",
                "settings_saved": "设置已保存",
                "log_title": "播放器日志",
                "log_header": "日志记录",
                "refresh": "刷新",
                "memory_recovery": "记忆内容：上次观看视频",
                "time": "时间",
                "recover": "恢复观看",
                "restart_required": "重启应用程序",
                "restart_message": "你需要重启应用！才能完成DWM和API调用！是否现在重启应用程序？"
            },
            "en": {
                "app_title": "FlowPlay Media Player 5.3 - zh-CN/en-US",
                "history_title": "Play History",
                "history_header": "File Play History",
                "clear_history": "Clear History",
                "add_to_playlist": "Add to Playlist",
                "play_selected": "Play Selected",
                "close": "Close",
                "select_file": "Please select a file from history",
                "file_not_found": "File not found or has been moved",
                "usb_title": "USB/Type-C Device: {volume_name}",
                "usb_header": "USB/Type-C Device: {volume_name} ({drive_letter})----(Select files from menu)",
                "search": "Search",
                "playlist_title": "Playlist (Adjustable)",
                "clear_list": "Clear List",
                "remove_item": "Remove Item",
                "move_up": "Move Up",
                "move_down": "Move Down",
                "normal": "Normal",
                "loop": "Loop",
                "shuffle": "Shuffle",
                "loop_one": "Loop One",
                "speed": "Speed: {rate}x",
                "reset": "Reset",
                "file": "File: {name}",
                "file_size": "Size: {size}",
                "file_time": "Created: {time}",
                "search_title": "Search Media Files",
                "search_path": "Search Path:",
                "browse": "Browse...",
                "search_btn": "Search",
                "add_selected": "Add Selected",
                "add_all": "Add All",
                "close_search": "Close Search",
                "no_media": "No playable media files detected. Please add supported formats\n\n(Supported: .mp4/.avi/.mkv/.mov/.flv/.wmv/.webm/.3gp/.rmvb/.vob, .mp3, .png/.jpg)\nor check file paths",
                "shortcuts_title": "Keyboard Shortcuts",
                "shortcuts_header": "Shortcut List",
                "shortcuts": [
                    ("Space", "Play/Pause"),
                    ("←", "Previous"),
                    ("→", "Next"),
                    ("↑", "Volume Up"),
                    ("↓", "Volume Down"),
                    ("F", "Toggle Fullscreen"),
                    ("Esc", "Exit Fullscreen"),
                    ("M", "Toggle Mute"),
                    ("+", "Speed Up"),
                    ("-", "Speed Down"),
                    ("0", "Reset Speed"),
                    ("Ctrl+O", "Open File"),
                    ("Ctrl+Shift+O", "Open Folder"),
                    ("Ctrl+F", "Search Files"),
                    ("Ctrl+T", "Toggle Theme"),
                ],
                "about_title": "About/Usage",
                "about_content": """FlowPlay Media Player 5.3

Warning: Do not set speed below 0.4x! May cause lag!
Double-click files in playlist to play!

Version 5.3   ©VLC--Copyright Player-CATS_TEA    All rights reserved

FlowPlay Media Player is a simple player developed with Python and VLC,
designed for video playback, portable and easy to use.

Usage:

Menu "File" > "Open File" (Ctrl+O) to select single media file
Menu "File" > "Open Folder" (Ctrl+Shift+O) to add all media in folder

Supported formats: MP4, MKV, AVI, MOV, FLV, WMV, WEBM, MPG, MPEG, 3GP, RMVB, VOB, MP3, etc.

Play/Pause: Space or Play button, Previous: ← or ⏮ button
Next: → or ⏭ button, Seek: →/← keys (10 seconds per press)

Volume Up: ↑ key, Volume Down: ↓ key, Mute: M key or Volume button

Fullscreen: F key or 🗖 button, Exit Fullscreen: Esc key

Speed Up: + key or + button, Speed Down: - key or - button
Reset Speed: 0 key or Reset button, Speed Range: 0.1x - 4.0x

Clear List: Clear button, Remove Item: Select and click Remove
Reorder: Select and click Move Up/Down, Double-click to play

Click 🔍 or Ctrl+F to open search
Search for media files in folder, add single or multiple files

Ctrl+T or click 🌓 to toggle dark/light theme""",
                "settings_title": "Settings",
                "usb_detection": "USB Device Detection",
                "usb_detection_desc": "Enable automatic detection of USB/Type-C devices. Automatically pops up file browser when USB device is inserted.",
                "playlist_visible": "Show Playlist",
                "playlist_visible_desc": "Show playlist panel when player starts. If disabled, playlist will be hidden by default.",
                "double_click_play": "Double Click Play",
                "double_click_play_desc": "Files in playlist require double-click to play. If disabled, single click will play.",
                "power_memory": "Power Memory",
                "power_memory_desc": "Save playback state when program or computer crashes abnormally, can resume watching when restarting.",
                "use_classic_theme": "Use Classic Theme",
                "use_classic_theme_desc": "Enable classic theme. Will disable DWM and restore classic theme. Requires restart.",
                "enable": "Enable",
                "disable": "Disable",
                "save_settings": "Save Settings",
                "settings_saved": "Settings saved",
                "log_title": "Player Log",
                "log_header": "Log Records",
                "refresh": "Refresh",
                "memory_recovery": "Memory content: Last watched video",
                "time": "Time",
                "recover": "Recover",
                "restart_required": "Restart Application",
                "restart_message": "You need to restart the application to complete DWM and API calls! Restart now?"
            }
        }
        return texts[self.language].get(key, key)

    def load_history(self):
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r') as f:
                    return json.load(f)
            except:
                return []
        return []

    def save_history(self):
        try:
            with open(self.history_file, 'w') as f:
                json.dump(self.play_history, f)
        except Exception as e:
            print(f"保存历史记录失败: {e}")

    def add_to_history(self, file_path):
        if file_path not in self.play_history:
            self.play_history.append(file_path)
            if len(self.play_history) > 100:
                self.play_history = self.play_history[-100:]
            self.save_history()

    def show_history(self):
        history_win = tk.Toplevel(self)
        history_win.title(self.get_text("history_title"))
        history_win.geometry("600x400")
        try:
            history_win.iconbitmap("autoplay_1.ico")
        except:
            pass
        history_win.configure(bg=self.secondary_bg)
        
        header_frame = tk.Frame(history_win, bg=self.tertiary_bg)
        header_frame.pack(fill=tk.X, padx=5, pady=5)
        
        tk.Label(header_frame, text=self.get_text("history_header"), bg=self.tertiary_bg, fg=self.text_color, font=("Microsoft JhengHei", 12, "bold")).pack(side=tk.LEFT, padx=10, pady=5)
        
        clear_btn = tk.Button(header_frame, text=self.get_text("clear_history"), bg=self.button_bg, fg=self.text_color, relief=tk.FLAT, command=self.clear_history)
        clear_btn.pack(side=tk.RIGHT, padx=10)
        
        list_frame = tk.Frame(history_win, bg=self.secondary_bg)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        scroll_y = tk.Scrollbar(list_frame, orient=tk.VERTICAL)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.history_listbox = tk.Listbox(
            list_frame, 
            bg=self.secondary_bg, 
            fg=self.text_color, 
            selectbackground=self.select_bg, 
            selectforeground=self.select_fg,
            yscrollcommand=scroll_y.set,
            font=("Microsoft JhengHei", 10)
        )
        self.history_listbox.pack(fill=tk.BOTH, expand=True)
        scroll_y.config(command=self.history_listbox.yview)
        
        for item in self.play_history:
            self.history_listbox.insert(tk.END, os.path.basename(item))
        
        button_frame = tk.Frame(history_win, bg=self.secondary_bg)
        button_frame.pack(fill=tk.X, padx=10, pady=(5, 10))
        
        add_btn = tk.Button(button_frame, text=self.get_text("add_to_playlist"), bg=self.play_button_bg, fg=self.text_color, relief=tk.FLAT, command=lambda: self.add_history_to_playlist(history_win))
        add_btn.pack(side=tk.LEFT, padx=5)
        
        play_btn = tk.Button(button_frame, text=self.get_text("play_selected"), bg=self.play_button_bg, fg=self.text_color, relief=tk.FLAT, command=lambda: self.play_history_item(history_win))
        play_btn.pack(side=tk.LEFT, padx=5)
        
        close_btn = tk.Button(button_frame, text=self.get_text("close"), bg=self.pause_button_bg, fg=self.text_color, relief=tk.FLAT, command=history_win.destroy)
        close_btn.pack(side=tk.RIGHT, padx=5)

    def add_history_to_playlist(self, window):
        selection = self.history_listbox.curselection()
        if not selection:
            messagebox.showinfo(self.get_text("app_title"), self.get_text("select_file"))
            return
        
        selected_items = [self.play_history[i] for i in selection]
        added = False
        for item in selected_items:
            if os.path.exists(item) and item not in self.playlist:
                self.playlist.append(item)
                added = True
        
        if added:
            self.update_playlist_display()
            if self.current_index == -1 and self.playlist:
                self.current_index = 0
        window.destroy()

    def play_history_item(self, window):
        selection = self.history_listbox.curselection()
        if not selection:
            messagebox.showinfo(self.get_text("app_title"), self.get_text("select_file"))
            return
        
        selected_file = self.play_history[selection[0]]
        if not os.path.exists(selected_file):
            messagebox.showerror(self.get_text("app_title"), self.get_text("file_not_found"))
            return
        
        if selected_file not in self.playlist:
            self.playlist.append(selected_file)
            self.update_playlist_display()
        
        self.current_index = self.playlist.index(selected_file)
        self.play_current()
        window.destroy()

    def clear_history(self):
        self.play_history = []
        self.save_history()
        self.history_listbox.delete(0, tk.END)

    def process_dropped_files(self, files):
        valid_extensions = ['.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', 
                          '.webm', '.mpg', '.mpeg', '.3gp', '.rmvb', '.vob', '.mp3', '.png', '.jpg']
    
        added_files = []
        for file in files:
            if os.path.exists(file):
                ext = os.path.splitext(file)[1].lower()
                if ext in valid_extensions and file not in self.playlist:
                    is_playable, _ = self.check_file_playable(file)
                    if is_playable:
                        self.playlist.append(file)
                        added_files.append(file)
                        self.iconbitmap("player.ico")
                    else:
                        messagebox.showwarning(
                            "警告" if self.language == "zh" else "Warning",
                            f"文件损坏，已经跳过损坏文件，不列入播放列表: {os.path.basename(file)}" if self.language == "zh" 
                            else f"Corrupted files, have skipped corrupted files, not included in the playlist: {os.path.basename(file)}"
                        )
    
        if added_files:
            self.update_playlist_display()
            if self.current_index == -1:
                self.current_index = 0
                self.play_current()
                self.iconbitmap("player.ico")

    def check_file_playable(self, file_path):
        try:
            media = self.vlc_instance.media_new(file_path)
            media.parse_with_options(vlc.MediaParseFlag.local, 1000)
            time.sleep(0.1)
            return True, "File is playable"
        except Exception as e:
            return False, str(e)

    def show_usb_files(self, drive_letter):
        try:
            if not self.winfo_exists():
                return
                
            volume_name = win32api.GetVolumeInformation(drive_letter + "\\")[0]
            if not volume_name:
                volume_name = "Removable Disk" if self.language == "en" else "可移动磁盘"
        except:
            volume_name = "Removable Disk" if self.language == "en" else "可移动磁盘"
        
        try:
            total, free = psutil.disk_usage(drive_letter)
            size_info = f"Total: {total//(1024 * 1024)} MB, Free: {free//(1024 * 1024)} MB" if self.language == "en" else f"总空间: {total//(1024 * 1024)} MB, 可用空间: {free//(1024 * 1024)} MB"
        except:
            size_info = "Size info unavailable" if self.language == "en" else "无法获取储存信息"
        
        try:
            usb_win = tk.Toplevel(self)
            usb_win.title(self.get_text("usb_title").format(volume_name=volume_name))
            usb_win.geometry("700x370")
            try:
                usb_win.iconbitmap("DDORes_2389.ico")
            except:
                pass
            usb_win.configure(bg=self.secondary_bg)
            usb_win.resizable(True, True)
            
            header_frame = tk.Frame(usb_win, bg=self.tertiary_bg)
            header_frame.pack(fill=tk.X, padx=5, pady=5)
            
            tk.Label(header_frame, text=self.get_text("usb_header").format(volume_name=volume_name, drive_letter=drive_letter), 
                    bg=self.tertiary_bg, fg=self.text_color, font=("Microsoft JhengHei", 12, "bold")).pack(side=tk.LEFT, padx=10, pady=5)
            
            tk.Label(header_frame, text=size_info, bg=self.tertiary_bg, 
                    fg=self.secondary_text, font=("Microsoft JhengHei", 9)).pack(side=tk.RIGHT, padx=10, pady=5)
            
            search_frame = tk.Frame(usb_win, bg=self.secondary_bg)
            search_frame.pack(fill=tk.X, padx=10, pady=(0, 5))
            
            self.usb_search_entry = tk.Entry(search_frame, bg=self.tertiary_bg, fg=self.text_color, 
                                            insertbackground="white", width=40)
            self.usb_search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
            
            search_btn = tk.Button(search_frame, text=self.get_text("search"), bg=self.button_bg, fg=self.text_color, relief=tk.FLAT,
                                  command=lambda: self.search_usb_files(drive_letter, usb_win))
            search_btn.pack(side=tk.LEFT)
            
            list_frame = tk.Frame(usb_win, bg=self.secondary_bg)
            list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
            
            scroll_y = tk.Scrollbar(list_frame, orient=tk.VERTICAL)
            scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
            
            self.usb_file_tree = ttk.Treeview(list_frame, columns=("name", "size", "date"), 
                                            yscrollcommand=scroll_y.set, selectmode="extended")
            self.usb_file_tree.heading("#0", text="Path" if self.language == "en" else "路径")
            self.usb_file_tree.heading("name", text="File" if self.language == "en" else "文件名")
            self.usb_file_tree.heading("size", text="Size" if self.language == "en" else "大小")
            self.usb_file_tree.heading("date", text="Modified" if self.language == "en" else "修改日期")
            
            self.usb_file_tree.column("#0", width=200, stretch=tk.NO)
            self.usb_file_tree.column("name", width=150, stretch=tk.YES)
            self.usb_file_tree.column("size", width=80, stretch=tk.NO)
            self.usb_file_tree.column("date", width=120, stretch=tk.NO)
            
            self.usb_file_tree.pack(fill=tk.BOTH, expand=True)
            scroll_y.config(command=self.usb_file_tree.yview)
            
            button_frame = tk.Frame(usb_win, bg=self.secondary_bg)
            button_frame.pack(fill=tk.X, padx=10, pady=(5, 10))
            close_btn = tk.Button(button_frame, text=self.get_text("close"), bg=self.pause_button_bg, 
                                fg=self.text_color, relief=tk.FLAT, command=usb_win.destroy)
            close_btn.pack(side=tk.RIGHT, padx=5)
            
            self.load_usb_files(drive_letter)
            
        except Exception as e:
            print(f"[USB] Error creating USB window: {e}")

    def load_usb_files(self, drive_letter):
        video_extensions = [
            '.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', 
            '.webm', '.mpg', '.mpeg', '.3gp', '.rmvb', '.vob', '.mp3', '.png', '.jpg'
        ]
        
        for root, dirs, files in os.walk(drive_letter):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in video_extensions:
                    full_path = os.path.join(root, file)
                    file_size = os.path.getsize(full_path)
                    mod_time = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(full_path)))
                    
                    parent = self.usb_file_tree.insert("", tk.END, text=root, values=("", "", ""))
                    self.usb_file_tree.insert(parent, tk.END, values=(file, 
                                                                     f"{file_size//1024} KB" if file_size < 1024 * 1024 else f"{file_size//(1024 * 1024)} MB",
                                                                     mod_time))

    def search_usb_files(self, drive_letter, window):
        search_term = self.usb_search_entry.get().lower()
        if not search_term:
            return
            
        for item in self.usb_file_tree.get_children():
            self.usb_file_tree.delete(item)
            
        video_extensions = [
            '.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', 
            '.webm', '.mpg', '.mpeg', '.3gp', '.rmvb', '.vob', '.mp3', '.png', '.jpg'
        ]
        
        for root, dirs, files in os.walk(drive_letter):
            for file in files:
                if search_term in file.lower():
                    ext = os.path.splitext(file)[1].lower()
                    if ext in video_extensions:
                        full_path = os.path.join(root, file)
                        file_size = os.path.getsize(full_path)
                        mod_time = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(full_path)))
                        
                        parent = self.usb_file_tree.insert("", tk.END, text=root, values=("", "", ""))
                        self.usb_file_tree.insert(parent, tk.END, values=(file, 
                                                                         f"{file_size//1024} KB" if file_size < 1024 * 1024 else f"{file_size//(1024 * 1024)} MB",
                                                                         mod_time))

    def add_usb_selected(self, window):
        try:
            selected_items = self.usb_file_tree.selection()
            if not selected_items:
                messagebox.showinfo(self.get_text("app_title"), self.get_text("no_media"))
                return
            
            valid_files = []
            for item in selected_items:
                parent = self.usb_file_tree.parent(item)
                if parent: 
                    file_path = os.path.join(self.usb_file_tree.item(parent, "text"), 
                                        self.usb_file_tree.item(item, "values")[0])
                    if os.path.exists(file_path):
                        valid_files.append(file_path)
                    else:
                        messagebox.showerror('Error',f"文件不存在: {file_path}")
        
            if valid_files:
                for file_path in valid_files:
                    if file_path not in self.playlist:
                        self.playlist.append(file_path)
            
                self.update_playlist_display()
                if self.current_index == -1 and self.playlist:
                    self.current_index = 0
            else:
                messagebox.showwarning("WARNING", "没有有效的文件可添加")
        
            window.destroy()
        except Exception as e:
            print(f"[USB] Error adding selected files: {e}")

    def add_all_usb_files(self, drive_letter, window):
        video_extensions = [
            '.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', 
            '.webm', '.mpg', '.mpeg', '.3gp', '.rmvb', '.vob', '.mp3', '.png', '.jpg'
        ]
        
        for root, dirs, files in os.walk(drive_letter):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in video_extensions:
                    full_path = os.path.join(root, file)
                    if full_path not in self.playlist:
                        self.playlist.append(full_path)
        
        self.update_playlist_display()
        if self.current_index == -1 and self.playlist:
            self.current_index = 0
        window.destroy()

    def configure_theme(self):
        if self.dark_mode:
            self.bg_color = "#121212"
            self.secondary_bg = "#1E1E1E"
            self.tertiary_bg = "#2C2C2C"
            self.button_bg = "#3A3A3A"
            self.play_button_bg = "#4285F4"
            self.pause_button_bg = "#DB4437"
            self.text_color = "#FFFFFF"
            self.secondary_text = "#999999"
            self.select_bg = "#4285F4"
            self.select_fg = "#FFFFFF"
            self.progress_trough = "#3A3A3A"
            self.progress_slider = "#4285F4"
            self.progress_active = "#5C9EFF"
        else:
            self.bg_color = "#F5F5F5"
            self.secondary_bg = "#E0E0E0"
            self.tertiary_bg = "#CCCCCC"
            self.button_bg = "#BDBDBD"
            self.play_button_bg = "#4285F4"
            self.pause_button_bg = "#DB4437"
            self.text_color = "#000000"
            self.secondary_text = "#666666"
            self.select_bg = "#4285F4"
            self.select_fg = "#FFFFFF"
            self.progress_trough = "#D3D3D3"
            self.progress_slider = "#4285F4"
            self.progress_active = "#5C9EFF"

        self.configure(bg=self.bg_color)
        style = ttk.Style()
        style.theme_use('default')
        
        style.configure("Custom.Horizontal.TScale",
            background=self.secondary_bg,
            troughcolor=self.progress_trough,
            troughrelief="flat",
            bordercolor=self.secondary_bg,
            lightcolor=self.secondary_bg,
            darkcolor=self.secondary_bg,
            sliderthickness=15,
            sliderrelief="flat"
        )
        
        style.map("Custom.Horizontal.TScale",
            slidercolor=[("active", self.progress_active),
                        ("!active", self.progress_slider)]
        )

    def toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.configure_theme()
        self.update_theme()
        self.update_all_windows_theme()

    def update_all_windows_theme(self):
        for window_type, window in self.window_instances.items():
            if window is not None and isinstance(window, tk.Toplevel):
                try:
                    self.update_window_theme(window)
                except:
                    pass

    def update_window_theme(self, window):
        window.configure(bg=self.secondary_bg)
        for child in window.winfo_children():
            try:
                if isinstance(child, tk.Frame):
                    child.configure(bg=self.secondary_bg)
                elif isinstance(child, tk.Label):
                    child.configure(bg=self.secondary_bg, fg=self.text_color)
                elif isinstance(child, tk.Button):
                    child.configure(bg=self.button_bg, fg=self.text_color)
                elif isinstance(child, tk.Entry):
                    child.configure(bg=self.tertiary_bg, fg=self.text_color, insertbackground="white")
                elif isinstance(child, scrolledtext.ScrolledText):
                    child.configure(bg=self.secondary_bg, fg=self.text_color, insertbackground="white")
                elif isinstance(child, tk.Listbox):
                    child.configure(bg=self.secondary_bg, fg=self.text_color, selectbackground=self.select_bg, selectforeground=self.select_fg)
                elif isinstance(child, ttk.Treeview):
                    style = ttk.Style()
                    style.configure("Treeview",
                        background=self.secondary_bg,
                        foreground=self.text_color,
                        fieldbackground=self.secondary_bg
                    )
                    style.configure("Treeview.Heading",
                        background=self.tertiary_bg,
                        foreground=self.text_color
                    )
                elif isinstance(child, tk.Checkbutton):
                    child.configure(bg=self.secondary_bg, fg=self.text_color, selectcolor=self.button_bg)
                elif isinstance(child, tk.Radiobutton):
                    child.configure(bg=self.secondary_bg, fg=self.text_color, selectcolor=self.button_bg)
                elif isinstance(child, tk.Text):
                    child.configure(bg=self.secondary_bg, fg=self.text_color, insertbackground="white")
                elif isinstance(child, ttk.Scrollbar):
                    child.configure(background=self.button_bg)
            except:
                pass
                
        style = ttk.Style()
        style.configure("Treeview",
            background=self.secondary_bg,
            foreground=self.text_color,
            fieldbackground=self.secondary_bg
        )
        style.configure("Treeview.Heading",
            background=self.tertiary_bg,
            foreground=self.text_color
        )
        style.configure("Vertical.TScrollbar",
            background=self.button_bg,
            troughcolor=self.tertiary_bg
        )

    def update_theme(self):
        self.configure(bg=self.bg_color)
        
        menubar = self.nametowidget(self.config("menu")[-1])
        menubar.configure(bg=self.secondary_bg, fg=self.text_color)
        for item in menubar.winfo_children():
            if isinstance(item, tk.Menu):
                item.configure(bg=self.secondary_bg, fg=self.text_color, selectcolor=self.select_bg)
        
        self.playlist_frame.configure(bg=self.secondary_bg)
        self.playlist_title.configure(bg=self.tertiary_bg, fg=self.text_color)
        self.playlist_buttons.configure(bg=self.tertiary_bg)
        self.play_mode_frame.configure(bg=self.tertiary_bg)
        self.speed_frame.configure(bg=self.tertiary_bg)
        self.control_frame.configure(bg=self.secondary_bg)
        self.progress_frame.configure(bg=self.secondary_bg)
        self.buttons_frame.configure(bg=self.secondary_bg)
        self.volume_frame.configure(bg=self.secondary_bg)
        self.play_controls_frame.configure(bg=self.secondary_bg)
        self.file_info_frame.configure(bg=self.secondary_bg)
        
        self.playlist_box.configure(bg=self.secondary_bg, fg=self.text_color, 
                                 selectbackground=self.select_bg, selectforeground=self.select_fg)
        
        self.file_name_label.configure(bg=self.secondary_bg, fg=self.text_color)
        self.file_size_label.configure(bg=self.secondary_bg, fg=self.secondary_text)
        self.file_time_label.configure(bg=self.secondary_bg, fg=self.secondary_text)
        
        for btn in [self.clear_btn, self.remove_btn, self.move_up_btn, self.move_down_btn,
                   self.mode_normal_btn, self.mode_loop_btn, self.mode_shuffle_btn, self.mode_loop_one_btn,
                   self.speed_down_btn, self.speed_reset_btn, self.speed_up_btn, self.volume_btn,
                   self.prev_btn, self.play_btn, self.next_btn, self.search_btn, self.fullscreen_btn,
                   self.theme_btn]:
            try:
                btn.configure(bg=self.button_bg, fg=self.text_color, relief=tk.FLAT)
            except:
                pass
        
        self.play_btn.config(bg=self.pause_button_bg if self.is_playing else self.play_button_bg)
        
        if self.play_mode == PlayMode.NORMAL:
            self.mode_normal_btn.config(bg=self.play_button_bg, fg=self.select_fg)
            self.mode_loop_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_shuffle_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_loop_one_btn.config(bg=self.button_bg, fg=self.text_color)
        elif self.play_mode == PlayMode.LOOP:
            self.mode_normal_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_loop_btn.config(bg=self.play_button_bg, fg=self.select_fg)
            self.mode_shuffle_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_loop_one_btn.config(bg=self.button_bg, fg=self.text_color)
        elif self.play_mode == PlayMode.SHUFFLE:
            self.mode_normal_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_loop_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_shuffle_btn.config(bg=self.play_button_bg, fg=self.select_fg)
            self.mode_loop_one_btn.config(bg=self.button_bg, fg=self.text_color)
        elif self.play_mode == PlayMode.LOOP_ONE:
            self.mode_normal_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_loop_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_shuffle_btn.config(bg=self.button_bg, fg=self.text_color)
            self.mode_loop_one_btn.config(bg=self.play_button_bg, fg=self.select_fg)
        
        for label in [self.time_label, self.duration_label, self.speed_label]:
            label.configure(bg=self.secondary_bg, fg=self.secondary_text)
            
        for i in range(self.playlist_box.size()):
            if i % 2 == 0:
                self.playlist_box.itemconfig(i, {'bg': self.secondary_bg, 'fg': self.text_color})
            else:
                self.playlist_box.itemconfig(i, {'bg': self.tertiary_bg, 'fg': self.text_color})
                
        if self.status_indicator:
            self.status_indicator.configure(bg=self.secondary_bg)
            self.update_status_indicator()

    def create_menu(self):
        self.menubar = Menu(self, bg=self.secondary_bg, fg=self.text_color, font=("Segoe UI", 10))
        self.config(menu=self.menubar)
        
        file_menu = Menu(self.menubar, tearoff=0, bg=self.secondary_bg, fg=self.text_color)
        file_menu.add_command(label="打开文件/Open" if self.language == "zh" else "Open File", command=self.open_file)
        file_menu.add_command(label="打开文件夹/Folder" if self.language == "zh" else "Open Folder", command=self.open_folder)
        file_menu.add_separator()
        file_menu.add_command(label="搜索文件/Search" if self.language == "zh" else "Search Files", command=self.create_search_window)
        file_menu.add_command(label="历史记录/History" if self.language == "zh" else "History", command=self.show_history)
        self.menubar.add_cascade(label="文件/File" if self.language == "zh" else "File", menu=file_menu)
        
        play_menu = Menu(self.menubar, tearoff=0, bg=self.secondary_bg, fg=self.text_color)
        play_menu.add_command(label="播放/暂停-Play/pause" if self.language == "zh" else "Play/Pause", command=self.toggle_play, accelerator="空格")
        play_menu.add_separator()
        play_menu.add_radiobutton(label="顺序播放/Play sequentially" if self.language == "zh" else "Normal", command=lambda: self.set_play_mode(PlayMode.NORMAL))
        play_menu.add_radiobutton(label="循环列表/Loop" if self.language == "zh" else "Loop", command=lambda: self.set_play_mode(PlayMode.LOOP))
        play_menu.add_radiobutton(label="随机播放/Shuffle" if self.language == "zh" else "Shuffle", command=lambda: self.set_play_mode(PlayMode.SHUFFLE))
        play_menu.add_radiobutton(label="视频循环/Single loop" if self.language == "zh" else "Loop One", command=lambda: self.set_play_mode(PlayMode.LOOP_ONE))
        play_menu.add_separator()
        play_menu.add_command(label="增加速度/Increase speed (+)" if self.language == "zh" else "Speed Up (+)", command=self.increase_speed)
        play_menu.add_command(label="降低速度/Reduce speed (-)" if self.language == "zh" else "Speed Down (-)", command=self.decrease_speed)
        play_menu.add_command(label="重置速度/Reset speed (0)" if self.language == "zh" else "Reset Speed (0)", command=self.reset_speed)
        self.menubar.add_cascade(label="操作/Operation" if self.language == "zh" else "Play", menu=play_menu)
        
        settings_menu = Menu(self.menubar, tearoff=0, bg=self.secondary_bg, fg=self.text_color)
        settings_menu.add_command(label="设置/Settings" if self.language == "zh" else "Settings", command=self.show_settings)
        self.menubar.add_cascade(label="设置/Settings" if self.language == "zh" else "Settings", menu=settings_menu)
        
        view_menu = Menu(self.menubar, tearoff=0, bg=self.secondary_bg, fg=self.text_color)
        view_menu.add_command(label="全屏/Full screen"if self.language == "zh" else "Fullscreen", command=self.toggle_fullscreen, accelerator="F")
        view_menu.add_separator()
        view_menu.add_checkbutton(label="显示播放列表/Display playlists" if self.language == "zh" else "Show Playlist", variable=tk.BooleanVar(value=True), command=self.toggle_playlist)
        view_menu.add_command(label="切换主题/Switch themes" if self.language == "zh" else "Toggle Theme", command=self.toggle_theme, accelerator="Ctrl+T")
        view_menu.add_separator()
        lang_menu = Menu(view_menu, tearoff=0, bg=self.secondary_bg, fg=self.text_color)
        lang_menu.add_command(label="中文", command=lambda: self.set_language("zh"))
        lang_menu.add_command(label="English", command=lambda: self.set_language("en"))
        view_menu.add_cascade(label="语言/language" if self.language == "zh" else "Language", menu=lang_menu)
        self.menubar.add_cascade(label="视图/View" if self.language == "zh" else "View", menu=view_menu)
        
        log_menu = Menu(self.menubar, tearoff=0, bg=self.secondary_bg, fg=self.text_color)
        log_menu.add_command(label="查看日志/View Log" if self.language == "zh" else "View Log", command=self.show_log_window)
        self.menubar.add_cascade(label="日志/Log" if self.language == "zh" else "Log", menu=log_menu)
        
        help_menu = Menu(self.menubar, tearoff=0, bg=self.secondary_bg, fg=self.text_color)
        help_menu.add_command(label="快捷键/shortcut key" if self.language == "zh" else "Shortcuts", command=self.show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="关于/使用说明-About/Instructions for Use" if self.language == "zh" else "About/Usage", command=self.show_about)
        self.menubar.add_cascade(label="帮助/Help" if self.language == "zh" else "Help", menu=help_menu)

    def show_settings(self):
        if not self.manage_window_instance('settings', None):
            return
            
        settings_win = tk.Toplevel(self)
        settings_win.title(self.get_text("settings_title"))
        settings_win.geometry("500x600")
        settings_win.configure(bg=self.secondary_bg)
        settings_win.resizable(False, False)
        try:
            settings_win.iconbitmap("Settings.ico")
        except:
            pass
        
        def on_settings_close():
            self.remove_window_instance('settings', settings_win)
            settings_win.destroy()
        
        settings_win.protocol("WM_DELETE_WINDOW", on_settings_close)
        if not self.manage_window_instance('settings', settings_win):
            settings_win.destroy()
            return
        
        usb_frame = tk.Frame(settings_win, bg=self.secondary_bg)
        usb_frame.pack(fill=tk.X, padx=20, pady=15)
        
        usb_header = tk.Frame(usb_frame, bg=self.secondary_bg)
        usb_header.pack(fill=tk.X)
        
        tk.Label(usb_header, text=self.get_text("usb_detection"), bg=self.secondary_bg, 
                fg=self.text_color, font=("Microsoft YaHei", 12, "bold")).pack(side=tk.LEFT)
        
        self.usb_var = tk.BooleanVar(value=self.usb_detection_enabled)
        usb_switch = tk.Checkbutton(usb_header, variable=self.usb_var, bg=self.secondary_bg, 
                                   fg=self.text_color, selectcolor=self.button_bg,
                                   command=self.toggle_usb_detection)
        usb_switch.pack(side=tk.RIGHT)
        
        tk.Label(usb_frame, text=self.get_text("usb_detection_desc"), bg=self.secondary_bg, 
                fg=self.secondary_text, font=("Microsoft YaHei", 9), wraplength=460, justify=tk.LEFT).pack(fill=tk.X, pady=(5, 0))
    
        playlist_frame = tk.Frame(settings_win, bg=self.secondary_bg)
        playlist_frame.pack(fill=tk.X, padx=20, pady=15)
        
        playlist_header = tk.Frame(playlist_frame, bg=self.secondary_bg)
        playlist_header.pack(fill=tk.X)
        
        tk.Label(playlist_header, text=self.get_text("playlist_visible"), bg=self.secondary_bg, 
                fg=self.text_color, font=("Microsoft YaHei", 12, "bold")).pack(side=tk.LEFT)
        
        self.playlist_var = tk.BooleanVar(value=self.playlist_visible)
        playlist_switch = tk.Checkbutton(playlist_header, variable=self.playlist_var, bg=self.secondary_bg, 
                                        fg=self.text_color, selectcolor=self.button_bg,
                                        command=self.toggle_playlist_visibility)
        playlist_switch.pack(side=tk.RIGHT)
        
        tk.Label(playlist_frame, text=self.get_text("playlist_visible_desc"), bg=self.secondary_bg, 
                fg=self.secondary_text, font=("Microsoft YaHei", 9), wraplength=460, justify=tk.LEFT).pack(fill=tk.X, pady=(5, 0))
        
        click_frame = tk.Frame(settings_win, bg=self.secondary_bg)
        click_frame.pack(fill=tk.X, padx=20, pady=15)
        
        click_header = tk.Frame(click_frame, bg=self.secondary_bg)
        click_header.pack(fill=tk.X)
        
        tk.Label(click_header, text=self.get_text("double_click_play"), bg=self.secondary_bg, 
                fg=self.text_color, font=("Microsoft YaHei", 12, "bold")).pack(side=tk.LEFT)
        
        self.click_var = tk.BooleanVar(value=self.double_click_play)
        click_switch = tk.Checkbutton(click_header, variable=self.click_var, bg=self.secondary_bg, 
                                     fg=self.text_color, selectcolor=self.button_bg,
                                     command=self.toggle_click_mode)
        click_switch.pack(side=tk.RIGHT)
        
        tk.Label(click_frame, text=self.get_text("double_click_play_desc"), bg=self.secondary_bg, 
                fg=self.secondary_text, font=("Microsoft YaHei", 9), wraplength=460, justify=tk.LEFT).pack(fill=tk.X, pady=(5, 0))
        
        memory_frame = tk.Frame(settings_win, bg=self.secondary_bg)
        memory_frame.pack(fill=tk.X, padx=20, pady=15)
        
        memory_header = tk.Frame(memory_frame, bg=self.secondary_bg)
        memory_header.pack(fill=tk.X)
        
        tk.Label(memory_header, text=self.get_text("power_memory"), bg=self.secondary_bg, 
                fg=self.text_color, font=("Microsoft YaHei", 12, "bold")).pack(side=tk.LEFT)
        
        self.memory_var = tk.BooleanVar(value=self.power_memory)
        memory_switch = tk.Checkbutton(memory_header, variable=self.memory_var, bg=self.secondary_bg, 
                                      fg=self.text_color, selectcolor=self.button_bg,
                                      command=self.toggle_power_memory)
        memory_switch.pack(side=tk.RIGHT)
        
        tk.Label(memory_frame, text=self.get_text("power_memory_desc"), bg=self.secondary_bg, 
                fg=self.secondary_text, font=("Microsoft YaHei", 9), wraplength=460, justify=tk.LEFT).pack(fill=tk.X, pady=(5, 0))
        
        classic_frame = tk.Frame(settings_win, bg=self.secondary_bg)
        classic_frame.pack(fill=tk.X, padx=20, pady=15)
        
        classic_header = tk.Frame(classic_frame, bg=self.secondary_bg)
        classic_header.pack(fill=tk.X)
        
        tk.Label(classic_header, text=self.get_text("use_classic_theme"), bg=self.secondary_bg, 
                fg=self.text_color, font=("Microsoft YaHei", 12, "bold")).pack(side=tk.LEFT)
        
        self.classic_var = tk.BooleanVar(value=self.use_classic_theme)
        classic_switch = tk.Checkbutton(classic_header, variable=self.classic_var, bg=self.secondary_bg, 
                                       fg=self.text_color, selectcolor=self.button_bg,
                                       command=self.toggle_classic_theme)
        classic_switch.pack(side=tk.RIGHT)
        
        tk.Label(classic_frame, text=self.get_text("use_classic_theme_desc"), bg=self.secondary_bg, 
                fg=self.secondary_text, font=("Microsoft YaHei", 9), wraplength=460, justify=tk.LEFT).pack(fill=tk.X, pady=(5, 0))
        
        button_frame = tk.Frame(settings_win, bg=self.secondary_bg)
        button_frame.pack(fill=tk.X, padx=20, pady=20)
        
        def save_and_close():
            self.usb_detection_enabled = self.usb_var.get()
            self.playlist_visible = self.playlist_var.get()
            self.double_click_play = self.click_var.get()
            self.power_memory = self.memory_var.get()
            
            classic_changed = (self.use_classic_theme != self.classic_var.get())
            self.use_classic_theme = self.classic_var.get()
            
            self.update_settings()
            
            if classic_changed:
                if messagebox.askokcancel(self.get_text("restart_required"), self.get_text("restart_message"), parent=settings_win):
                    self.restart_application()
                else:
                    self.update_settings()
                    messagebox.showinfo(self.get_text("settings_title"), self.get_text("settings_saved"), parent=settings_win)
            else:
                messagebox.showinfo(self.get_text("settings_title"), self.get_text("settings_saved"), parent=settings_win)
            
            on_settings_close()
        
        save_btn = tk.Button(button_frame, text=self.get_text("save_settings"), bg=self.play_button_bg, 
                           fg=self.text_color, font=("Microsoft YaHei", 10), width=12,
                           relief=tk.FLAT, command=save_and_close)
        save_btn.pack(side=tk.RIGHT, padx=10)
        
        close_btn = tk.Button(button_frame, text=self.get_text("close"), bg=self.button_bg, 
                            fg=self.text_color, font=("Microsoft YaHei", 10), width=12,
                            relief=tk.FLAT, command=on_settings_close)
        close_btn.pack(side=tk.RIGHT, padx=5)

    def restart_application(self):
        python = sys.executable
        os.execl(python, python, *sys.argv)

    def toggle_usb_detection(self):
        self.usb_detection_enabled = self.usb_var.get()
        if self.usb_detection_enabled and not self.usb_check_running:
            self.start_usb_detection()
        elif not self.usb_detection_enabled:
            self.usb_check_running = False

    def toggle_playlist_visibility(self):
        self.playlist_visible = self.playlist_var.get()
        if not self.playlist_visible:
            self.paned.forget(self.playlist_frame)
        else:
            self.paned.add(self.playlist_frame, weight=1)

    def toggle_click_mode(self):
        self.double_click_play = self.click_var.get()
        if self.double_click_play:
            self.playlist_box.bind("<Button-1>", lambda e: None)
            self.playlist_box.bind("<Double-1>", self.play_selected)
        else:
            self.playlist_box.unbind("<Double-1>")
            self.playlist_box.bind("<Button-1>", lambda e: self.safe_after(100, self.play_selected))

    def toggle_power_memory(self):
        self.power_memory = self.memory_var.get()

    def toggle_classic_theme(self):
        self.use_classic_theme = self.classic_var.get()

    def set_language(self, lang):
        self.language = lang
        self.title(self.get_text("app_title"))
        self.update_ui_text()
        self.update_menu_colors()
        
    def update_menu_colors(self):
        self.menubar.configure(bg=self.secondary_bg, fg=self.text_color)
        for child in self.menubar.winfo_children():
            if isinstance(child, tk.Menu):
                child.configure(bg=self.secondary_bg, fg=self.text_color, selectcolor=self.select_bg)
                for i in range(child.index(tk.END) + 1):
                    try:
                        if child.type(i) == "cascade":
                            submenu = child.nametowidget(child.entrycget(i, "menu"))
                            if submenu:
                                submenu.configure(bg=self.secondary_bg, fg=self.text_color, selectcolor=self.select_bg)
                    except:
                        pass

    def update_ui_text(self):
        self.playlist_title.config(text=self.get_text("playlist_title"))
        self.clear_btn.config(text=self.get_text("clear_list"))
        self.remove_btn.config(text=self.get_text("remove_item"))
        self.move_up_btn.config(text=self.get_text("move_up"))
        self.move_down_btn.config(text=self.get_text("move_down"))
        self.mode_normal_btn.config(text=self.get_text("normal"))
        self.mode_loop_btn.config(text=self.get_text("loop"))
        self.mode_shuffle_btn.config(text=self.get_text("shuffle"))
        self.mode_loop_one_btn.config(text=self.get_text("loop_one"))
        self.speed_label.config(text=self.get_text("speed").format(rate=self.playback_rate))
        self.speed_reset_btn.config(text=self.get_text("reset"))
        
        if self.current_file and os.path.exists(self.current_file):
            file_name = os.path.basename(self.current_file)
            file_size = os.path.getsize(self.current_file)
            file_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getctime(self.current_file)))
            
            size_mb = file_size / (1024 * 1024)
            if size_mb < 1:
                size_text = f"{file_size/1024:.1f} KB"
            else:
                size_text = f"{size_mb:.1f} MB"
            
            self.file_name_label.config(text=self.get_text("file").format(name=file_name[:100] + '...' if len(file_name) > 100 else file_name))
            self.file_size_label.config(text=self.get_text("file_size").format(size=size_text))
            self.file_time_label.config(text=self.get_text("file_time").format(time=file_time))
        else:
            self.file_name_label.config(text=self.get_text("file").format(name="-"))
            self.file_size_label.config(text=self.get_text("file_size").format(size="-"))
            self.file_time_label.config(text=self.get_text("file_time").format(time="-"))
        
        if self.current_file:
            file_name = os.path.basename(self.current_file)
            self.title(f"FlowPlay Media Player 5.3 - {'zh-CN/en-US' if self.language == 'zh-CN/en-US' else 'zh-CN/en-US'} - {file_name}")
        else:
            self.title(self.get_text("app_title"))

    def create_widgets(self):
        self.paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        self.paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.video_frame = tk.Frame(self.paned, bg="#2A2A2A")
        self.paned.add(self.video_frame, weight=15)
        
        self.playlist_frame = tk.Frame(self.paned, bg=self.secondary_bg)
        if self.playlist_visible:
            self.paned.add(self.playlist_frame, weight=1)
        
        self.playlist_title = tk.Label(self.playlist_frame, text=self.get_text("playlist_title"), bg=self.tertiary_bg, fg=self.text_color, font=("Microsoft JhengHei", 12, "bold"), padx=10, pady=5)
        self.playlist_title.pack(fill=tk.X)
        
        self.playlist_buttons = tk.Frame(self.playlist_frame, bg=self.tertiary_bg)
        self.playlist_buttons.pack(fill=tk.X, padx=5, pady=5)
        
        self.clear_btn = tk.Button(self.playlist_buttons, text=self.get_text("clear_list"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=7, command=self.clear_playlist, relief=tk.FLAT)
        self.clear_btn.pack(side=tk.LEFT, padx=2)
        
        self.remove_btn = tk.Button(self.playlist_buttons, text=self.get_text("remove_item"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=7, command=self.remove_from_playlist, relief=tk.FLAT)
        self.remove_btn.pack(side=tk.LEFT, padx=2)
        
        self.move_up_btn = tk.Button(self.playlist_buttons, text=self.get_text("move_up"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=7, command=self.move_up, relief=tk.FLAT)
        self.move_up_btn.pack(side=tk.LEFT, padx=2)
        
        self.move_down_btn = tk.Button(self.playlist_buttons, text=self.get_text("move_down"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=7, command=self.move_down, relief=tk.FLAT)
        self.move_down_btn.pack(side=tk.LEFT, padx=2)
        
        self.playlist_box = tk.Listbox(self.playlist_frame, bg=self.secondary_bg, fg=self.text_color, 
                                      selectbackground=self.select_bg, selectforeground=self.select_fg, 
                                      font=("Microsoft JhengHei", 10), activestyle="none", bd=0, 
                                      highlightthickness=0, height=20)
        self.playlist_box.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        if self.double_click_play:
            self.playlist_box.bind("<Double-1>", self.play_selected)
        else:
            self.playlist_box.bind("<Button-1>", lambda e: self.safe_after(100, self.play_selected))
        
        self.play_mode_frame = tk.Frame(self.playlist_frame, bg=self.tertiary_bg)
        self.play_mode_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.mode_normal_btn = tk.Button(self.play_mode_frame, text=self.get_text("normal"), bg=self.play_button_bg, fg=self.select_fg, font=("Segoe UI", 8), width=7, command=lambda: self.set_play_mode(PlayMode.NORMAL), relief=tk.FLAT)
        self.mode_normal_btn.pack(side=tk.LEFT, padx=2)
        
        self.mode_loop_btn = tk.Button(self.play_mode_frame, text=self.get_text("loop"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=7, command=lambda: self.set_play_mode(PlayMode.LOOP), relief=tk.FLAT)
        self.mode_loop_btn.pack(side=tk.LEFT, padx=2)
        
        self.mode_shuffle_btn = tk.Button(self.play_mode_frame, text=self.get_text("shuffle"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=7, command=lambda: self.set_play_mode(PlayMode.SHUFFLE), relief=tk.FLAT)
        self.mode_shuffle_btn.pack(side=tk.LEFT, padx=2)
        
        self.mode_loop_one_btn = tk.Button(self.play_mode_frame, text=self.get_text("loop_one"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=7, command=lambda: self.set_play_mode(PlayMode.LOOP_ONE), relief=tk.FLAT)
        self.mode_loop_one_btn.pack(side=tk.LEFT, padx=2)
        
        self.speed_frame = tk.Frame(self.playlist_frame, bg=self.tertiary_bg)
        self.speed_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.speed_label = tk.Label(self.speed_frame, text=self.get_text("speed").format(rate=self.playback_rate), bg=self.tertiary_bg, fg=self.secondary_text, font=("Segoe UI", 8))
        self.speed_label.pack(side=tk.LEFT, padx=5)
        
        self.speed_down_btn = tk.Button(self.speed_frame, text="-", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=3, command=self.decrease_speed, relief=tk.FLAT)
        self.speed_down_btn.pack(side=tk.LEFT, padx=2)
        
        self.speed_reset_btn = tk.Button(self.speed_frame, text=self.get_text("reset"), bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=5, command=self.reset_speed, relief=tk.FLAT)
        self.speed_reset_btn.pack(side=tk.LEFT, padx=2)
        
        self.speed_up_btn = tk.Button(self.speed_frame, text="+", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 8), width=3, command=self.increase_speed, relief=tk.FLAT)
        self.speed_up_btn.pack(side=tk.LEFT, padx=2)
        
        self.control_frame = tk.Frame(self, bg=self.secondary_bg, height=100)
        self.control_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=5, pady=5)
        self.control_frame.pack_propagate(False)
        
        self.progress_frame = tk.Frame(self.control_frame, bg=self.secondary_bg)
        self.progress_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.time_label = tk.Label(self.progress_frame, text="00:00:00", bg=self.secondary_bg, fg=self.secondary_text, font=("Segoe UI", 9))
        self.time_label.pack(side=tk.LEFT, padx=(0, 10))
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Scale(
            self.progress_frame, 
            style="Custom.Horizontal.TScale",
            variable=self.progress_var, 
            from_=0, 
            to=100, 
            orient=tk.HORIZONTAL, 
            command=lambda e: self.set_progress()
        )
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.progress_bar.bind("<Button-1>", self.on_progress_click)
        
        self.duration_label = tk.Label(self.progress_frame, text="00:00:00", bg=self.secondary_bg, fg=self.secondary_text, font=("Segoe UI", 9))
        self.duration_label.pack(side=tk.LEFT, padx=(10, 0))
        
        self.buttons_frame = tk.Frame(self.control_frame, bg=self.secondary_bg)
        self.buttons_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.volume_frame = tk.Frame(self.buttons_frame, bg=self.secondary_bg)
        self.volume_frame.pack(side=tk.LEFT, padx=(0, 20))
        
        self.volume_var = tk.IntVar(value=100)
        self.volume_scale = ttk.Scale(
            self.volume_frame, 
            style="Custom.Horizontal.TScale",
            variable=self.volume_var, 
            from_=0, 
            to=100, 
            orient=tk.HORIZONTAL, 
            length=100, 
            command=self.set_volume
        )
        self.volume_scale.pack(side=tk.RIGHT, padx=(5, 0))
        
        self.volume_btn = tk.Button(self.volume_frame, text="🔊", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 12), width=2, height=1, relief=tk.FLAT, command=self.toggle_mute)
        self.volume_btn.pack(side=tk.LEFT)
        
        self.play_controls_frame = tk.Frame(self.buttons_frame, bg=self.secondary_bg)
        self.play_controls_frame.pack(side=tk.LEFT)
        
        self.prev_btn = tk.Button(self.play_controls_frame, text="⏮", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 14), width=3, height=1, relief=tk.FLAT, command=self.play_previous)
        self.prev_btn.pack(side=tk.LEFT, padx=2)
        
        self.play_btn = tk.Button(self.play_controls_frame, text="▶", bg=self.play_button_bg, fg=self.text_color, font=("Segoe UI", 14), width=3, height=1, relief=tk.FLAT, command=self.toggle_play)
        self.play_btn.pack(side=tk.LEFT, padx=2)
        
        self.next_btn = tk.Button(self.play_controls_frame, text="⏭", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 14), width=3, height=1, relief=tk.FLAT, command=self.play_next)
        self.next_btn.pack(side=tk.LEFT, padx=2)
        
        self.file_info_frame = tk.Frame(self.buttons_frame, bg=self.secondary_bg)
        self.file_info_frame.pack(side=tk.LEFT, padx=10)
        
        self.file_name_label = tk.Label(self.file_info_frame, text=self.get_text("file").format(name="- "), bg=self.secondary_bg, fg=self.text_color, font=("Microsoft JhengHei", 9))
        self.file_name_label.pack(anchor="w")
        
        self.file_size_label = tk.Label(self.file_info_frame, text=self.get_text("file_size").format(size="-"), bg=self.secondary_bg, fg=self.secondary_text, font=("Microsoft JhengHei", 8))
        self.file_size_label.pack(anchor="w")
        
        self.file_time_label = tk.Label(self.file_info_frame, text=self.get_text("file_time").format(time="-"), bg=self.secondary_bg, fg=self.secondary_text, font=("Microsoft JhengHei", 8))
        self.file_time_label.pack(anchor="w")
        
        self.status_indicator_frame = tk.Frame(self.buttons_frame, bg=self.secondary_bg)
        self.status_indicator_frame.pack(side=tk.RIGHT, padx=(0, 10))
        
        self.status_indicator = tk.Canvas(self.status_indicator_frame, width=20, height=20, bg=self.secondary_bg, highlightthickness=0)
        self.status_indicator.pack()
        self.update_status_indicator()
        
        self.theme_btn = tk.Button(self.buttons_frame, text="🌓", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 12), width=3, height=1, relief=tk.FLAT, command=self.toggle_theme)
        self.theme_btn.pack(side=tk.RIGHT, padx=2)
        
        self.search_btn = tk.Button(self.buttons_frame, text="🔍", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 12), width=3, height=1, relief=tk.FLAT, command=self.create_search_window)
        self.search_btn.pack(side=tk.RIGHT, padx=2)
        
        self.fullscreen_btn = tk.Button(self.buttons_frame, text="🗖", bg=self.button_bg, fg=self.text_color, font=("Segoe UI", 12), width=3, height=1, relief=tk.FLAT, command=self.toggle_fullscreen)
        self.fullscreen_btn.pack(side=tk.RIGHT, padx=2)

    def update_status_indicator(self):
        if not self.playlist:
            self.status_color = "yellow"
        elif self.is_playing:
            self.status_color = "green"
        else:
            self.status_color = "red"
        
        self.status_indicator.delete("all")
        self.status_indicator.create_rectangle(2, 2, 18, 18, fill=self.status_color, outline="")
        self.safe_after(500, self.update_status_indicator)

    def on_progress_click(self, event):
        if not self.playlist or self.player.get_length() <= 0:
            return
        width = self.progress_bar.winfo_width()
        if width <= 0:
            return
            
        click_x = event.x
        progress = (click_x / width) * 100
        self.progress_var.set(progress)
        duration = self.player.get_length()
        new_time = int((progress / 100) * duration)
        self.player.set_time(new_time)
 
        current_time = new_time // 1000
        self.time_label.config(text=time.strftime("%H:%M:%S", time.gmtime(current_time)))

    def update_file_info(self):
        if self.current_file and os.path.exists(self.current_file):
            file_name = os.path.basename(self.current_file)
            file_size = os.path.getsize(self.current_file)
            file_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getctime(self.current_file)))
            
            size_mb = file_size / (1024 * 1024)
            if size_mb < 1:
                size_text = f"{file_size/1024:.1f} KB"
            else:
                size_text = f"{size_mb:.1f} MB"
            
            self.file_name_label.config(text=self.get_text("file").format(name=file_name[:100] + '...' if len(file_name) > 100 else file_name))
            self.file_size_label.config(text=self.get_text("file_size").format(size=size_text))
            self.file_time_label.config(text=self.get_text("file_time").format(time=file_time))
        else:
            self.file_name_label.config(text=self.get_text("file").format(name="-"))
            self.file_size_label.config(text=self.get_text("file_size").format(size="-"))
            self.file_time_label.config(text=self.get_text("file_time").format(time="-"))

    def bind_shortcuts(self):
        self.bind("<space>", lambda e: self.toggle_play())
        self.bind("<Left>", lambda e: self.seek_backward())
        self.bind("<Right>", lambda e: self.seek_forward())
        self.bind("<Up>", lambda e: self.volume_up())
        self.bind("<Down>", lambda e: self.volume_down())
        self.bind("<Escape>", lambda e: self.exit_fullscreen())
        self.bind("<f>", lambda e: self.toggle_fullscreen())
        self.bind("<m>", lambda e: self.toggle_mute())
        self.bind("<o>", lambda e: self.toggle_mute())
        self.bind("<KeyPress-plus>", lambda e: self.increase_speed())
        self.bind("<KeyPress-minus>", lambda e: self.decrease_speed())
        self.bind("<KeyPress-0>", lambda e: self.reset_speed())
        self.bind("<Control-f>", lambda e: self.create_search_window())
        self.bind("<Control-F>", lambda e: self.create_search_window())
        self.bind("<Control-t>", lambda e: self.toggle_theme())
        self.bind("<Control-T>", lambda e: self.toggle_theme())
        self.bind("<Control-l>", lambda e: self.set_language("zh" if self.language == "en" else "en"))
        self.bind("<Control-L>", lambda e: self.set_language("zh" if self.language == "en" else "en"))

    def create_search_window(self):
        if not self.manage_window_instance('search', None):
            return
            
        search_win = tk.Toplevel(self)
        search_win.title(self.get_text("search_title"))
        search_win.geometry("800x450")
        try:
            search_win.iconbitmap("ieframe_111.ico")
        except:
            pass
        search_win.configure(bg=self.secondary_bg)
        search_win.resizable(True, True)
        def on_search_close():
            self.remove_window_instance('search', search_win)
            search_win.destroy()
        
        search_win.protocol("WM_DELETE_WINDOW", on_search_close)
        if not self.manage_window_instance('search', search_win):
            search_win.destroy()
            return
        
        search_frame = tk.Frame(search_win, bg=self.secondary_bg)
        search_frame.pack(fill=tk.X, padx=10, pady=10)
        
        tk.Label(search_frame, text=self.get_text("search_path"), bg=self.secondary_bg, fg=self.text_color).pack(side=tk.LEFT, padx=(0, 10))
        
        search_entry = tk.Entry(search_frame, width=50, bg=self.tertiary_bg, fg=self.text_color, insertbackground="white")
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        browse_btn = tk.Button(search_frame, text=self.get_text("browse"), bg=self.button_bg, fg=self.text_color, relief=tk.FLAT,
                              command=lambda: self.browse_for_search(search_entry, search_win))
        browse_btn.pack(side=tk.LEFT)
        
        search_btn = tk.Button(search_frame, text=self.get_text("search_btn"), bg=self.play_button_bg, fg=self.text_color, relief=tk.FLAT,
                              command=lambda: self.perform_search(search_entry, result_text, search_win))
        search_btn.pack(side=tk.LEFT, padx=(10, 0))
        
        result_frame = tk.Frame(search_win, bg=self.secondary_bg)
        result_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        result_text = scrolledtext.ScrolledText(
            result_frame, 
            bg=self.secondary_bg, 
            fg=self.text_color, 
            insertbackground="white",
            selectbackground=self.select_bg,
            selectforeground=self.select_fg
        )
        result_text.pack(fill=tk.BOTH, expand=True)
        
        button_frame = tk.Frame(search_win, bg=self.secondary_bg)
        button_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        add_selected_btn = tk.Button(
            button_frame, 
            text=self.get_text("add_selected"), 
            bg=self.play_button_bg, 
            fg=self.text_color,
            relief=tk.FLAT,
            command=lambda: self.add_selected_to_playlist(result_text, search_win)
        )
        add_selected_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        add_all_btn = tk.Button(
            button_frame, 
            text=self.get_text("add_all"), 
            bg=self.button_bg, 
            fg=self.text_color,
            relief=tk.FLAT,
            command=lambda: self.add_all_to_playlist(result_text, search_win)
        )
        add_all_btn.pack(side=tk.LEFT)
        
        close_btn = tk.Button(
            button_frame, 
            text=self.get_text("close_search"), 
            bg=self.pause_button_bg, 
            fg=self.text_color,
            relief=tk.FLAT,
            command=on_search_close
        )
        close_btn.pack(side=tk.RIGHT)

    def browse_for_search(self, search_entry, parent_window):
        folder = filedialog.askdirectory(parent=parent_window, 
                                       title="选择搜索文件夹" if self.language == "zh" else "Select Search Folder")
        if folder:
            search_entry.delete(0, tk.END)
            search_entry.insert(0, folder)
    
    def perform_search(self, search_entry, result_text, search_win):
        path = search_entry.get()
        if not path or not os.path.exists(path):
            messagebox.showerror("Error", "指定的路径不存在！可能输入错误或者已经移动！请输入正确的路径" if self.language == "zh" else "Path does not exist! Please enter a valid path.")
            return
            
        result_text.delete(1.0, tk.END)
        
        video_extensions = [
            '.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', 
            '.webm', '.mpg', '.mpeg', '.3gp', '.rmvb', '.vob', '.mp3' , '.png' , '.jpg'
        ]
        
        found_files = []
        for root, _, files in os.walk(path):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in video_extensions:
                    full_path = os.path.join(root, file)
                    found_files.append(full_path)
        
        if not found_files:
            result_text.insert(tk.END, "未找到媒体文件" if self.language == "zh" else "No media files found")
            return
            
        for i, file in enumerate(found_files, 1):
            result_text.insert(tk.END, f"{i}. {file}\n")
    
    def add_selected_to_playlist(self, result_text, search_win):
        sel_range = result_text.tag_ranges(tk.SEL)
        if not sel_range:
            messagebox.showinfo(self.get_text("app_title"), self.get_text("no_media"))
            return
            
        selected_text = result_text.get(sel_range[0], sel_range[1]).strip()
        for line in selected_text.split('\n'):
            if line and '.' in line:
                file_path = line.split('. ', 1)[1] if '. ' in line else line
                if file_path not in self.playlist:
                    self.playlist.append(file_path)
        
        self.update_playlist_display()
        if self.current_index == -1 and self.playlist:
            self.current_index = 0
        self.remove_window_instance('search', search_win)
        search_win.destroy()
    
    def add_all_to_playlist(self, result_text, search_win):
        content = result_text.get(1.0, tk.END).strip()
        if not content:
            return
            
        for line in content.split('\n'):
            if line and '.' in line:
                file_path = line.split('. ', 1)[1] if '. ' in line else line
                if file_path not in self.playlist:
                    self.playlist.append(file_path)
        
        self.update_playlist_display()
        if self.current_index == -1 and self.playlist:
            self.current_index = 0
        self.remove_window_instance('search', search_win)
        search_win.destroy()

    def open_file(self):
        file_path = filedialog.askopenfilename(title="请选择包含视频/媒体的文件" if self.language == "zh" else "Select media file", 
                                              filetypes=[("所有媒体格式", "*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.webm *.mpg *.mpeg *.3gp *.mp3 *.png *jpg"), 
                                                         ("视频文件", "*.mp4"),
                                                         ("图片", "*.jpg *png"),
                                                         ("音频文件", "*.mp3 *.avi *.mov *.wmv "), 
                                                         ("所有文件", "*.*")])
        if file_path:
            if file_path not in self.playlist:
                self.playlist.append(file_path)
                self.update_playlist_display()
                self.current_index = len(self.playlist) - 1
            self.play_current()
            self.logger.info(f"read: {file_path} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    def open_folder(self):
        folder_path = filedialog.askdirectory(title="选择包含视频/媒体文件夹" if self.language == "zh" else "Select media folder")
        if folder_path:
            video_extensions = ['.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', '.webm', '.mpg', '.mpeg', '.3gp', '.rmvb', '.vob', '.mp3' , '.png' , '.jpg']
            new_files = []
            for root, _, files in os.walk(folder_path):
                for file in files:
                    ext = os.path.splitext(file)[1].lower()
                    if ext in video_extensions:
                        new_files.append(os.path.join(root, file))
            if new_files:
                for file in new_files:
                    if file not in self.playlist:
                        self.playlist.append(file)
                self.update_playlist_display()
                if self.current_index == -1:
                    self.current_index = 0
                    self.play_current()
                self.logger.info(f"read folder: {folder_path}, added {len(new_files)} files - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    def play_current(self):
        if 0 <= self.current_index < len(self.playlist):
            self.current_file = self.playlist[self.current_index]
            self.add_to_history(self.current_file)
            self.play_file(self.current_file)
            
            self.playlist_box.selection_clear(0, tk.END)
            self.playlist_box.selection_set(self.current_index)
            self.playlist_box.see(self.current_index)
            self.update_file_info()

    def play_file(self, file_path):
        self.logger.info(f"play: {file_path} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        if self.is_playing:
            self.player.stop()
        media = self.vlc_instance.media_new(file_path)
        
        if hasattr(self, '_current_media'):
            self._current_media.release()
        self._current_media = media
        
        self.player.set_media(media)
        if os.name == 'nt':
            self.player.set_hwnd(self.video_frame.winfo_id())
        elif os.name == 'posix':
            self.player.set_xwindow(self.video_frame.winfo_id())
        else:
            self.player.set_nsobject(self.video_frame.winfo_id())
        self.player.play()
        self.player.set_rate(self.playback_rate)
        self.is_playing = True
        self.play_btn.config(text="⏸", bg=self.pause_button_bg)
        self.hide_pause_overlay()
        file_name = os.path.basename(file_path)
        self.title(f"FlowPlay Media Player 5.3 - {'zh-CN/en-US' if self.language == 'zh-CN/en-US' else 'zh-CN/en-US'} - {file_name}")

        if file_path.lower().endswith('.mp3'):
            if self.mp3_filename_label is None:
                self.mp3_filename_label = tk.Label(self.video_frame, text="", bg="black", fg="white", 
                                                 font=("Microsoft YaHei", 24, "bold"))
                self.mp3_filename_label.place(relx=0.5, rely=0.5, anchor="center")
            
            self.mp3_filename_label.config(text=os.path.basename(file_path))
            self.mp3_filename_label.lift()
        else:
            if self.mp3_filename_label is not None:
                self.mp3_filename_label.destroy()
                self.mp3_filename_label = None
            
            if self.wave_canvas is not None:
                self.wave_canvas.destroy()
                self.wave_canvas = None
            if self.audio_info_label is not None:
                self.audio_info_label.destroy()
                self.audio_info_label = None

    def toggle_play(self):
        if not self.playlist:
            messagebox.showinfo(self.get_text("app_title"), self.get_text("no_media"))
            return
        if self.player.is_playing():
            self.player.pause()
            self.is_playing = False
            self.play_btn.config(text="▶", bg=self.play_button_bg)
            self.show_pause_overlay()
            self.logger.info("pause - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        else:
            if self.player.get_state() == vlc.State.Ended:
                self.play_current()
            else:
                self.player.play()
                self.player.set_rate(self.playback_rate)
                self.is_playing = True
                self.play_btn.config(text="⏸", bg=self.pause_button_bg)
                self.hide_pause_overlay()
                self.logger.info("play - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    def update_status(self):
        if self.playlist and self.current_index >= 0:
            try:
                if self.player.is_playing() and not self.dragging_progress:
                    current_time = self.player.get_time() // 1000
                    duration = self.player.get_length() // 1000
                    
                    if duration > 0 and current_time >= 0:
                        progress = (current_time / duration) * 100
                        self.progress_var.set(progress)
                        self.time_label.config(text=time.strftime("%H:%M:%S", time.gmtime(current_time)))
                        self.duration_label.config(text=time.strftime("%H:%M:%S", time.gmtime(duration)))
                        volume = self.player.audio_get_volume()
                        if volume >= 0:
                            self.volume_var.set(volume)
                        if current_time >= duration - 1:
                            self.handle_playback_end()
                    
                    if self.power_memory:
                        self.save_memory()
                        
            except Exception as e:
                print(f"更新状态时出错: {e}")
    
        if self.playlist_box.size() > 0 and 0 <= self.current_index < self.playlist_box.size():
            for i in range(self.playlist_box.size()):
                if i == self.current_index:
                    self.playlist_box.itemconfig(i, bg=self.select_bg, fg=self.select_fg)
                else:
                    self.playlist_box.itemconfig(i, bg=self.secondary_bg, fg=self.text_color)
        
        if self.playlist_box.size() > 0:
            for i in range(self.playlist_box.size() - 1):
                self.playlist_box.itemconfig(i, {'fg': self.text_color})
                if i % 2 == 0:
                    self.playlist_box.itemconfig(i, {'bg': self.secondary_bg})
                else:
                    self.playlist_box.itemconfig(i, {'bg': self.tertiary_bg})
        
        self.safe_after(500, self.update_status)

    def handle_playback_end(self):
        if self.play_mode == PlayMode.LOOP_ONE:
            self.play_current()
        elif self.play_mode == PlayMode.LOOP:
            self.current_index = (self.current_index + 1) % len(self.playlist)
            self.play_current()
        elif self.play_mode == PlayMode.SHUFFLE:
            if len(self.playlist) > 1:
                next_index = self.current_index
                while next_index == self.current_index:
                    next_index = random.randint(0, len(self.playlist) - 1)
                self.current_index = next_index
                self.play_current()
        else:
            if self.current_index < len(self.playlist) - 1:
                self.current_index += 1
                self.play_current()
            else:
                self.is_playing = False
                self.play_btn.config(text="▶", bg=self.play_button_bg)
                self.show_pause_overlay()

    def set_progress(self):
        if not self.playlist or self.player.get_length() <= 0:
            return
        self.dragging_progress = True
        progress = self.progress_var.get()
        duration = self.player.get_length()
        new_time = int((progress / 100) * duration)
        self.player.set_time(new_time)
        current_time = new_time // 1000
        self.time_label.config(text=time.strftime("%H:%M:%S", time.gmtime(current_time)))
        self.safe_after(200, lambda: setattr(self, 'dragging_progress', False))

    def set_volume(self, value=None):
        volume = self.volume_var.get()
        self.player.audio_set_volume(volume)
        if volume == 0:
            self.volume_btn.config(text="🔇")
        elif volume < 30:
            self.volume_btn.config(text="🔈")
        elif volume < 70:
            self.volume_btn.config(text="🔉")
        else:
            self.volume_btn.config(text="🔊")

    def toggle_mute(self):
        if not self.playlist:
            return
        muted = self.player.audio_get_mute()
        self.player.audio_set_mute(not muted)
        if muted:
            volume = self.volume_var.get()
            self.player.audio_set_volume(volume)
            self.set_volume()
        else:
            self.volume_btn.config(text="🔇")

    def volume_up(self):
        if not self.playlist:
            return
        volume = self.player.audio_get_volume()
        volume = min(volume + 5, 100)
        self.volume_var.set(volume)
        self.set_volume()

    def volume_down(self):
        if not self.playlist:
            return
        volume = self.player.audio_get_volume()
        volume = max(volume - 5, 0)
        self.volume_var.set(volume)
        self.set_volume()

    def seek_forward(self):
        if not self.playlist or not self.player.is_playing():
            return
        current_time = self.player.get_time()
        new_time = min(current_time + 10000, self.player.get_length())
        self.player.set_time(new_time)

    def seek_backward(self):
        if not self.playlist or not self.player.is_playing():
            return
        current_time = self.player.get_time()
        new_time = max(current_time - 10000, 0)
        self.player.set_time(new_time)

    def play_previous(self):
        if not self.playlist:
            return
        if self.play_mode == PlayMode.SHUFFLE:
            if len(self.playlist) > 1:
                prev_index = self.current_index
                while prev_index == self.current_index:
                    prev_index = random.randint(0, len(self.playlist) - 1)
                self.current_index = prev_index
        else:
            self.current_index = (self.current_index - 1) % len(self.playlist)
        self.play_current()

    def play_next(self):
        if not self.playlist:
            return
        if self.play_mode == PlayMode.SHUFFLE:
            if len(self.playlist) > 1:
                next_index = self.current_index
                while next_index == self.current_index:
                    next_index = random.randint(0, len(self.playlist) - 1)
                self.current_index = next_index
        else:
            self.current_index = (self.current_index + 1) % len(self.playlist)
        self.play_current()

    def play_selected(self, event=None):
        selection = self.playlist_box.curselection()
        if selection:
            self.current_index = selection[0]
            self.play_current()

    def update_playlist_display(self):
        self.playlist_box.delete(0, tk.END)
        for i, file in enumerate(self.playlist):
            file_name = os.path.basename(file) if os.path.exists(file) else file
            self.playlist_box.insert(tk.END, file_name)
            
            if i % 2 == 0:
                self.playlist_box.itemconfig(i, {'bg': self.secondary_bg})
            else:
                self.playlist_box.itemconfig(i, {'bg': self.tertiary_bg})

    def clear_playlist(self):
        self.playlist = []
        self.current_index = -1
        self.current_file = None
        self.playlist_box.delete(0, tk.END)
        if self.is_playing:
            self.player.stop()
            self.is_playing = False
            self.play_btn.config(text="▶", bg=self.play_button_bg)
            self.hide_pause_overlay()
        if self.mp3_filename_label is not None:
            self.mp3_filename_label.destroy()
            self.mp3_filename_label = None
        self.title(self.get_text("app_title"))
        self.update_file_info()

    def remove_from_playlist(self):
        selection = self.playlist_box.curselection()
        if selection:
            index = selection[0]
            del self.playlist[index]
            if self.current_index == index:
                self.current_index = -1
                self.current_file = None
                if self.is_playing:
                    self.player.stop()
                    self.is_playing = False
                    self.play_btn.config(text="▶", bg=self.play_button_bg)
                    self.hide_pause_overlay()
                if self.mp3_filename_label is not None:
                    self.mp3_filename_label.destroy()
                    self.mp3_filename_label = None
            elif self.current_index > index:
                self.current_index -= 1
            self.update_playlist_display()
            if not self.playlist:
                self.current_index = -1
                self.title(self.get_text("app_title"))
            else:
                if self.current_index >= 0:
                    self.playlist_box.selection_set(self.current_index)
                    self.playlist_box.see(self.current_index)
            self.update_file_info()

    def move_up(self):
        selection = self.playlist_box.curselection()
        if selection and selection[0] > 0:
            index = selection[0]
            self.playlist[index], self.playlist[index-1] = self.playlist[index-1], self.playlist[index]
            if self.current_index == index:
                self.current_index = index - 1
            elif self.current_index == index - 1:
                self.current_index = index
            self.update_playlist_display()
            self.playlist_box.selection_set(index - 1)
            self.playlist_box.see(index - 1)
            self.update_file_info()

    def move_down(self):
        selection = self.playlist_box.curselection()
        if selection and selection[0] < len(self.playlist) - 1:
            index = selection[0]
            self.playlist[index], self.playlist[index+1] = self.playlist[index+1], self.playlist[index]
            if self.current_index == index:
                self.current_index = index + 1
            elif self.current_index == index + 1:
                self.current_index = index
            self.update_playlist_display()
            self.playlist_box.selection_set(index + 1)
            self.playlist_box.see(index + 1)
            self.update_file_info()

    def set_play_mode(self, mode):
        self.play_mode = mode
        self.mode_normal_btn.config(bg=self.button_bg, fg=self.text_color)
        self.mode_loop_btn.config(bg=self.button_bg, fg=self.text_color)
        self.mode_shuffle_btn.config(bg=self.button_bg, fg=self.text_color)
        self.mode_loop_one_btn.config(bg=self.button_bg, fg=self.text_color)
        
        if mode == PlayMode.NORMAL:
            self.mode_normal_btn.config(bg=self.play_button_bg, fg=self.select_fg)
        elif mode == PlayMode.LOOP:
            self.mode_loop_btn.config(bg=self.play_button_bg, fg=self.select_fg)
        elif mode == PlayMode.SHUFFLE:
            self.mode_shuffle_btn.config(bg=self.play_button_bg, fg=self.select_fg)
        elif mode == PlayMode.LOOP_ONE:
            self.mode_loop_one_btn.config(bg=self.play_button_bg, fg=self.select_fg)

    def toggle_fullscreen(self):
        if self.attributes('-fullscreen'):
            self.attributes('-fullscreen', False)
            self.fullscreen_btn.config(text="🗖")
        else:
            self.attributes('-fullscreen', True)
            self.fullscreen_btn.config(text="🗗")

    def exit_fullscreen(self, event=None):
        if self.attributes('-fullscreen'):
            self.attributes('-fullscreen', False)
            self.fullscreen_btn.config(text="🗖")

    def toggle_playlist(self):
        if self.playlist_frame.winfo_ismapped():
            self.paned.forget(self.playlist_frame)
        else:
            self.paned.add(self.playlist_frame, weight=1)

    def increase_speed(self):
        if not self.playlist:
            return
        self.playback_rate = min(round(self.playback_rate + 0.1, 1), 4.0)
        self.player.set_rate(self.playback_rate)
        self.speed_label.config(text=self.get_text("speed").format(rate=self.playback_rate))

    def decrease_speed(self):
        if not self.playlist:
            return
        self.playback_rate = max(round(self.playback_rate - 0.1, 1), 0.1)
        self.player.set_rate(self.playback_rate)
        self.speed_label.config(text=self.get_text("speed").format(rate=self.playback_rate))

    def reset_speed(self):
        if not self.playlist:
            return
        self.playback_rate = 1.0
        self.player.set_rate(self.playback_rate)
        self.speed_label.config(text=self.get_text("speed").format(rate=self.playback_rate))

    def show_shortcuts(self):
        if not self.manage_window_instance('shortcuts', None):
            return
            
        shortcuts = tk.Toplevel(self)
        shortcuts.title(self.get_text("shortcuts_title"))
        shortcuts.geometry("350x600")
        try:
            shortcuts.iconbitmap("main_200.ico")
        except:
            pass
        shortcuts.configure(bg=self.secondary_bg)
        
        def on_shortcuts_close():
            self.remove_window_instance('shortcuts', shortcuts)
            shortcuts.destroy()
        
        shortcuts.protocol("WM_DELETE_WINDOW", on_shortcuts_close)
        if not self.manage_window_instance('shortcuts', shortcuts):
            shortcuts.destroy()
            return
        
        tk.Label(shortcuts, text=self.get_text("shortcuts_header"), bg=self.secondary_bg, fg=self.text_color, font=("Microsoft JhengHei", 14, "bold")).pack(pady=10)
        
        keys = self.get_text("shortcuts")
        for key, desc in keys:
            frame = tk.Frame(shortcuts, bg=self.secondary_bg)
            tk.Label(frame, text=key, bg=self.tertiary_bg, fg=self.text_color, width=10).pack(side=tk.LEFT, padx=5)
            tk.Label(frame, text=desc, bg=self.secondary_bg, fg=self.text_color).pack(side=tk.LEFT)
            frame.pack(fill=tk.X, padx=20, pady=5)
            
        close_btn = tk.Button(shortcuts, text=self.get_text("close"), bg=self.play_button_bg, fg=self.text_color, relief=tk.FLAT, command=on_shortcuts_close)
        close_btn.pack(pady=10)

    def show_about(self):
        if not self.manage_window_instance('about', None):
            return
            
        about = tk.Toplevel(self)
        about.title(self.get_text("about_title"))
        about.geometry("590x690")
        about.configure(bg=self.secondary_bg)
        try:
            about.iconbitmap("msdt_112.ico")
        except:
            pass
        
        def on_about_close():
            self.remove_window_instance('about', about)
            about.destroy()
        
        about.protocol("WM_DELETE_WINDOW", on_about_close)
        if not self.manage_window_instance('about', about):
            about.destroy()
            return
        
        tk.Label(about, text="FlowPlay Media Player 5.3", bg=self.secondary_bg, fg=self.text_color, font=("Microsoft JhengHei", 15, "bold")).pack(pady=20)
        
        content = self.get_text("about_content")
        text_widget = tk.Text(about, bg=self.secondary_bg, fg=self.text_color, font=("Microsoft JhengHei", 10), wrap="word", padx=10, pady=10)
        text_widget.insert("1.0", content)
        text_widget.configure(state="disabled")
        text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        close_btn = tk.Button(about, text=self.get_text("close"), bg=self.play_button_bg, fg=self.text_color, relief=tk.FLAT, command=on_about_close)
        close_btn.pack(pady=10)

    def show_pause_overlay(self):
        if self.pause_label is None:
            self.pause_overlay = tk.Frame(self.video_frame, bg="black", bd=0, highlightthickness=0)
            self.pause_overlay.place(relx=0.5, rely=0.5, anchor="center", width=100, height=100)
            self.pause_label = tk.Label(self.pause_overlay, text="⏸", bg="black", fg="white", font=("Microsoft JhengHei", 48))
            self.pause_label.pack(expand=True)
        self.pause_overlay.lift()
        self.pause_label.lift()

    def hide_pause_overlay(self):
        if self.pause_overlay is not None:
            self.pause_overlay.place_forget()

    def update_wave(self):
        if self.is_playing and self.wave_canvas is not None:
            volume = self.player.audio_get_volume()
            width = self.wave_canvas.winfo_width()
            height = self.wave_canvas.winfo_height()
            self.wave_canvas.delete("all")
            num_waves = 10
            wave_width = width // num_waves
            for i in range(num_waves):
                wave_height = (volume / 100) * height
                x1 = i * wave_width
                y1 = (height - wave_height) / 2
                x2 = (i + 1) * wave_width
                y2 = y1 + wave_height
                self.wave_canvas.create_rectangle(x1, y1, x2, y2, fill="blue")
            self.safe_after(100, self.update_wave)

    def update_audio_info(self, media):
        if self.is_playing and self.audio_info_label is not None:
            if media.get_parsed_status() == 4:
                tracks = media.tracks_get()
                for track in tracks:
                    if track.type == vlc.TrackType.audio:
                        sample_rate = track.i_original_rate if hasattr(track, 'i_original_rate') else "----"
                        channels = track.i_channels if hasattr(track, 'i_channels') else "----"
                        bitrate = track.i_bitrate // 1000 if hasattr(track, 'i_bitrate') else "----"
                        info_text = f"采样率: {sample_rate} Hz\n声道: {channels}\n比特率: {bitrate} kbps" if self.language == "zh" else f"Sample: {sample_rate} Hz\nChannels: {channels}\nBitrate: {bitrate} kbps"
                        self.audio_info_label.config(text=info_text)
                        break
            self.safe_after(1000, self.update_audio_info, media)

if __name__ == "__main__":
    app = VideoPlayer()
    app.mainloop()
#嗯对从去年暑假写道现在
#一共2473行