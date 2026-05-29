import asyncio
import os
import logging
import psutil
import pyautogui
from datetime import datetime
from config import get_config

logger = logging.getLogger('jarvis.system_control')

# Try importing nvidia-ml-py for GPU stats
try:
    import pynvml
    pynvml_available = True
except ImportError:
    pynvml_available = False

def get_system_stats() -> str:
    """
    Retrieves system performance statistics (CPU, Memory, Disk, GPU load/temp).
    Standalone helper function.
    """
    stats = ["🖥️ **JARVIS System Performance Report**"]
    
    # 1. CPU
    try:
        cpu_percent = psutil.cpu_percent(interval=0.5)
        cpu_cores = psutil.cpu_count(logical=True)
        stats.append(f"• **CPU Utilization**: {cpu_percent}% ({cpu_cores} threads)")
    except Exception as e:
        stats.append(f"• **CPU**: Error ({e})")
        
    # 2. RAM
    try:
        ram = psutil.virtual_memory()
        ram_used = ram.used / (1024 ** 3)
        ram_total = ram.total / (1024 ** 3)
        stats.append(f"• **RAM**: {ram.percent}% ({ram_used:.1f}GB / {ram_total:.1f}GB)")
    except Exception as e:
        stats.append(f"• **RAM**: Error ({e})")
        
    # 3. Disk
    try:
        disk = psutil.disk_usage('/')
        disk_used = disk.used / (1024 ** 3)
        disk_total = disk.total / (1024 ** 3)
        stats.append(f"• **Disk (C:)**: {disk.percent}% ({disk_used:.1f}GB / {disk_total:.1f}GB)")
    except Exception as e:
        stats.append(f"• **Disk**: Error ({e})")

    # 4. GPU stats (NVIDIA using NVML)
    gpu_stats_found = False
    if pynvml_available:
        try:
            pynvml.nvmlInit()
            device_count = pynvml.nvmlDeviceGetCount()
            if device_count > 0:
                gpu_lines = []
                for i in range(device_count):
                    handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                    name = pynvml.nvmlDeviceGetName(handle)
                    # Support both bytes and str return type for nvmlDeviceGetName
                    if isinstance(name, bytes):
                        name = name.decode('utf-8')
                    mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)
                    temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                    
                    used_mb = mem_info.used / (1024 * 1024)
                    total_mb = mem_info.total / (1024 * 1024)
                    
                    gpu_lines.append(
                        f"  - GPU {i}: {name}\n"
                        f"    Util: {utilization.gpu}% | Mem: {used_mb:.0f}MB / {total_mb:.0f}MB | Temp: {temp}°C"
                    )
                stats.append("• **GPU Stats**:\n" + "\n".join(gpu_lines))
                gpu_stats_found = True
            pynvml.nvmlShutdown()
        except Exception as e:
            logger.warning(f"NVML GPU query error: {e}")
            try:
                pynvml.nvmlShutdown()
            except:
                pass

    if not gpu_stats_found:
        stats.append("• **GPU**: NVML stats unavailable or GPU not found.")
        
    return "\n".join(stats)


class SystemControl:
    """
    Skill for controlling local PC resources, including application launcher/killer,
    running shell commands safely, taking desktop screenshots, and retrieving hardware health stats.
    """
    
    def __init__(self):
        config = get_config()
        self.dangerous_commands = config.dangerous_commands
        
        # Mappings for friendly app names to executables
        self.app_mappings = {
            "chrome": "start chrome",
            "google chrome": "start chrome",
            "notepad": "notepad.exe",
            "explorer": "explorer.exe",
            "file explorer": "explorer.exe",
            "vscode": "code",
            "code": "code",
            "visual studio code": "code",
            "calculator": "calc.exe",
            "calc": "calc.exe",
            "cmd": "cmd.exe",
            "terminal": "cmd.exe",
            "task manager": "taskmgr.exe",
            "taskmgr": "taskmgr.exe"
        }
        
        # Process name mappings for closing apps
        self.proc_mappings = {
            "chrome": "chrome.exe",
            "google chrome": "chrome.exe",
            "notepad": "notepad.exe",
            "explorer": "explorer.exe",
            "file explorer": "explorer.exe",
            "vscode": "Code.exe",
            "code": "Code.exe",
            "visual studio code": "Code.exe",
            "calculator": "CalculatorApp.exe",
            "calc": "CalculatorApp.exe",
            "taskmanager": "taskmgr.exe",
            "task manager": "taskmgr.exe",
            "taskmgr": "taskmgr.exe"
        }

    async def open_app(self, name: str) -> str:
        """Launches an application by its name or mapped command."""
        if not name:
            return "Error: App name not specified."
            
        name_lower = name.lower().strip()
        cmd = self.app_mappings.get(name_lower, name_lower)

        try:
            # On Windows, 'start' needs shell=True to spawn correctly
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            # Give it a second to run and see if it fails immediately
            try:
                await asyncio.wait_for(process.communicate(), timeout=1.0)
                if process.returncode != 0 and name_lower not in self.app_mappings:
                    return f"❌ Failed to launch '{name}'. App returned non-zero code."
            except asyncio.TimeoutError:
                # Still running (this is expected for persistent GUI apps like notepad/chrome)
                pass
                
            return f"🚀 Successfully launched '{name}'."
        except Exception as e:
            logger.error(f"Failed to launch app '{name}': {e}")
            return f"❌ Error launching app '{name}': {e}"

    async def close_app(self, name: str) -> str:
        """Kills an application using taskkill on Windows."""
        if not name:
            return "Error: App name not specified to close."

        name_lower = name.lower().strip()
        proc_name = self.proc_mappings.get(name_lower, name_lower)
        if not proc_name.endswith(".exe"):
            proc_name += ".exe"

        cmd = f"taskkill /IM {proc_name} /F"
        try:
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            stdout_str = stdout.decode().strip()
            stderr_str = stderr.decode().strip()

            if process.returncode == 0:
                return f"🛑 Successfully closed application process '{proc_name}'."
            else:
                return f"⚠️ Warning closing app: process '{proc_name}' may not be running. ({stdout_str or stderr_str})"
        except Exception as e:
            logger.error(f"Error terminating app '{name}': {e}")
            return f"❌ Error closing app '{name}': {e}"

    async def run_command(self, cmd: str, timeout: int = 30) -> str:
        """Runs an arbitrary shell command with a timeout, checking against dangerous patterns."""
        if not cmd:
            return "Error: No command provided."

        # Safety validation
        for dangerous_cmd in self.dangerous_commands:
            if dangerous_cmd.lower() in cmd.lower():
                logger.warning(f"Blocked dangerous command attempt: {cmd}")
                return (
                    f"🛡️ **Security Alert**: Command execution blocked.\n"
                    f"Command contains blocked pattern: `{dangerous_cmd}`"
                )

        try:
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
                stdout_str = stdout.decode('utf-8', errors='replace')
                stderr_str = stderr.decode('utf-8', errors='replace')
                
                result = []
                if stdout_str:
                    result.append(stdout_str)
                if stderr_str:
                    result.append(f"Errors/Warnings:\n{stderr_str}")
                
                output = "\n".join(result)
                if not output:
                    return f"Command execution completed with return code {process.returncode} (empty output)."
                
                # Truncate output to avoid exceeding Telegram limits
                if len(output) > 4000:
                    output = output[:3900] + "\n\n... (output truncated to 4000 chars) ..."
                return f"```\n{output}\n```"

            except asyncio.TimeoutError:
                # Kill process hierarchy on Windows (taskkill /F /T /PID)
                try:
                    kill_proc = await asyncio.create_subprocess_shell(f"taskkill /F /T /PID {process.pid}")
                    await kill_proc.wait()
                except Exception as ex:
                    logger.error(f"Failed to force-terminate timed out process: {ex}")
                return f"❌ Error: Command execution timed out after {timeout} seconds."

        except Exception as e:
            logger.error(f"Exception running command: {e}")
            return f"❌ Failed to run command: {e}"

    def take_screenshot(self) -> str:
        """Takes a screenshot of the main monitor and returns the file path."""
        config = get_config()
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"screenshot_{timestamp}.png"
            filepath = os.path.join(config.screenshot_path, filename)
            
            # Make sure folder exists
            os.makedirs(config.screenshot_path, exist_ok=True)
            
            screenshot = pyautogui.screenshot()
            screenshot.save(filepath)
            
            logger.info(f"Desktop screenshot saved to {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Failed to capture screenshot: {e}")
            raise e

    def get_system_stats(self) -> str:
        """Instance wrapper for standalone get_system_stats."""
        return get_system_stats()
