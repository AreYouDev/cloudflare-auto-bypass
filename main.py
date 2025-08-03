from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
import time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

@dataclass
class CloudflareBypassResult:
    success: bool
    cookies: List[Dict[str, Any]]
    html: str
    title: str
    error: Optional[str] = None

class CloudflareBypass:
    def __init__(self, 
                 headless: bool = False, 
                 timeout: int = 60000,  # 60 saniye timeout
                 wait_time: int = 10):  # challenge için bekleme süresi
        self.headless = headless
        self.timeout = timeout
        self.wait_time = wait_time

    def _is_cloudflare_challenge(self, page) -> bool:
        """Cloudflare challenge sayfasında olup olmadığımızı kontrol et"""
        try:
            # Cloudflare challenge elementlerini kontrol et
            return page.query_selector("iframe[title*='challenge']") is not None or \
                   page.query_selector("div#challenge-running") is not None or \
                   "challenge" in page.title().lower() or \
                   "cloudflare" in page.title().lower()
        except:
            return False

    def _solve_challenge(self, page) -> bool:
        """Challenge'ı otomatik çözmeye çalış"""
        try:
            # Challenge iframe'ini bul
            challenge_frame = page.frame_locator("iframe[title*='challenge']")
            if not challenge_frame:
                return False

            # Verify butonunu bulmaya çalış (farklı selektörler deneyerek)
            verify_button_selectors = [
                "input[type='button'][value*='Verify']",
                "input[type='submit'][value*='Verify']",
                "button:has-text('Verify')",
                "#challenge-stage button",
                "[class*='button'][class*='verify']",
                "[class*='btn'][class*='verify']"
            ]

            for selector in verify_button_selectors:
                try:
                    # Buton görünür olana kadar bekle
                    button = challenge_frame.locator(selector)
                    if button.is_visible(timeout=5000):
                        print(f"[INFO] Found verify button with selector: {selector}")
                        button.click(delay=100)  # Gerçekçi tıklama için delay
                        return True
                except:
                    continue

            # Checkbox challenge için
            checkbox_selectors = [
                "input[type='checkbox']",
                "#checkbox",
                "[class*='checkbox']"
            ]

            for selector in checkbox_selectors:
                try:
                    checkbox = challenge_frame.locator(selector)
                    if checkbox.is_visible(timeout=5000):
                        print(f"[INFO] Found checkbox with selector: {selector}")
                        checkbox.check(force=True)
                        return True
                except:
                    continue

            return False

        except Exception as e:
            print(f"[ERROR] Error in solve_challenge: {str(e)}")
            return False

    def _wait_for_challenge(self, page) -> bool:
        """Challenge'ın çözülmesini bekle ve otomatik çözmeyi dene"""
        start_time = time.time()
        max_wait = self.wait_time  # saniye

        while time.time() - start_time < max_wait:
            if self._is_cloudflare_challenge(page):
                print("[INFO] Attempting to solve challenge automatically...")
                if self._solve_challenge(page):
                    print("[INFO] Challenge solution attempted, waiting for result...")
                    time.sleep(2)  # Çözüm sonucunu bekle
                else:
                    print("[INFO] No interactive elements found, waiting...")
            else:
                print("[INFO] No challenge detected or challenge completed")
                return True
                
            time.sleep(1)
        
        return False

    def bypass(self, url: str, proxy: Optional[str] = None) -> CloudflareBypassResult:
        try:
            with sync_playwright() as p:
                # Browser başlatma ayarları
                launch_args = {
                    "headless": self.headless,
                }

                if proxy:
                    launch_args["proxy"] = {
                        "server": proxy
                    }

                # Browser ve context oluştur
                browser = p.chromium.launch(**launch_args)
                context = browser.new_context(
                    viewport={'width': 1920, 'height': 1080},  # Gerçek browser boyutu
                    user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',  # Güncel UA
                    # Ek browser parmak izi ayarları
                    color_scheme='dark',  # Dark mode
                    locale='en-US',
                    timezone_id='Europe/London',
                    permissions=['notifications']  # Bildirim izinleri
                )

                # JavaScript ve cookies aktif
                page = context.new_page()
                page.set_default_timeout(self.timeout)

                # Ek browser özellikleri
                page.set_extra_http_headers({
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'DNT': '1',
                    'Upgrade-Insecure-Requests': '1'
                })

                print(f"[INFO] Navigating to: {url}")
                page.goto(url, wait_until="domcontentloaded")

                # İlk yüklenmeyi bekle
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except PlaywrightTimeout:
                    print("[INFO] Initial networkidle timeout - continuing anyway")

                # Cloudflare challenge varsa bekle ve çöz
                if self._is_cloudflare_challenge(page):
                    print("[INFO] Detected Cloudflare challenge, attempting to solve...")
                    challenge_solved = self._wait_for_challenge(page)
                    
                    if not challenge_solved:
                        raise Exception("Challenge solution timeout")

                # Son kez networkidle'ı bekle
                try:
                    page.wait_for_load_state("networkidle", timeout=5000)
                except PlaywrightTimeout:
                    print("[INFO] Final networkidle timeout - continuing anyway")

                # Sonuçları topla
                title = page.title()
                cookies = context.cookies()
                content = page.content()

                print(f"[SUCCESS] Page title: {title}")
                print(f"[INFO] Found {len(cookies)} cookies")
                
                for cookie in cookies:
                    if any(k in cookie['name'].lower() for k in ['cf_', 'cloudflare']):
                        print(f"[COOKIE] {cookie['name']}: {cookie['value']}")

                # HTML'i kaydet
                with open("page.html", "w", encoding="utf-8") as f:
                    f.write(content)
                    print("[INFO] HTML saved: page.html")

                browser.close()

                return CloudflareBypassResult(
                    success=True,
                    cookies=cookies,
                    html=content,
                    title=title
                )

        except Exception as e:
            error_msg = f"Bypass failed: {str(e)}"
            print(f"[ERROR] {error_msg}")
            return CloudflareBypassResult(
                success=False,
                cookies=[],
                html="",
                title="",
                error=error_msg
            )

def main():
    # Test different configurations
    urls_to_test = [
        "https://nowsecure.nl/",
        # Diğer test URL'leri buraya eklenebilir
    ]
    
    bypass = CloudflareBypass(
        headless=False,  # GUI modunda çalış
        timeout=60000,   # 60 saniye genel timeout
        wait_time=15     # Challenge için 15 saniye bekle
    )
    
    for url in urls_to_test:
        print(f"\nTesting URL: {url}")
        result = bypass.bypass(url)
        
        if result.success:
            print("\nBypass successful!")
            print(f"Page title: {result.title}")
            print(f"Total cookies: {len(result.cookies)}")
            print("Cloudflare Cookies:")
            for cookie in result.cookies:
                if any(k in cookie['name'].lower() for k in ['cf_', 'cloudflare']):
                    print(f"  {cookie['name']}: {cookie['value']}")
        else:
            print(f"\nBypass failed: {result.error}")

if __name__ == "__main__":
    main()