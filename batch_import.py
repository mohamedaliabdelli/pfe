import os
import requests

BASE_URL = "http://127.0.0.1:5000/api"
RAW_DIR = r"c:\Users\dali\OneDrive\Desktop\PFE\projet_incidents\data\raw"

def import_file(filename):
    path = os.path.join(RAW_DIR, filename)
    print(f"Importing {filename}...")
    
    # Determine domain if possible
    domain = None
    if "VSWR" in filename.upper(): domain = "VSWR"
    elif "CLOCK" in filename.upper(): domain = "Clock"
    elif "RTWP" in filename.upper(): domain = "RTWP"
    elif "ENVIRONNEMENT" in filename.upper() or "ENV" in filename.upper(): domain = "ENV"
    elif "IMPACT" in filename.upper(): domain = "Impact Service"
    
    files = {'file': open(path, 'rb')}
    
    if "CurrentAlarms" in filename or domain is None:
        # Use Auto-Classification
        print(f"  -> Using /classify (Auto)")
        try:
            r = requests.post(f"{BASE_URL}/classify", files=files)
            print(f"  Result: {r.status_code} - {r.json().get('message', r.text)}")
        except Exception as e:
            print(f"  Failed: {e}")
    else:
        # Use Manual Import for known domain
        print(f"  -> Using /import (Domain: {domain})")
        data = {'domain': domain}
        try:
            r = requests.post(f"{BASE_URL}/import", files=files, data=data)
            print(f"  Result: {r.status_code} - {r.json().get('message', r.text)}")
        except Exception as e:
            print(f"  Failed: {e}")

if __name__ == "__main__":
    files = [f for f in os.listdir(RAW_DIR) if f.endswith('.xlsx') or f.endswith('.csv')]
    for f in files:
        import_file(f)
