from flask import Flask, render_template, request, jsonify
import logging
import sys
import os
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import time
from datetime import datetime, timedelta
import threading
import re
import uuid

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('automation.log', encoding='utf-8')
    ]
)

app = Flask(__name__)

# Store multiple automation sessions
automation_sessions = {}

class IMEIAutomation:
    def __init__(self, session_id, headless=True):
        self.session_id = session_id
        self.headless = headless
        self.driver = None
        self.results = {
            'not_active': [],
            'active_2_days': [],
            'active_3_15': [],
            'expired': [],
            'not_exist': [],
            'wrong_format': []
        }
        self.all_results_data = []
        
    def setup_driver(self):
        """Setup Chrome driver with better error handling"""
        try:
            chrome_options = webdriver.ChromeOptions()
            
            # Production settings - always headless
            chrome_options.add_argument("--headless=new")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.add_argument("--disable-gpu")
            
            # Additional options for better stability
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            # Set user agent
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            logging.info(f"Session {self.session_id}: Browser setup complete")
            return True
            
        except Exception as e:
            logging.error(f"Session {self.session_id}: Failed to setup browser: {str(e)}")
            return False

    def login(self, username, password):
        """Login to the system"""
        try:
            logging.info(f"Session {self.session_id}: Attempting login...")
            self.driver.get("https://sellin.oway-ke.com/user/login")
            
            # Wait for page to load
            time.sleep(3)
            
            # Find username field
            username_field = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//input[@placeholder='Username' or @name='username']"))
            )
            username_field.clear()
            username_field.send_keys(username)
            logging.info(f"Session {self.session_id}: Username entered")
            
            # Find password field
            password_field = self.driver.find_element(By.XPATH, "//input[@type='password']")
            password_field.clear()
            password_field.send_keys(password)
            logging.info(f"Session {self.session_id}: Password entered")
            
            # Find login button
            login_button = self.driver.find_element(By.XPATH, "//button[@type='submit']")
            login_button.click()
            logging.info(f"Session {self.session_id}: Login button clicked")
            
            # Wait for login to complete
            time.sleep(5)
            
            # Check if login was successful
            current_url = self.driver.current_url
            if "login" in current_url.lower():
                logging.error(f"Session {self.session_id}: Login failed - still on login page")
                return False
            
            logging.info(f"Session {self.session_id}: Login successful!")
            return True
            
        except Exception as e:
            logging.error(f"Session {self.session_id}: Login failed: {str(e)}")
            return False

    def navigate_to_imei_tool(self):
        """Navigate to IMEI check tool"""
        try:
            logging.info(f"Session {self.session_id}: Navigating to IMEI tool...")
            self.driver.get("https://sellin.oway-ke.com/tool/imei")
            
            # Wait for page to load
            time.sleep(3)
            logging.info(f"Session {self.session_id}: Successfully navigated to IMEI tool")
            return True
            
        except Exception as e:
            logging.error(f"Session {self.session_id}: Failed to navigate to IMEI tool: {str(e)}")
            return False

    def check_imei_batch(self, imeis):
        """Check a batch of IMEIs"""
        try:
            logging.info(f"Session {self.session_id}: Entering {len(imeis)} IMEIs...")
            
            # Find the IMEI textarea
            imei_textarea = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "imei"))
            )
            
            # Clear and enter IMEIs
            imei_textarea.clear()
            imei_textarea.send_keys("\n".join(imeis))
            
            # Click check button
            check_button = self.driver.find_element(By.XPATH, "//button[contains(text(), 'Get Info')]")
            check_button.click()
            logging.info(f"Session {self.session_id}: Check button clicked - waiting for results...")
            
            # Wait for results
            start_time = time.time()
            timeout = 30
            
            while time.time() - start_time < timeout:
                try:
                    # Look for results table
                    results_table = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.TAG_NAME, "table"))
                    )
                    rows = results_table.find_elements(By.TAG_NAME, "tr")
                    if len(rows) > 1:
                        logging.info(f"Session {self.session_id}: Results table found with data!")
                        break
                    else:
                        logging.info(f"Session {self.session_id}: Table found but no data yet...")
                except:
                    logging.info(f"Session {self.session_id}: Waiting for results... {int(time.time() - start_time)}s")
                    time.sleep(2)
            
            return True
            
        except Exception as e:
            logging.error(f"Session {self.session_id}: Failed to check IMEI batch: {str(e)}")
            return False

    def extract_results(self, expected_imeis):
        """Extract results from the table"""
        try:
            logging.info(f"Session {self.session_id}: Extracting data from results table...")
            time.sleep(3)
            
            # Find the table
            table = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "table"))
            )
            
            # Get all rows
            rows = table.find_elements(By.TAG_NAME, "tr")
            logging.info(f"Session {self.session_id}: Found {len(rows)} rows in table")
            
            results_data = []
            extracted_imeis = set()
            
            # Process data rows
            for i, row in enumerate(rows[1:], 1):
                try:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    
                    if len(cells) >= 7:
                        imei1 = None
                        model = None
                        activated_date = None
                        
                        if len(cells) >= 8:
                            imei1 = cells[1].text.strip()
                            model = cells[3].text.strip()
                            activated_date = cells[7].text.strip()
                        elif len(cells) >= 7:
                            imei1 = cells[0].text.strip()
                            model = cells[2].text.strip()
                            activated_date = cells[6].text.strip()
                        
                        if not imei1 or imei1 == '-' or imei1.isdigit() == False:
                            continue
                        
                        result = {
                            'imei1': imei1,
                            'model': model,
                            'activated_date': activated_date
                        }
                        
                        results_data.append(result)
                        extracted_imeis.add(imei1)
                        
                except Exception as e:
                    continue
            
            # Check for missing IMEIs
            for imei in expected_imeis:
                if imei not in extracted_imeis:
                    if not re.match(r'^\d{15}$', imei):
                        results_data.append({
                            'imei1': imei,
                            'model': 'WRONG FORMAT',
                            'activated_date': 'N/A'
                        })
                    else:
                        results_data.append({
                            'imei1': imei,
                            'model': 'NOT EXIST',
                            'activated_date': 'N/A'
                        })
            
            logging.info(f"Session {self.session_id}: Successfully processed {len(results_data)} results")
            return results_data
            
        except Exception as e:
            logging.error(f"Session {self.session_id}: Failed to extract results: {str(e)}")
            return []

    def categorize_imei(self, result):
        """Categorize IMEI based on the result"""
        imei = result['imei1']
        model = result.get('model', '').upper()
        activated_date = result.get('activated_date', '').upper()
        
        if "NOT EXIST" in model:
            return "not_exist"
        elif "WRONG FORMAT" in model:
            return "wrong_format"
        elif activated_date in ['N/A', 'NA', '', '-', 'NULL', 'NONE']:
            return "not_active"
        elif activated_date not in ['N/A', 'NA', '', '-', 'NULL', 'NONE']:
            try:
                date_formats = [
                    '%Y-%m-%d %H:%M:%S', 
                    '%Y-%m-%d', 
                    '%d/%m/%Y %H:%M:%S', 
                    '%d/%m/%Y',
                    '%m/%d/%Y %H:%M:%S',
                    '%m/%d/%Y'
                ]
                
                activated_dt = None
                for fmt in date_formats:
                    try:
                        activated_dt = datetime.strptime(activated_date, fmt)
                        break
                    except ValueError:
                        continue
                
                if activated_dt:
                    current_dt = datetime.now()
                    days_diff = (current_dt - activated_dt).days
                    
                    if days_diff <= 2:
                        return "active_2_days"
                    elif 3 <= days_diff <= 15:
                        return "active_3_15"
                    else:
                        return "expired"
                else:
                    return "not_active"
                    
            except Exception as e:
                return "not_active"
        else:
            return "not_active"

    def process_imeis(self, imei_list, batch_size=50):
        """Main method to process all IMEIs"""
        try:
            batches = [imei_list[i:i + batch_size] for i in range(0, len(imei_list), batch_size)]
            total_batches = len(batches)
            
            logging.info(f"Session {self.session_id}: Processing {total_batches} batch(es) - {len(imei_list)} total IMEIs")
            
            # Update progress
            automation_sessions[self.session_id]['total_batches'] = total_batches
            automation_sessions[self.session_id]['total'] = len(imei_list)
            
            all_results = []
            
            for batch_num, batch in enumerate(batches, 1):
                automation_sessions[self.session_id]['current_batch'] = batch_num
                automation_sessions[self.session_id]['message'] = f"Processing batch {batch_num}/{total_batches}"
                automation_sessions[self.session_id]['progress'] = (batch_num - 1) / total_batches * 100
                
                logging.info(f"Session {self.session_id}: Checking batch {batch_num}/{total_batches} - {len(batch)} IMEIs")
                
                if not self.navigate_to_imei_tool():
                    raise Exception("Failed to navigate to IMEI tool")
                
                if not self.check_imei_batch(batch):
                    raise Exception("Failed to check IMEI batch")
                
                batch_results = self.extract_results(batch)
                all_results.extend(batch_results)
                
                for result in batch_results:
                    category = self.categorize_imei(result)
                    self.results[category].append(result['imei1'])
                
                processed_count = len([r for r in all_results if r['imei1'] in imei_list])
                progress_percent = (processed_count / len(imei_list)) * 100
                automation_sessions[self.session_id]['progress'] = progress_percent
                automation_sessions[self.session_id]['message'] = f"Processed {processed_count}/{len(imei_list)} IMEIs"
                
                if batch_num < total_batches:
                    time.sleep(2)
            
            self.all_results_data = all_results
            logging.info(f"Session {self.session_id}: Automation completed!")
            
            final_categories = {category: [] for category in self.results.keys()}
            for category, imeis in self.results.items():
                for imei in imeis:
                    if imei in imei_list:
                        final_categories[category].append(imei)
            
            summary = {category: len(imeis) for category, imeis in final_categories.items()}
            
            return {
                'success': True,
                'total_processed': len(imei_list),
                'categories': final_categories,
                'all_results': [r for r in all_results if r['imei1'] in imei_list],
                'summary': summary
            }
            
        except Exception as e:
            logging.error(f"Session {self.session_id}: Automation failed: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'total_processed': 0,
                'categories': self.results,
                'all_results': [],
                'summary': {category: len(imeis) for category, imeis in self.results.items()}
            }
        finally:
            if self.driver:
                self.driver.quit()
                logging.info(f"Session {self.session_id}: Browser closed")

def run_automation(session_id, imei_list):
    """Run automation in a separate thread for a specific session"""
    try:
        automation = IMEIAutomation(session_id, headless=True)
        
        if not automation.setup_driver():
            automation_sessions[session_id]['error'] = "Failed to setup browser"
            automation_sessions[session_id]['status'] = 'error'
            return
        
        if not automation.login("KE007", "KE007"):
            automation_sessions[session_id]['error'] = "Login failed"
            automation_sessions[session_id]['status'] = 'error'
            return
        
        result = automation.process_imeis(imei_list, batch_size=50)
        automation_sessions[session_id]['results'] = result
        automation_sessions[session_id]['status'] = 'completed'
        automation_sessions[session_id]['message'] = f'Completed! Processed {len(imei_list)} IMEIs'
        automation_sessions[session_id]['progress'] = 100
        
    except Exception as e:
        automation_sessions[session_id]['error'] = str(e)
        automation_sessions[session_id]['status'] = 'error'
        automation_sessions[session_id]['message'] = f'Automation failed: {str(e)}'

# Flask Routes
@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')

@app.route('/session')
def session_page():
    """Route for individual session - each tab gets its own session ID"""
    session_id = str(uuid.uuid4())[:8]  # Generate unique session ID
    
    # Initialize session with proper structure
    automation_sessions[session_id] = {
        'status': 'ready',
        'message': 'Ready to start',
        'progress': 0,
        'total': 0,
        'current_batch': 0,
        'total_batches': 0,
        'results': None,
        'error': None,
        'session_id': session_id
    }
    
    return render_template('session.html', session_id=session_id)

@app.route('/api/start', methods=['POST'])
def start_automation():
    """Start automation for a specific session"""
    try:
        data = request.get_json()
        imei_text = data.get('imeis', '')
        session_id = data.get('session_id')
        
        if not session_id:
            return jsonify({'success': False, 'error': 'Session ID required'})
        
        # Initialize session if it doesn't exist
        if session_id not in automation_sessions:
            automation_sessions[session_id] = {
                'status': 'ready',
                'message': 'Ready to start',
                'progress': 0,
                'total': 0,
                'current_batch': 0,
                'total_batches': 0,
                'results': None,
                'error': None,
                'session_id': session_id
            }
        
        imei_list = [imei.strip() for imei in imei_text.split('\n') if imei.strip()]
        
        if not imei_list:
            return jsonify({'success': False, 'error': 'No IMEIs provided'})
        
        # Reset progress for this session
        automation_sessions[session_id] = {
            'status': 'running',
            'message': 'Starting automation...',
            'progress': 0,
            'total': len(imei_list),
            'current_batch': 0,
            'total_batches': 0,
            'results': None,
            'error': None,
            'session_id': session_id
        }
        
        # Start automation in separate thread for this session
        thread = threading.Thread(target=run_automation, args=(session_id, imei_list))
        thread.daemon = True
        thread.start()
        
        logging.info(f"Session {session_id}: Starting automation for {len(imei_list)} IMEIs")
        return jsonify({'success': True, 'message': 'Automation started', 'session_id': session_id})
        
    except Exception as e:
        logging.error(f"Failed to start automation: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/progress/<session_id>')
def get_progress(session_id):
    """Get progress for a specific session"""
    if session_id in automation_sessions:
        return jsonify(automation_sessions[session_id])
    else:
        return jsonify({
            'success': False, 
            'error': 'Session not found',
            'status': 'error',
            'message': 'Session not found or expired'
        })

@app.route('/api/results/<session_id>')
def get_results(session_id):
    """Get results for a specific session"""
    if session_id in automation_sessions and automation_sessions[session_id]['results']:
        return jsonify(automation_sessions[session_id]['results'])
    else:
        return jsonify({'success': False, 'error': 'No results available'})

@app.route('/api/sessions')
def get_sessions():
    """Get list of all active sessions"""
    sessions_info = {}
    for session_id, session_data in automation_sessions.items():
        sessions_info[session_id] = {
            'status': session_data['status'],
            'message': session_data['message'],
            'progress': session_data['progress'],
            'total': session_data['total'],
            'session_id': session_data['session_id']
        }
    return jsonify(sessions_info)

@app.route('/api/cleanup/<session_id>', methods=['DELETE'])
def cleanup_session(session_id):
    """Clean up a session when tab is closed"""
    if session_id in automation_sessions:
        del automation_sessions[session_id]
        logging.info(f"Session {session_id}: Cleaned up")
    return jsonify({'success': True})

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'sessions': len(automation_sessions)})

# Production configuration
def create_app():
    """Factory function for production deployment"""
    return app

if __name__ == '__main__':
    # Development mode
    print("🚀 IMEI AUTOMATION SERVER STARTING...")
    print("📍 Access URL: http://localhost:5001")
    print("📍 Multi-tab URL: http://localhost:5001/session")
    print("⚡ Server: Flask Development")
    print("🔧 Environment: Development")
    print("=" * 60)
    
    app.run(host='127.0.0.1', port=5001, debug=True)
else:
    # Production mode
    logging.info("Production mode initialized - Ready for Waitress/Gunicorn")