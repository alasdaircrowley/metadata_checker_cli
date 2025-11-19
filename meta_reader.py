#!/usr/bin/env python3
import os
import json
import subprocess
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion, PathCompleter, WordCompleter

def dms_to_dd(dms, ref):
    """Convert DMS to decimal degrees."""
    try:
        parts = str(dms).replace('[','').replace(']','').split(',')
        deg = float(parts[0])
        minutes = float(parts[1])
        seconds = float(parts[2])
        dd = deg + minutes / 60.0 + seconds / 3600.0
        if ref in ['S','W']:
            dd = -dd
        return dd
    except:
        return None

def extract_decimal_gps(meta):
    """Return decimal Latitude and Longitude if available."""
    lat = meta.get("GPSLatitude")
    lat_ref = meta.get("GPSLatitudeRef")
    lon = meta.get("GPSLongitude")
    lon_ref = meta.get("GPSLongitudeRef")
    if lat and lat_ref and lon and lon_ref:
        return {
            "Latitude": dms_to_dd(lat, lat_ref),
            "Longitude": dms_to_dd(lon, lon_ref)
        }
    return {}

class ImageMetadata:
    def __init__(self, filepath):
        self.filepath = os.path.expanduser(filepath)
        self.metadata = self._extract_metadata()
        self.gps = extract_decimal_gps(self.metadata)

    def _extract_metadata(self):
        if not os.path.isfile(self.filepath):
            print(f"[!] Файл {self.filepath} не найден")
            return {}
        try:
            result = subprocess.run(
                ["exiftool", "-j", "-n", self.filepath],  
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            if result.returncode != 0:
                print(f"[!] Ошибка exiftool: {result.stderr.strip()}")
                return {}
            data = json.loads(result.stdout)
            if data:
                return data[0]
            return {}
        except Exception as e:
            print(f"[!] Ошибка при извлечении метаданных: {e}")
            return {}

    def to_dict(self):
        out = {
            "filepath": self.filepath,
            "metadata": self.metadata
        }
        if self.gps:
            out["gps_decimal"] = self.gps
        return out

class MyCompleter(Completer):
    """Dynamic completer: commands + path after 'add'."""
    COMMANDS = ['add', 'show', 'save', 'exit', 'help']

    def __init__(self):
        self.command_completer = WordCompleter(self.COMMANDS, ignore_case=True)
        self.path_completer = PathCompleter(expanduser=True)

    def get_completions(self, document, complete_event):
        text_before_cursor = document.text_before_cursor.lstrip()
        if text_before_cursor.startswith("add "):
            remaining = text_before_cursor[4:]
            from prompt_toolkit.document import Document
            temp_doc = Document(remaining, cursor_position=len(remaining))
            for comp in self.path_completer.get_completions(temp_doc, complete_event):
                yield comp
        else:
            temp_doc = document
            for comp in self.command_completer.get_completions(temp_doc, complete_event):
                yield comp

class MetadataCLI:
    def __init__(self):
        self.images = []
        self.session = PromptSession()
        self.completer = MyCompleter()

    def run(self):
        print("📸 Image Metadata CLI (powered by ExifTool)")
        print("Введите 'help' для справки.\n")

        while True:
            try:
                text = self.session.prompt('> ', completer=self.completer)
            except KeyboardInterrupt:
                continue
            except EOFError:
                break

            if not text.strip():
                continue

            parts = text.strip().split(maxsplit=1)
            cmd = parts[0].lower()

            if cmd == 'exit':
                print("👋 Выход...")
                break
            elif cmd == 'help':
                self.help()
            elif cmd == 'show':
                self.show_metadata()
            elif cmd == 'add':
                if len(parts) < 2:
                    print("[!] Укажите путь после команды add")
                    continue
                filepath = parts[1]
                self.add_image(filepath)
            elif cmd == 'save':
                filename = parts[1] if len(parts) > 1 else "metadata.json"
                self.save_json(filename)
            else:
                print(f"[!] Неизвестная команда: {cmd}")

    def add_image(self, filepath):
        img = ImageMetadata(filepath)
        if img.metadata:
            self.images.append(img)
            print(f"[+] Добавлен: {filepath}")
            if img.gps:
                lat = img.gps.get("Latitude")
                lon = img.gps.get("Longitude")
                print(f"📍 Геолокация найдена: Latitude={lat}, Longitude={lon}")
            else:
                print("⚠️ Геолокация не найдена в этом файле, но вы все равно можете сохранить вывод, прописав save <название>")
        else:
            print(f"[!] Метаданные не найдены в {filepath}")

    def show_metadata(self):
        if not self.images:
            print("[!] Нет добавленных изображений")
            return
        for img in self.images:
            print(json.dumps(img.to_dict(), indent=2))

    def save_json(self, filename):
        data = [img.to_dict() for img in self.images]
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"[+] Сохранено в: {filename}")

    def help(self):
        print("""
Доступные команды:
  add <path>     — добавить изображение и извлечь метаданные
                   ⚠️ После добавления показывается наличие геолокации
  show           — показать собранные метаданные
  save [file]    — сохранить в JSON (по умолчанию metadata.json)
  exit           — выйти
  help           — показать справку

Автодополнение:
  — команды
  — пути к файлам и папкам после команды add (включая ~)
""")

if __name__ == "__main__":
    cli = MetadataCLI()
    cli.run()
