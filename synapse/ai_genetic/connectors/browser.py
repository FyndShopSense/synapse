import asyncio
import base64
import os

from playwright.sync_api import sync_playwright, TimeoutError, Page
from playwright.async_api import async_playwright, TimeoutError
from markdownify import markdownify as md
from pdfminer.high_level import extract_text

class Settings:
    SCREENSHOT_DIR = "files"
    PDF_DIR = "files"

loaded_config = Settings()


class Browser:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None

    async def start(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=True)
        self.page = await self.browser.new_page()
        return self

    # def new_page(self):
    #     return self.browser.new_page()

    async def go_to(self, url):
        try:
            await self.page.goto(url, timeout=20000, )

        except TimeoutError as e:
            print(f"TimeoutError: {e} when trying to navigate to {url}")
            return False
        return True

    async def screenshot(self, project_name):
        screenshots_save_path = loaded_config.SCREENSHOT_DIR

        # Create directory if it doesn't exist
        os.makedirs(screenshots_save_path, exist_ok=True)

        # Wait for the page to be fully loaded
        try:
            # Wait for network to be idle (no requests for 500ms)
            # await self.page.wait_for_load_state("networkidle", timeout=10000)
            
            # Wait for DOM content to be loaded
            await self.page.wait_for_load_state("domcontentloaded", timeout=10000)
            
            # Additional wait to ensure dynamic content is loaded
            await self.page.wait_for_timeout(2000)
            
        except TimeoutError as e:
            print(f"Warning: Page loading timeout - {e}. Taking screenshot anyway...")

        page_metadata = await self.page.evaluate("() => { return { url: document.location.href, title: document.title } }")
        page_url = page_metadata['url']
        random_filename = os.urandom(20).hex()
        filename_to_save = f"{random_filename}.png"
        path_to_save = os.path.join(screenshots_save_path, filename_to_save)
        await self.page.emulate_media(media="screen")
        await self.page.screenshot(path=path_to_save)
        # screenshot = await self.page.screenshot(full_page=True)
        # screenshot_bytes = base64.b64encode(screenshot).decode()
        # new_state = self.agent.new_state()
        # new_state["internal_monologue"] = "Browsing the web right now..."
        # new_state["browser_session"]["url"] = page_url
        # new_state["browser_session"]["screenshot"] = path_to_save
        # self.agent.add_to_current_state(project_name, new_state)
        # self.close()
        return path_to_save

    async def screenshot_base64(self):
        """Take a screenshot and return it as base64 encoded string"""
        # Wait for the page to be fully loaded
        try:
            # Wait for DOM content to be loaded
            await self.page.wait_for_load_state("domcontentloaded", timeout=10000)
            
            # Additional wait to ensure dynamic content is loaded
            await self.page.wait_for_timeout(2000)
            
        except TimeoutError as e:
            print(f"Warning: Page loading timeout - {e}. Taking screenshot anyway...")

        await self.page.emulate_media(media="screen")
        screenshot_bytes = await self.page.screenshot(full_page=True)
        screenshot_base64 = base64.b64encode(screenshot_bytes).decode('utf-8')
        return screenshot_base64

    async def get_html(self):
        return await self.page.content()

    async def get_markdown(self):
        return md(await self.page.content())

    def get_pdf(self):
        pdfs_save_path = loaded_config.PDF_DIR

        # Create directory if it doesn't exist
        os.makedirs(pdfs_save_path, exist_ok=True)

        page_metadata = self.page.evaluate("() => { return { url: document.location.href, title: document.title } }")
        filename_to_save = f"{page_metadata['title']}.pdf"
        save_path = os.path.join(pdfs_save_path, filename_to_save)

        self.page.pdf(path=save_path)

        return save_path

    def pdf_to_text(self, pdf_path):
        return extract_text(pdf_path).strip()

    def get_content(self):
        pdf_path = self.get_pdf()
        return self.pdf_to_text(pdf_path)

    def extract_text(self):
        return self.page.evaluate("() => document.body.innerText")

    async def close(self):
        await self.page.close()
        await self.browser.close()
