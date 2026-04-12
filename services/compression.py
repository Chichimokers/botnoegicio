"""
Servicio de compresión ZIP
"""
import zipfile
import os
from pathlib import Path
from typing import Tuple, Optional
from utils.helpers import generate_output_filename, format_bytes

class CompressionService:
    
    @staticmethod
    def create_zip(input_files: list, output_zip: str) -> Tuple[bool, str, int]:
        try:
            output_path = Path(output_zip)
            
            with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for input_file in input_files:
                    file_path = Path(input_file)
                    if not file_path.exists():
                        return False, f"Archivo no encontrado: {file_path.name}", 0
                    
                    if file_path.is_file():
                        zipf.write(file_path, file_path.name)
                    elif file_path.is_dir():
                        for root, dirs, files in os.walk(file_path):
                            for file in files:
                                file_full_path = Path(root) / file
                                arcname = file_path.name + "/" + file_full_path.relative_to(file_path)
                                zipf.write(file_full_path, arcname)
            
            final_size = output_path.stat().st_size
            return True, str(output_path), final_size
            
        except Exception as e:
            return False, f"Error al comprimir: {str(e)}", 0
    
    @staticmethod
    def extract_zip(zip_path: str, output_dir: str) -> Tuple[bool, str, list]:
        try:
            zip_path = Path(zip_path)
            output_path = Path(output_dir)
            
            if not zip_path.exists():
                return False, "Archivo ZIP no encontrado", []
            
            output_path.mkdir(parents=True, exist_ok=True)
            
            extracted_files = []
            with zipfile.ZipFile(zip_path, 'r') as zipf:
                zipf.extractall(output_path)
                extracted_files = [str(output_path / info.filename) for info in zipf.infolist()]
            
            return True, str(output_path), extracted_files
            
        except Exception as e:
            return False, f"Error al extraer: {str(e)}", []
    
    @staticmethod
    def list_zip_contents(zip_path: str) -> Tuple[bool, list]:
        try:
            zip_path = Path(zip_path)
            if not zip_path.exists():
                return False, []
            
            contents = []
            with zipfile.ZipFile(zip_path, 'r') as zipf:
                for info in zipf.infolist():
                    contents.append({
                        "name": info.filename,
                        "size": info.file_size,
                        "compressed_size": info.compress_size,
                        "is_dir": info.is_dir()
                    })
            
            return True, contents
            
        except Exception:
            return False, []
    
    @staticmethod
    def compress_single_file(input_file: str) -> Tuple[bool, str, int]:
        input_path = Path(input_file)
        if not input_path.exists():
            return False, "Archivo no encontrado", 0
        
        output_zip = str(input_path.with_suffix('.zip'))
        
        try:
            with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(input_path, input_path.name)
            
            final_size = Path(output_zip).stat().st_size
            return True, output_zip, final_size
            
        except Exception as e:
            return False, f"Error: {str(e)}", 0
