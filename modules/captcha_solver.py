"""
AutoVidAI CAPTCHA Solver Module

Handles automated CAPTCHA solving during uploads to TikTok and other platforms.
Supports multiple CAPTCHA types with 2captcha API integration.
"""

import os
import time
import base64
from typing import Optional, Dict, Any
from loguru import logger

# Optional imports
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

try:
    import pytesseract
    from PIL import Image
    import io
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False


# ─── CONSTANTS ────────────────────────────────────────────────────────────────
CAPTCHA_2CAPTCHA_URL = "https://api.2captcha.com/createTask"
CAPTCHA_RESULT_URL = "https://api.2captcha.com/getTaskResult"
CAPTCHA_POLL_INTERVAL = 3  # seconds
CAPTCHA_MAX_WAIT = 120  # seconds
CAPTCHA_MAX_RETRIES = 3


class CaptchaSolver:
    """
    Automated CAPTCHA solver supporting multiple types.
    
    Supported CAPTCHA types:
    - reCAPTCHA v2 (image selection)
    - reCAPTCHA v3 (invisible)
    - hCaptcha
    - Text-based CAPTCHA (OCR)
    - Slider CAPTCHA (TikTok)
    - Simple checkbox
    """
    
    def __init__(self, captcha_api_key: Optional[str] = None) -> None:
        """
        Initialize CAPTCHA solver.
        
        Args:
            captcha_api_key: 2captcha.com API key for solving services
        """
        self.api_key = captcha_api_key
        self._task_cache: Dict[str, Any] = {}
        logger.info("CaptchaSolver initialized" + 
                   (" (2captcha configured)" if self.api_key else " (basic mode only)"))
    
    def solve_recaptcha_v2(
        self,
        site_key: str,
        page_url: str,
        driver: Any = None
    ) -> Optional[str]:
        """
        Solve reCAPTCHA v2 challenge.
        
        Args:
            site_key: Google reCAPTCHA site key
            page_url: URL of the page with CAPTCHA
            driver: Selenium WebDriver instance (optional)
            
        Returns:
            CAPTCHA response token or None
        """
        if not self.api_key:
            logger.warning("No 2captcha API key configured")
            return None
        
        for attempt in range(CAPTCHA_MAX_RETRIES):
            try:
                logger.info(f"Solving reCAPTCHA v2 (attempt {attempt + 1})")
                
                # Create task
                task_data = {
                    "clientKey": self.api_key,
                    "task": {
                        "type": "RecaptchaV2TaskProxyless",
                        "websiteURL": page_url,
                        "websiteKey": site_key
                    }
                }
                
                resp = requests.post(CAPTCHA_2CAPTCHA_URL, json=task_data, timeout=30)
                result = resp.json()
                
                if result.get("errorId") != 0:
                    logger.error(f"2captcha error: {result.get('errorDescription')}")
                    continue
                
                task_id = result["taskId"]
                logger.debug(f"2captcha task created: {task_id}")
                
                # Poll for result
                solution = self._poll_for_result(task_id)
                
                if solution:
                    logger.info("reCAPTCHA v2 solved successfully")
                    return solution
                    
            except Exception as e:
                logger.error(f"reCAPTCHA v2 solve attempt {attempt + 1} failed: {e}")
                time.sleep(2)
        
        return None
    
    def solve_recaptcha_v3(
        self,
        site_key: str,
        page_url: str,
        min_score: float = 0.3
    ) -> Optional[str]:
        """
        Solve invisible reCAPTCHA v3.
        
        Args:
            site_key: Google reCAPTCHA site key
            page_url: URL of the page
            min_score: Minimum score threshold
            
        Returns:
            CAPTCHA response token or None
        """
        if not self.api_key:
            return None
        
        try:
            task_data = {
                "clientKey": self.api_key,
                "task": {
                    "type": "RecaptchaV3TaskProxyless",
                    "websiteURL": page_url,
                    "websiteKey": site_key,
                    "minScore": min_score
                }
            }
            
            resp = requests.post(CAPTCHA_2CAPTCHA_URL, json=task_data, timeout=30)
            result = resp.json()
            
            if result.get("errorId") != 0:
                logger.error(f"2captcha v3 error: {result.get('errorDescription')}")
                return None
            
            task_id = result["taskId"]
            return self._poll_for_result(task_id)
            
        except Exception as e:
            logger.error(f"reCAPTCHA v3 solve failed: {e}")
            return None
    
    def solve_hcaptcha(
        self,
        site_key: str,
        page_url: str
    ) -> Optional[str]:
        """
        Solve hCaptcha challenge.
        
        Args:
            site_key: hCaptcha site key
            page_url: URL of the page
            
        Returns:
            CAPTCHA response token or None
        """
        if not self.api_key:
            return None
        
        try:
            task_data = {
                "clientKey": self.api_key,
                "task": {
                    "type": "HCaptchaTaskProxyless",
                    "websiteURL": page_url,
                    "websiteKey": site_key
                }
            }
            
            resp = requests.post(CAPTCHA_2CAPTCHA_URL, json=task_data, timeout=30)
            result = resp.json()
            
            if result.get("errorId") != 0:
                logger.error(f"hCaptcha error: {result.get('errorDescription')}")
                return None
            
            task_id = result["taskId"]
            return self._poll_for_result(task_id)
            
        except Exception as e:
            logger.error(f"hCaptcha solve failed: {e}")
            return None
    
    def solve_text_captcha(
        self,
        image_data: bytes,
        image_path: Optional[str] = None
    ) -> Optional[str]:
        """
        Solve text-based CAPTCHA using OCR.
        
        Args:
            image_data: Raw image bytes or base64 string
            image_path: Path to CAPTCHA image file
            
        Returns:
            Recognized text or None
        """
        if not TESSERACT_AVAILABLE:
            logger.warning("pytesseract not available for OCR")
            return None
        
        try:
            if image_path:
                img = Image.open(image_path)
            elif image_data:
                if isinstance(image_data, str):
                    # Assume base64
                    image_data = base64.b64decode(image_data)
                img = Image.open(io.BytesIO(image_data))
            else:
                logger.error("No image data provided")
                return None
            
            # Preprocess image for better OCR
            img = img.convert('L')  # Grayscale
            img = img.point(lambda x: 0 if x < 128 else 255, '1')  # Binary
            
            # Extract text
            text = pytesseract.image_to_string(img, config='--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
            text = text.strip()
            
            logger.info(f"OCR extracted text: '{text}'")
            return text if text else None
            
        except Exception as e:
            logger.error(f"Text CAPTCHA OCR failed: {e}")
            return None
    
    def solve_slider_captcha(
        self,
        driver: Any,
        max_offset: int = 300
    ) -> bool:
        """
        Solve slider CAPTCHA (common on TikTok).
        
        Args:
            driver: Selenium WebDriver instance
            max_offset: Maximum slider movement in pixels
            
        Returns:
            True if slider was moved successfully
        """
        if not SELENIUM_AVAILABLE:
            logger.warning("Selenium not available for slider interaction")
            return False
        
        try:
            # Find slider element
            slider = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 
                    ".slider-button, .captcha-slider, [class*='slider']"))
            )
            
            # Find the gap/background
            try:
                bg_element = driver.find_element(By.CSS_SELECTOR, 
                    ".slider-bg, [class*='slider-bg']")
                bg_width = bg_element.size['width']
            except Exception:
                bg_width = max_offset
            
            # Calculate movement (with randomness to appear human)
            import random
            target_x = random.randint(int(bg_width * 0.7), bg_width)
            
            # Human-like sliding with variable speed
            action = ActionChains(driver)
            action.click_and_hold(slider).perform()
            
            # Move in small increments with random delays
            steps = random.randint(20, 40)
            for i in range(steps):
                step_x = target_x / steps + random.uniform(-2, 3)
                step_x = max(1, step_x)
                action.move_by_offset(step_x, random.uniform(-1, 1)).perform()
                time.sleep(random.uniform(0.01, 0.05))
            
            action.release().perform()
            time.sleep(2)
            
            # Check if CAPTCHA is gone
            try:
                driver.find_element(By.CSS_SELECTOR, ".slider-button, .captcha-slider")
                logger.warning("Slider CAPTCHA still visible")
                return False
            except Exception:
                logger.info("Slider CAPTCHA solved successfully")
                return True
                
        except Exception as e:
            logger.error(f"Slider CAPTCHA failed: {e}")
            return False
    
    def detect_and_solve(
        self,
        driver: Any,
        page_url: str = ""
    ) -> bool:
        """
        Auto-detect CAPTCHA type on page and solve it.
        
        Args:
            driver: Selenium WebDriver instance
            page_url: Current page URL
            
        Returns:
            True if CAPTCHA was solved or wasn't present
        """
        if not SELENIUM_AVAILABLE:
            return True  # Can't detect without Selenium
        
        try:
            # Check for simple checkbox
            try:
                checkbox = driver.find_element(By.CSS_SELECTOR, 
                    "iframe[src*='recaptcha'], iframe[src*='captcha']")
                
                # Switch to iframe if needed
                driver.switch_to.frame(checkbox)
                
                # Try clicking checkbox
                click_target = driver.find_element(By.CSS_SELECTOR, 
                    ".recaptcha-checkbox-border, #checkbox")
                click_target.click()
                driver.switch_to.default_content()
                time.sleep(2)
                
                # Check if solved
                try:
                    driver.find_element(By.CSS_SELECTOR, 
                        ".recaptcha-checkbox-checked")
                    logger.info("Simple checkbox CAPTCHA solved")
                    return True
                except Exception:
                    pass  # Need more complex solving
                    
            except Exception:
                pass  # No iframe found
            
            # Check for hCaptcha / reCAPTCHA
            page_source = driver.page_source
            
            if 'data-sitekey' in page_source:
                import re
                site_key_match = re.search(r'data-sitekey="([^"]+)"', page_source)
                
                if site_key_match:
                    site_key = site_key_match.group(1)
                    
                    if 'hcaptcha.com' in page_source:
                        solution = self.solve_hcaptcha(site_key, page_url)
                    else:
                        solution = self.solve_recaptcha_v2(site_key, page_url)
                    
                    if solution:
                        # Inject solution
                        driver.execute_script(
                            f"document.getElementById('g-recaptcha-response').innerHTML = '{solution}';"
                        )
                        driver.execute_script("onRecaptchaCallback();")
                        return True
            
            # Check for slider
            try:
                driver.find_element(By.CSS_SELECTOR, ".slider-button, [class*='slider']")
                return self.solve_slider_captcha(driver)
            except Exception:
                pass
            
            # No CAPTCHA detected — already good
            return True
            
        except Exception as e:
            logger.error(f"CAPTCHA detection failed: {e}")
            return False
    
    def _poll_for_result(self, task_id: str, max_wait: int = CAPTCHA_MAX_WAIT) -> Optional[str]:
        """Poll 2captcha API for task result."""
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            try:
                resp = requests.post(CAPTCHA_RESULT_URL, json={
                    "clientKey": self.api_key,
                    "taskId": task_id
                }, timeout=30)
                
                result = resp.json()
                
                if result.get("status") == "ready":
                    solution = result.get("solution", {}).get(
                        "gRecaptchaResponse", 
                        result.get("solution", {}).get("token")
                    )
                    return solution
                    
                elif result.get("errorId") != 0:
                    logger.error(f"Task error: {result.get('errorDescription')}")
                    return None
                
                time.sleep(CAPTCHA_POLL_INTERVAL)
                
            except Exception as e:
                logger.warning(f"Poll attempt failed: {e}")
                time.sleep(CAPTCHA_POLL_INTERVAL)
        
        logger.error(f"CAPTCHA solve timed out after {max_wait}s")
        return None


# ─── SELF-TEST ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("AutoVidAI CAPTCHA Solver - Self Test")
    print("=" * 60)
    
    solver = CaptchaSolver()
    
    print("\n📋 CAPTCHA Solver Status:")
    print(f"   2captcha API: {'✅ Configured' if solver.api_key else '❌ Not configured'}")
    print(f"   OCR (Tesseract): {'✅ Available' if TESSERACT_AVAILABLE else '❌ Not available'}")
    print(f"   Selenium: {'✅ Available' if SELENIUM_AVAILABLE else '❌ Not available'}")
    
    print("\n💡 To use full functionality:")
    print("   1. Sign up at 2captcha.com")
    print("   2. Add API key to settings")
    print("   3. Install Tesseract OCR for text CAPTCHAs")
    
    print("\n✅ CAPTCHA Solver test complete!")