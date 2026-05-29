import os
import logging
import asyncio
from datetime import datetime
from playwright.async_api import async_playwright
from config import get_config

logger = logging.getLogger('jarvis.browser')

class BrowserManager:
    """
    Manages a persistent Playwright Chromium browser instance.
    Runs in headed mode on Windows, allowing visual feedback of automation tasks.
    """
    
    def __init__(self):
        config = get_config()
        self.download_dir = os.path.abspath(config.download_path)
        self.screenshot_dir = os.path.abspath(config.screenshot_path)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    def is_running(self) -> bool:
        """Checks if the browser is active and connected."""
        return self._browser is not None and self._browser.is_connected

    async def launch(self) -> str:
        """
        Launches the headed browser if it is not already running.
        Re-initializes state if the browser was closed externally.
        """
        if self.is_running():
            return "Browser is already running."

        logger.info("Launching Playwright Chromium in headed mode...")
        try:
            # Clean up old references just in case
            await self._cleanup_references()

            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=False,
                args=["--start-maximized"]  # Maximize browser
            )
            # Create a context that maximizes the page viewport and accepts downloads
            self._context = await self._browser.new_context(
                no_viewport=True,  # Allows maximized window viewport
                accept_downloads=True
            )
            self._page = await self._context.new_page()
            logger.info("Browser launched successfully.")
            return "🚀 Browser launched successfully in headed mode."
        except Exception as e:
            logger.error(f"Failed to launch browser: {e}")
            await self.close()
            raise e

    async def navigate(self, url: str) -> str:
        """
        Navigates the browser to the specified URL. Launches if not running.
        Prepend https:// if protocol is missing.
        """
        # Ensure browser is running
        await self.launch()
        
        # Clean url
        target_url = url.strip()
        if not (target_url.startswith("http://") or target_url.startswith("https://")):
            target_url = "https://" + target_url

        try:
            logger.info(f"Navigating browser to: {target_url}")
            await self._page.goto(target_url, wait_until="load", timeout=30000)
            title = await self._page.title()
            return f"🧭 Navigated to '{target_url}'. Page title: '{title}'"
        except Exception as e:
            logger.error(f"Navigation to {target_url} failed: {e}")
            return f"❌ Failed to navigate to '{target_url}': {e}"

    async def screenshot(self) -> str:
        """Takes a full page screenshot of the current browser tab."""
        if not self.is_running():
            raise RuntimeError("Cannot take browser screenshot: Browser is not running.")
            
        try:
            os.makedirs(self.screenshot_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"browser_screenshot_{timestamp}.png"
            filepath = os.path.join(self.screenshot_dir, filename)
            
            await self._page.screenshot(path=filepath, full_page=True)
            logger.info(f"Browser screenshot saved to {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Browser screenshot failed: {e}")
            raise e

    async def download_file(self, url: str) -> str:
        """
        Navigates to URL and expects a download trigger.
        Saves the file to the local downloads directory.
        """
        await self.launch()
        
        target_url = url.strip()
        if not (target_url.startswith("http://") or target_url.startswith("https://")):
            target_url = "https://" + target_url

        try:
            logger.info(f"Attempting download navigation from: {target_url}")
            os.makedirs(self.download_dir, exist_ok=True)

            # Trigger navigation and catch download event
            async with self._page.expect_download(timeout=45000) as download_info:
                await self._page.goto(target_url)
            
            download = await download_info.value
            filename = download.suggested_filename
            filepath = os.path.join(self.download_dir, filename)
            await download.save_as(filepath)
            
            logger.info(f"Downloaded '{filename}' to {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Failed to download file from browser: {e}")
            raise e

    async def close(self) -> str:
        """Closes browser and stops Playwright execution loop."""
        if not self._playwright and not self._browser:
            return "Browser is not running."
            
        logger.info("Closing browser and stopping Playwright...")
        await self._cleanup_references()
        return "🛑 Browser closed and resources released."

    async def _cleanup_references(self):
        """Cleans up internal handles cleanly."""
        try:
            if self._page:
                await self._page.close()
        except:
            pass
        self._page = None

        try:
            if self._context:
                await self._context.close()
        except:
            pass
        self._context = None

        try:
            if self._browser:
                await self._browser.close()
        except:
            pass
        self._browser = None

        try:
            if self._playwright:
                await self._playwright.stop()
        except:
            pass
        self._playwright = None
