"""
Servicio de conversión de video usando FFmpeg
"""
import subprocess
import os
from pathlib import Path
from typing import Tuple, Optional
from config import VIDEO_QUALITIES
from utils.helpers import generate_output_filename

class VideoConverter:
    
    def __init__(self):
        self.ffmpeg_path = "ffmpeg"
        self.ffprobe_path = "ffprobe"
    
    def check_ffmpeg(self) -> bool:
        try:
            result = subprocess.run(
                [self.ffmpeg_path, "-version"],
                capture_output=True,
                text=True
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False
    
    def get_video_info(self, video_path: str) -> Optional[dict]:
        try:
            cmd = [
                self.ffprobe_path,
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                video_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                return None
            
            import json
            data = json.loads(result.stdout)
            
            video_stream = None
            audio_stream = None
            
            for stream in data.get("streams", []):
                if stream.get("codec_type") == "video":
                    video_stream = stream
                elif stream.get("codec_type") == "audio":
                    audio_stream = stream
            
            duration = float(data.get("format", {}).get("duration", 0))
            
            return {
                "duration": duration,
                "width": int(video_stream.get("width", 0)) if video_stream else 0,
                "height": int(video_stream.get("height", 0)) if video_stream else 0,
                "codec": video_stream.get("codec_name", "unknown") if video_stream else None,
                "has_audio": audio_stream is not None
            }
        except Exception:
            return None
    
    def convert_video(self, input_path: str, quality: str = "720p") -> Tuple[bool, str, int]:
        if not self.check_ffmpeg():
            return False, "FFmpeg no está instalado", 0
        
        input_file = Path(input_path)
        if not input_file.exists():
            return False, "Archivo de video no encontrado", 0
        
        if quality not in VIDEO_QUALITIES:
            return False, f"Calidad '{quality}' no válida. Use 480p o 720p", 0
        
        settings = VIDEO_QUALITIES[quality]
        output_filename = f"{input_file.stem}_{quality}{input_file.suffix}"
        output_path = input_file.parent / output_filename
        
        cmd = [
            self.ffmpeg_path,
            "-i", str(input_file),
            "-vf", f"scale={settings['width']}:{settings['height']}:force_original_aspect_ratio=decrease,pad={settings['width']}:{settings['height']}:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264",
            "-crf", str(settings["crf"]),
            "-preset", "fast",
            "-c:a", "aac",
            "-b:a", settings["audio_bitrate"],
            "-y",
            str(output_path)
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3600
            )
            
            if result.returncode != 0:
                error_msg = result.stderr[-500:] if result.stderr else "Error desconocido"
                return False, f"Error en conversión: {error_msg}", 0
            
            if output_path.exists():
                final_size = output_path.stat().st_size
                return True, str(output_path), final_size
            else:
                return False, "Archivo de salida no fue creado", 0
                
        except subprocess.TimeoutExpired:
            return False, "La conversión tardó demasiado (timeout 1 hora)", 0
        except Exception as e:
            return False, f"Error: {str(e)}", 0
    
    def get_estimated_size(self, original_size_bytes: int, quality: str = "720p") -> int:
        if quality == "480p":
            return int(original_size_bytes * 0.30)
        elif quality == "720p":
            return int(original_size_bytes * 0.50)
        return original_size_bytes
