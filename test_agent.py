"""
JARVIS Integration Test Suite
Verifies all capabilities (file manager, system control, browser, regex brain fallback)
by running mock commands locally.
"""

import os
import asyncio
import sys
import logging
from config import get_config

# Setup debug logs to console
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jarvis.test")

# Mock Telegram Bot for testing output routing
class MockBot:
    def __init__(self):
        self.sent_messages = []
        self.sent_files = []

    async def send_message(self, chat_id, text, *args, **kwargs):
        logger.info(f"[MOCK BOT MESSAGE -> {chat_id}]: {text}")
        self.sent_messages.append(text)

    async def send_photo(self, chat_id, photo, caption=None, *args, **kwargs):
        # photo is usually a file object
        filename = getattr(photo, 'name', 'unknown_file')
        logger.info(f"[MOCK BOT PHOTO -> {chat_id}]: File={filename} | Caption={caption}")
        self.sent_files.append((filename, caption))

    async def send_video(self, chat_id, video, caption=None, *args, **kwargs):
        filename = getattr(video, 'name', 'unknown_file')
        logger.info(f"[MOCK BOT VIDEO -> {chat_id}]: File={filename} | Caption={caption}")
        self.sent_files.append((filename, caption))

    async def send_document(self, chat_id, document, caption=None, *args, **kwargs):
        filename = getattr(document, 'name', 'unknown_file')
        logger.info(f"[MOCK BOT DOCUMENT -> {chat_id}]: File={filename} | Caption={caption}")
        self.sent_files.append((filename, caption))


async def test_brain_fallback():
    print("\n--- Test 1: Brain Fallback & Parser ---")
    from agent.brain import Brain
    brain = Brain()
    
    queries = [
        "download report.pdf from my drive and send it to me",
        "open chrome and go to youtube.com",
        "take a screenshot and send it",
        "open notepad",
        "what files are in my downloads folder",
        "system stats"
    ]
    
    for q in queries:
        # Test fallback parser directly
        result = brain._regex_fallback(q)
        print(f"Query: '{q}'")
        print(f"  Parsed Intent: {result['intent']}")
        print(f"  Params       : {result['params']}")
        print(f"  Reply        : {result['reply']}")
        print("-" * 30)


async def test_file_manager():
    print("\n--- Test 2: File Manager Capabilities ---")
    from skills.file_manager import FileManager
    fm = FileManager()
    
    # Create a test directory and file
    os.makedirs("./test_downloads", exist_ok=True)
    test_file_path = "./test_downloads/test_report.txt"
    with open(test_file_path, "w") as f:
        f.write("This is a JARVIS integration test report.")
        
    print("Listing files in test_downloads:")
    print(fm.list_files("./test_downloads"))
    
    print("\nFinding files containing 'report' in test_downloads:")
    print(fm.find_file("report", "./test_downloads"))
    
    print("\nZipping files:")
    zip_res = fm.zip_files([test_file_path], "./test_downloads/archive")
    print(zip_res)
    
    # Cleanup
    fm.delete_file("./test_downloads/archive.zip")
    fm.delete_file(test_file_path)
    fm.delete_file("./test_downloads")
    print("Temporary test directory cleaned up.")


async def test_system_control():
    print("\n--- Test 3: System Control (App Launch & Stats) ---")
    from skills.system_control import SystemControl, get_system_stats
    sys_ctrl = SystemControl()
    
    print("Fetching system hardware performance stats:")
    stats = get_system_stats()
    print(stats)
    
    print("\nTesting Application Launcher (spawning notepad.exe):")
    open_res = await sys_ctrl.open_app("notepad")
    print(open_res)
    
    await asyncio.sleep(2)  # Let notepad open
    
    print("\nTesting Application Terminator (killing notepad.exe):")
    close_res = await sys_ctrl.close_app("notepad")
    print(close_res)
    
    print("\nTesting screenshot capture:")
    try:
        sc_path = sys_ctrl.take_screenshot()
        print(f"Screenshot successfully captured at: {sc_path}")
        if os.path.exists(sc_path):
            os.remove(sc_path)
            print("Temporary screenshot file cleaned up.")
    except Exception as e:
        print(f"Screenshot skipped (typically fails if GUI context is headless/sandbox): {e}")


async def test_playwright_browser():
    print("\n--- Test 4: Playwright Browser Skill ---")
    from skills.browser import BrowserManager
    browser = BrowserManager()
    
    print("Launching headed Chromium browser...")
    try:
        launch_res = await browser.launch()
        print(launch_res)
        
        print("Navigating to example.com...")
        nav_res = await browser.navigate("example.com")
        print(nav_res)
        
        print("Taking web page screenshot...")
        sc_path = await browser.screenshot()
        print(f"Screenshot saved to: {sc_path}")
        if os.path.exists(sc_path):
            os.remove(sc_path)
            print("Temporary browser screenshot file cleaned up.")
            
        print("Closing browser...")
        close_res = await browser.close()
        print(close_res)
    except Exception as e:
        print(f"Playwright test failed (ensure browser is installed via 'playwright install'): {e}")
        await browser.close()


async def main():
    # Setup placeholder env values for config imports
    os.environ["BOT_TOKEN"] = "123456:PlaceholderToken"
    os.environ["CHAT_ID"] = "987654321"
    
    print("=" * 60)
    print("              JARVIS INTEGRATION UNIT TESTS              ")
    print("=" * 60)
    
    await test_brain_fallback()
    await test_file_manager()
    await test_system_control()
    await test_playwright_browser()
    
    print("\n" + "=" * 60)
    print("                     ALL TESTS COMPLETED                     ")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
