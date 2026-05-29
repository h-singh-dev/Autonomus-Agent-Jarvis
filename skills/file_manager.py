import os
import shutil
import zipfile
import logging
from datetime import datetime

logger = logging.getLogger('jarvis.file_manager')

class FileManager:
    """
    Handles local file system operations like list, find, move, copy, delete, and zip files.
    All operations are safe and return friendly status/error strings.
    """
    
    def list_files(self, path: str = './downloads') -> str:
        """
        Lists files/folders in the specified directory path.
        Returns a formatted plain text table of files, sizes, and timestamps.
        """
        try:
            # Resolve relative paths relative to current directory
            resolved_path = os.path.abspath(path)
            if not os.path.exists(resolved_path):
                return f"Directory does not exist: {path}"
            if not os.path.isdir(resolved_path):
                return f"Path is a file, not a directory: {path}"

            items = os.listdir(resolved_path)
            if not items:
                return f"Directory '{path}' is empty."

            # Header
            lines = [
                f"📂 Files in '{path}':",
                f"{'Name':<35} | {'Size':<10} | {'Modified Date':<20}",
                "-" * 71
            ]

            for item in items:
                item_path = os.path.join(resolved_path, item)
                mtime = os.path.getmtime(item_path)
                mtime_str = datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M:%S')
                
                if os.path.isdir(item_path):
                    size_str = "<DIR>"
                    item_name = item + "/"
                else:
                    size = os.path.getsize(item_path)
                    # Convert to human readable
                    if size < 1024:
                        size_str = f"{size} B"
                    elif size < 1024 * 1024:
                        size_str = f"{size / 1024:.1f} KB"
                    else:
                        size_str = f"{size / (1024 * 1024):.1f} MB"
                    item_name = item

                # Truncate long file names
                if len(item_name) > 32:
                    item_name = item_name[:29] + "..."

                lines.append(f"{item_name:<35} | {size_str:<10} | {mtime_str:<20}")

            return "\n".join(lines)
        except Exception as e:
            logger.error(f"Error listing files in {path}: {e}")
            return f"Failed to list files: {e}"

    def find_file(self, name: str, search_path: str = '.') -> str:
        """
        Recursively searches for files matching 'name' (case-insensitive partial match).
        Returns a list of matching file paths (capped at 20).
        """
        try:
            resolved_search_path = os.path.abspath(search_path)
            if not os.path.exists(resolved_search_path):
                return f"Search path does not exist: {search_path}"

            matches = []
            name_lower = name.lower()
            
            for root, dirs, files in os.walk(resolved_search_path):
                # Exclude hidden and ignored directories
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('__pycache__', 'venv', 'env', 'logs')]
                
                for file in files:
                    if name_lower in file.lower():
                        rel_path = os.path.relpath(os.path.join(root, file), start=resolved_search_path)
                        matches.append(rel_path)
                        if len(matches) >= 20:
                            break
                if len(matches) >= 20:
                                break

            if not matches:
                return f"No files matching '{name}' found in '{search_path}'."
            
            res = [f"🔍 Found {len(matches)} files matching '{name}' in '{search_path}':"]
            for path in matches:
                res.append(f"  • {path}")
            if len(matches) >= 20:
                res.append("  (capped at 20 results)")
            return "\n".join(res)
        except Exception as e:
            logger.error(f"Error searching file '{name}': {e}")
            return f"Failed to search files: {e}"

    def move_file(self, src: str, dst: str) -> str:
        """Moves a file or directory to a new location."""
        try:
            src_abs = os.path.abspath(src)
            dst_abs = os.path.abspath(dst)
            if not os.path.exists(src_abs):
                return f"Source does not exist: {src}"
            
            # Ensure destination directory exists
            dst_dir = os.path.dirname(dst_abs)
            if dst_dir and not os.path.exists(dst_dir):
                os.makedirs(dst_dir, exist_ok=True)

            shutil.move(src_abs, dst_abs)
            return f"✅ Moved file from '{src}' to '{dst}' successfully."
        except Exception as e:
            logger.error(f"Error moving file from {src} to {dst}: {e}")
            return f"Failed to move file: {e}"

    def copy_file(self, src: str, dst: str) -> str:
        """Copies a file to a new location."""
        try:
            src_abs = os.path.abspath(src)
            dst_abs = os.path.abspath(dst)
            if not os.path.exists(src_abs):
                return f"Source does not exist: {src}"
            if os.path.isdir(src_abs):
                return f"Source is a directory, copy_file only supports files. Use zip first."
            
            # Ensure destination directory exists
            dst_dir = os.path.dirname(dst_abs)
            if dst_dir and not os.path.exists(dst_dir):
                os.makedirs(dst_dir, exist_ok=True)

            shutil.copy2(src_abs, dst_abs)
            return f"✅ Copied file from '{src}' to '{dst}' successfully."
        except Exception as e:
            logger.error(f"Error copying file from {src} to {dst}: {e}")
            return f"Failed to copy file: {e}"

    def delete_file(self, path: str) -> str:
        """
        Deletes a file or folder. 
        Includes safety checks to prevent deletion of system paths.
        """
        try:
            abs_path = os.path.abspath(path)
            
            # Security checks to avoid deleting system folders
            dangerous_keywords = ["windows", "system32", "program files", "programdata", "users\\administrator", "c:\\users\\deadp\\.gemini"]
            for kw in dangerous_keywords:
                if kw in abs_path.lower():
                    return f"❌ Access denied: deleting system directories or settings folders is blocked for safety ({path})."

            if not os.path.exists(abs_path):
                return f"Path does not exist: {path}"

            if os.path.isdir(abs_path):
                shutil.rmtree(abs_path)
                return f"🗑️ Directory '{path}' and all contents deleted successfully."
            else:
                os.remove(abs_path)
                return f"🗑️ File '{path}' deleted successfully."
        except Exception as e:
            logger.error(f"Error deleting path {path}: {e}")
            return f"Failed to delete file/directory: {e}"

    def zip_files(self, paths: list, output: str) -> str:
        """
        Zips a list of file/directory paths into an archive.
        """
        try:
            output_abs = os.path.abspath(output)
            # Ensure extension
            if not output_abs.endswith('.zip'):
                output_abs += '.zip'
            
            output_dir = os.path.dirname(output_abs)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)

            with zipfile.ZipFile(output_abs, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for path in paths:
                    path_abs = os.path.abspath(path)
                    if not os.path.exists(path_abs):
                        logger.warning(f"File/Dir {path} does not exist, skipping zip inclusion.")
                        continue
                    
                    if os.path.isdir(path_abs):
                        for root, _, files in os.walk(path_abs):
                            for file in files:
                                file_path = os.path.join(root, file)
                                # Archive name relative to zip folder
                                arcname = os.path.relpath(file_path, os.path.dirname(path_abs))
                                zipf.write(file_path, arcname)
                    else:
                        arcname = os.path.basename(path_abs)
                        zipf.write(path_abs, arcname)

            return f"✅ Created zip archive '{os.path.basename(output_abs)}' containing {len(paths)} items."
        except Exception as e:
            logger.error(f"Error zipping files: {e}")
            return f"Failed to zip files: {e}"
